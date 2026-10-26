#!/usr/bin/env python3
"""Train-role-local monotone proxy scores. No training of chemical predictors.
Original raw 0–6 scores are unidentified. Frozen processed-response predictions
are mapped to explicitly assumption-dependent scores, not validated raw grades.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

DIRECT = {
    'X4vg': 'X4VG', 'clove': 'X4VG', 'diacetyl': 'X2.3.butanedione',
    'dms': 'DMS', 'lactic': 'lactic_acid.mg.L.', 'acetic': 'acetic_acid.g.L.',
    'bitternes': 'bitterness', 'alcohol': 'ethanol..v.v.', 'metallic': 'iron',
    'coriander': 'linalool',
    'A_esters_ethac': 'ethyl_acetate', 'F_esters_ethac': 'ethyl_acetate',
    'A_esters_isoaa': 'isopentyl_acetate', 'F_esters_isoaa': 'isopentyl_acetate',
}
CARD_ROWS = [
    (7,'A_malt_all','F_malt_all'), (10,'A_malt_grain','F_malt_grain'),
    (12,'A_malt_bread','F_malt_bread'), (14,'A_malt_cara','F_malt_cara'),
    (16,'A_malt_burn','F_malt_burn'), (20,'A_hops_all','F_hops_all'),
    (23,'A_hops_citrus','F_hops_citrus'), (25,'A_hops_tropical','F_hops_tropical'),
    (27,'A_hops_noble','F_hops_noble'), (29,'A_hops_woody','F_hops_woody'),
    (33,'A_esters_all','F_esters_all'), (36,'A_esters_ethac','F_esters_ethac'),
    (38,'A_esters_isoaa','F_esters_isoaa'), (40,'A_esters_flower','F_esters_flower'),
    (42,'A_esters_fruity','F_esters_fruity'), (45,'A_acetaldehyde','F_acetaldehyde'),
    (50,'body','alcohol'), (54,'bitternes','sweetness'), (58,'co2','acidity'),
    (62,'aftertaste',None), (68,'dms','t2n'), (72,'metallic','diacetyl'),
    (76,'X4vg','stale_hops'), (82,'orange','lactic'), (86,'coriander','acetic'),
    (90,'clove','barnyard'), (94,'overall',None),
]
SUB_ROWS = {10,12,14,16,23,25,27,29,36,38,40,42}


def grades(score):
    """Fixed round-half-up on nonnegative clipped proxy scores; NaN survives."""
    return np.floor(np.clip(np.asarray(score, float), 0, 6) + .5)


def chemical_score(z, intercept, slope, ref=10.):
    """OAV=1 -> continuous score 1, OAV=ref -> 6.
    Below 1, linear continuation in log OAV reaches 0 at OAV=ref**(-1/5).
    """
    if not ref > 1 or not slope > 0:
        raise ValueError('Positive slope and ref > 1 required')
    return np.clip(1 + 5 * (intercept + slope * np.asarray(z)) / np.log(ref), 0, 6)


def ecdf_score(z, reference):
    """Mid-distribution ECDF: 6*(#less + .5*#equal)/n; ties not broken.
    Outside training range maps to 0/6; constant training distribution maps
    its observed value to 3. This is relative standing, not absolute intensity.
    """
    r = np.sort(np.asarray(reference, float))
    if len(r) == 0 or not np.isfinite(r).all():
        raise ValueError('Finite nonempty reference required')
    v = np.asarray(z, float)
    return 3 * (np.searchsorted(r, v, 'left') + np.searchsorted(r, v, 'right')) / len(r)


def candidate_members(target, audit, mapping):
    """Fixed semantic registry; group OAV is a declared max-activity proxy."""
    if target in DIRECT:
        return [DIRECT[target]], 'semantic_direct'
    for key, origin in [('malt','Malt'), ('hops','Hops'), ('esters','Yeast')]:
        if target.startswith(('A_'+key+'_', 'F_'+key+'_')):
            return mapping.loc[(mapping.feature_type == 'individual_compound') &
                               (mapping.origin.str.split(',').str[0].str.strip() == origin), 'feature'].tolist(), 'origin_max_OAV'
    return [], 'no_certified_semantic_anchor'


def certified_oav(raw, members, audit):
    arrays, used = [], []
    for name in members:
        if name not in audit.index or name not in raw:
            continue
        a = audit.loc[name]
        # Unresolved native units and observed calibration disagreements do not
        # acquire an inverse simply because values happen to be negative.
        if a.storage_transform not in ('log10','identity') or not bool(a.calibrated):
            continue
        if not np.isfinite(a.threshold_mean) or a.threshold_mean <= 0 or pd.isna(a.unit):
            continue
        if not np.isfinite(a.calibration_disagreement_n) or a.calibration_disagreement_n != 0:
            continue
        x = raw[name].to_numpy(float)
        if a.storage_transform == 'log10':
            x = 10. ** x  # censored positive substitutes remain substitutes
        x = np.where(np.isfinite(x) & (x > 0), x / float(a.threshold_mean), np.nan)
        arrays.append(x); used.append(name)
    if not arrays:
        return None, used
    values = np.column_stack(arrays)
    valid = np.isfinite(values).any(axis=1)
    result = np.full(len(raw), np.nan)
    result[valid] = np.nanmax(values[valid], axis=1)
    return result, used


class AnchorCalibrator:
    def __init__(self, audit, mapping, variant='chemical', ref=10., rho_min=.1):
        if variant not in ('chemical', 'ecdf') or ref <= 1 or not 0 <= rho_min <= 1:
            raise ValueError('Invalid anchor configuration')
        self.audit, self.mapping = audit, mapping
        self.variant, self.ref, self.rho_min = variant, ref, rho_min

    def fit(self, raw, y, beer):
        if len(raw) != len(y) or len(raw) != len(beer):
            raise ValueError('Training row mismatch')
        self.targets = list(y.columns)
        self.training_beer = [int(b) for b in beer]
        self.parameters = {}
        self.references = {}
        for target in self.targets:
            z = y[target].to_numpy(float)
            if not np.isfinite(z).all():
                raise ValueError('Nonfinite response')
            self.references[target] = z.copy()
            members, basis = candidate_members(target, self.audit, self.mapping)
            oav, used = certified_oav(raw, members, self.audit)
            p = dict(target=target, kind='ecdf', basis=basis, members=used,
                     n_train=len(z), n_pairs=0, rho=None, intercept=None, slope=None,
                     reason='ECDF_only_variant' if self.variant == 'ecdf' else 'no_certified_anchor',
                     ref=float(self.ref), raw_0_6_identified=False)
            if self.variant != 'ecdf' and oav is not None:
                ok = np.isfinite(oav) & (oav > 0)
                p['n_pairs'] = int(ok.sum())
                if ok.sum() >= 20 and np.std(z[ok]) > 1e-10 and np.std(oav[ok]) > 1e-10:
                    rho = float(spearmanr(z[ok], oav[ok]).statistic)
                    slope, intercept = np.linalg.lstsq(np.column_stack([z[ok], np.ones(ok.sum())]), np.log(oav[ok]), rcond=None)[0]
                    p.update(rho=rho, intercept=float(intercept), slope=float(slope))
                    p['reason'] = 'broken_or_nonpositive_link'
                    if np.isfinite(rho) and rho >= self.rho_min and slope > 1e-10:
                        p.update(kind='chemical', reason='positive_semantic_link',
                                 anchor_grade='strong' if rho >= .3 else 'weak')
                else:
                    p['reason'] = 'insufficient_or_constant_pairs'
            self.parameters[target] = p
        return self

    def transform(self, prediction):
        a = np.asarray(prediction, float)
        if a.ndim != 2 or a.shape[1] != len(self.targets):
            raise ValueError('Prediction shape mismatch')
        out = np.empty_like(a)
        for j, target in enumerate(self.targets):
            p = self.parameters[target]
            if p['kind'] == 'chemical':
                out[:,j] = chemical_score(a[:,j], p['intercept'], p['slope'], self.ref)
            else:
                out[:,j] = ecdf_score(a[:,j], self.references[target])
            out[~np.isfinite(a[:,j]),j] = np.nan
        return out

    def transform_intervals(self, center, lower, upper):
        center, lower, upper = map(np.asarray, (center, lower, upper))
        if np.any(lower > center) or np.any(center > upper):
            raise ValueError('Intervals do not contain their own center')
        return tuple(self.transform(a) for a in (center, lower, upper))

    def serializable(self):
        return dict(variant=self.variant, training_beer=self.training_beer,
                    parameters=self.parameters, targets=self.targets, ref=self.ref,
                    ecdf_references={t: sorted(v.tolist()) for t,v in self.references.items()})

    @classmethod
    def from_serializable(cls, payload):
        """Reload a fixed mapping without refitting or accessing any response."""
        obj = cls(None, None, payload['variant'], payload['ref'])
        obj.targets = payload['targets']
        obj.training_beer = payload['training_beer']
        obj.parameters = payload['parameters']
        obj.references = {t: np.asarray(v, float) for t,v in payload['ecdf_references'].items()}
        return obj


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_csv(out, name, frame):
    frame.to_csv(out / name, index=False, encoding='utf-8-sig')


def export_templates(template, grade_table, out):
    """Official layout, static numeric model overlay; no invented panel responses.
    beer_1..12 refers to attachment IDs 1..12 (NOT first twelve CSV rows).
    Independent sub-scores do not inherit their parent: this deliberate departure
    from presence/overall-intensity formulas is marked on every model card.
    """
    from openpyxl import load_workbook, Workbook
    from openpyxl.comments import Comment
    wb = load_workbook(template)
    frame = grade_table.set_index('beer')
    aliases = {'A_ester_fruity':'A_esters_fruity', 'F_ester_fruity':'F_esters_fruity', '4vg':'X4vg'}
    summary = wb['summary']
    for n in range(1,13):
        ws = wb['beer_%d' % n]
        ws['S3'] = n
        ws['B1'] = '模型构造性等级；非原始品评分；子维独立预测；乙醛维不可识别留空'
        for row, left, right in CARD_ROWS:
            for col, target in [(17,left),(33,right)]:
                if target is None:
                    continue
                value = int(frame.loc[n,target]) if target in frame.columns else None
                ws.cell(row,col,value=value)
                if value is None:
                    ws.cell(row,col).value = None
                ws.cell(row,col).comment = Comment('假设依赖模型显示值；不是原始评分。子项独立分值而非协议父项继承。' if value is not None else '4.csv无该目标，未虚构训练标签或分数。', '联合模型')
                # Clear old formula marks; static score remains the authority.
                if row not in SUB_ROWS:
                    base = 3 if col == 17 else 19
                    for k in range(7):
                        ws.cell(row-1,base+2*k).value = 'x' if value is not None and value > 0 and k == value else None
                else:
                    ws.cell(row,3 if col == 17 else 19).value = 'x' if value is not None and value > 0 else None
        # Both non-dimension formula cells are deliberately blank.
        ws['AG62'] = None; ws['AG94'] = None
        for c in range(1,summary.max_column+1):
            target = aliases.get(summary.cell(1,c).value, summary.cell(1,c).value)
            summary.cell(n+1,c).value = n if target == 'Beer' else (int(frame.loc[n,target]) if target in frame.columns else None)
    wb.save(out/'Beer1-12_模型等级_官方模板.xlsx')
    # All-250 machine-readable workbook, separate from twelve illustrative cards.
    allwb = Workbook(); ws = allwb.active; ws.title = '构造等级250'
    for row in [grade_table.columns.tolist()] + grade_table.astype(object).values.tolist():
        ws.append(row)
    raw = allwb.create_sheet('原始评分不可识别')
    raw.append(['beer']+list(grade_table.columns[1:]))
    for beer in grade_table.beer: raw.append([int(beer)]+[None]*(len(grade_table.columns)-1))
    allwb.save(out/'all250_构造等级_原始评分NA.xlsx')
    check = load_workbook(out/'Beer1-12_模型等级_官方模板.xlsx',data_only=True)
    for n in range(1,13):
        for row,left,right in CARD_ROWS:
            for col,target in [(17,left),(33,right)]:
                if target in frame.columns:
                    assert check['beer_%d'%n].cell(row,col).value == int(frame.loc[n,target])
    check.close()


def validate_output_files(out):
    """Check saved files independently of in-memory conversion arrays."""
    from openpyxl import load_workbook
    checks = {}
    for role in ['fitted','oof','interval_center','interval_lower','interval_upper']:
        scores = pd.read_csv(out/(role+'_proxy_scores.csv'))
        grade = pd.read_csv(out/(role+'_proxy_grades.csv'))
        checks[role+'_shape'] = scores.shape == (250,53) and grade.shape == (250,53)
        checks[role+'_round'] = bool(np.array_equal(grade.iloc[:,3:], grades(scores.iloc[:,3:])))
    checks['original_scores_all_NA'] = bool(pd.read_csv(out/'original_raw_0_6_UNIDENTIFIABLE.csv').iloc[:,3:].isna().all().all())
    roles = pd.read_csv(out/'anchor_roles.csv')
    for (context, fold), rows in roles.groupby(['context','fold']):
        fit = set(rows.loc[rows.role=='anchor_fit','beer'])
        holdout = set(rows.loc[rows.role=='anchor_transform_holdout','beer'])
        checks['%s_fold%d_fit_disjoint_holdout'%(context,fold)] = not bool(fit & holdout)
        checks['%s_fold%d_train_size'%(context,fold)] = len(fit) == (160 if context=='interval_proper160' else 200)
    wb = load_workbook(out/'all250_构造等级_原始评分NA.xlsx',read_only=True,data_only=True)
    checks['all250_workbook_rows'] = wb['构造等级250'].max_row == 251
    checks['all250_raw_scores_blank'] = all(v is None for row in wb['原始评分不可识别'].iter_rows(min_row=2,min_col=2,values_only=True) for v in row)
    wb.close()
    checks['all_passed'] = all(checks.values())
    if not checks['all_passed']:
        raise AssertionError(checks)
    (out/'validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    return checks


def run(args):
    base, data, out = Path(args.baseline_root), Path(args.data_dir), Path(args.output_dir)
    q = base/'赛道A-啤酒/output/research_v2/q1'
    audit_path = base/'赛道A-啤酒/output/q3/scale_threshold_audit.csv'
    mapping_path = base/'赛道A-啤酒/output/q2/feature_mapping.csv'
    inputs = [q/n for n in ['predictions.npz','predictions_fitted_processed.csv','oof_NestedSelector.csv','role_membership.csv','calibration_quantiles.csv']]
    inputs += [audit_path,mapping_path,data/'1.csv',data/'4.csv',data/'3.xlsx',data/'8.xlsx']
    initial_hashes = {str(p.resolve()):sha(p) for p in inputs}
    raw = pd.read_csv(data/'1.csv'); yraw = pd.read_csv(data/'4.csv')
    z = np.load(q/'predictions.npz',allow_pickle=False)
    targets, beer, fold_id = z['targets'].tolist(), z['beer'], z['fold_id']
    raw = raw.set_index('beer').loc[beer].reset_index()
    y = yraw.set_index('beer').loc[beer,targets].reset_index(drop=True)
    assert np.allclose(y,z['y']) and len(beer)==250 and len(set(beer))==250
    audit = pd.read_csv(audit_path).set_index('feature')
    official = pd.read_excel(data/'8.xlsx', sheet_name='Sensory thresholds').set_index('field_name_R')
    for feature, row in audit.iterrows():
        if np.isfinite(row.threshold_mean):
            assert feature in official.index
            assert np.isclose(float(official.loc[feature,'threshold_mean']), row.threshold_mean, rtol=1e-12)
            assert str(official.loc[feature,'unit']).strip() == str(row.unit).strip()
    mapping = pd.read_csv(mapping_path).fillna('')
    roles = pd.read_csv(q/'role_membership.csv')
    fitted = pd.read_csv(q/'predictions_fitted_processed.csv').set_index('beer').loc[beer,targets].to_numpy(float)
    oof_csv = pd.read_csv(q/'oof_NestedSelector.csv').set_index('beer').loc[beer,targets].to_numpy(float)
    selector = list(z['model_names']).index('NestedSelector')
    assert np.allclose(oof_csv,z['predictions'][selector])
    qs = pd.read_csv(q/'calibration_quantiles.csv')
    paramrows, memberships, models, sensitivity = [], [], {}, []
    all_outputs = {}
    for variant in ['chemical','ecdf']:
        full = AnchorCalibrator(audit,mapping,variant).fit(raw,y,beer)
        fullscore = full.transform(fitted)
        oofscore = np.full_like(fitted,np.nan)
        ic, il, iu = [np.full_like(fitted,np.nan) for _ in range(3)]
        models[variant] = {'fitted_full250':full.serializable()}
        for target,p in full.parameters.items(): paramrows.append(dict(p,variant=variant,context='fitted_full250',fold=0))
        for f in range(1,6):
            te = np.flatnonzero(fold_id==f)
            def ids(context,role):
                return roles[(roles.context==context)&(roles.outer_fold==f)&(roles.inner_fold==0)&(roles.role==role)].beer.to_numpy(int)
            train_beer = ids('main','outer_train'); proper_beer = ids('calibration','proper_train'); cal_beer = ids('calibration','calibration')
            assert len(train_beer)==200 and len(proper_beer)==160 and len(cal_beer)==40
            assert set(proper_beer).isdisjoint(cal_beer) and set(train_beer).isdisjoint(beer[te])
            assert set(proper_beer)|set(cal_beer)==set(train_beer)
            for context,bb,pred,columns in [('oof_outer200',train_beer,oof_csv,None),('interval_proper160',proper_beer,z['interval_center'],True)]:
                ix = np.array([int(np.flatnonzero(beer==b)[0]) for b in bb])
                anchor = AnchorCalibrator(audit,mapping,variant).fit(raw.iloc[ix],y.iloc[ix],bb)
                models[variant]['%s_fold%d'%(context,f)] = anchor.serializable()
                for target,p in anchor.parameters.items(): paramrows.append(dict(p,variant=variant,context=context,fold=f))
                if variant=='chemical':
                    memberships.extend(dict(context=context,fold=f,role='anchor_fit',beer=int(b)) for b in bb)
                    memberships.extend(dict(context=context,fold=f,role='anchor_transform_holdout',beer=int(b)) for b in beer[te])
                if columns is None:
                    oofscore[te] = anchor.transform(pred[te])
                else:
                    qf = qs[qs.outer_fold==f].set_index('target').loc[targets,'q'].to_numpy(float)
                    assert np.allclose(z['interval_upper'][te]-pred[te],qf)
                    assert np.allclose(pred[te]-z['interval_lower'][te],qf)
                    ic[te],il[te],iu[te] = anchor.transform_intervals(pred[te],z['interval_lower'][te],z['interval_upper'][te])
        all_outputs[variant] = dict(fitted=fullscore,oof=oofscore,interval_center=ic,interval_lower=il,interval_upper=iu)
    out.mkdir(parents=True,exist_ok=True)
    main = all_outputs['chemical']
    meta = raw[['beer','beer_id','tasting_category_fine']].copy()
    processed = dict(fitted=fitted, oof=oof_csv, interval_center=z['interval_center'],
                     interval_lower=z['interval_lower'], interval_upper=z['interval_upper'])
    for role, values in processed.items():
        write_csv(out,role+'_processed_response.csv',pd.concat([meta,pd.DataFrame(values,columns=targets)],axis=1))
    write_csv(out,'native_threshold_scale_registry.csv',audit.reset_index().assign(
        conversion_rule=lambda d:d.storage_transform.map({'log10':'10**x; censored positives remain substitutes',
                                                         'identity':'identity in official primary CSV'}).fillna('not certified')))
    for role,values in main.items():
        assert np.isfinite(values).all() and values.min()>=0 and values.max()<=6
        write_csv(out,role+'_proxy_scores.csv',pd.concat([meta,pd.DataFrame(values,columns=targets)],axis=1))
        write_csv(out,role+'_proxy_grades.csv',pd.concat([meta,pd.DataFrame(grades(values).astype(int),columns=targets)],axis=1))
    assert (main['interval_lower']<=main['interval_center']).all() and (main['interval_center']<=main['interval_upper']).all()
    for role,values in all_outputs['ecdf'].items():
        write_csv(out,'ecdf_variant_'+role+'_proxy_scores.csv',pd.concat([meta,pd.DataFrame(values,columns=targets)],axis=1))
    for role in ['fitted','oof']:
        a,b = all_outputs['chemical'][role],all_outputs['ecdf'][role]
        for j,t in enumerate(targets):
            sensitivity.append(dict(role=role,target=t,grade_changed_fraction=float(np.mean(grades(a[:,j])!=grades(b[:,j]))),mean_abs_score_difference=float(np.mean(abs(a[:,j]-b[:,j])))))
    write_csv(out,'anchor_parameters.csv',pd.DataFrame(paramrows).assign(members=lambda d:d.members.map(lambda m:';'.join(m))))
    write_csv(out,'anchor_roles.csv',pd.DataFrame(memberships))
    write_csv(out,'chemical_vs_ecdf_sensitivity.csv',pd.DataFrame(sensitivity))
    write_csv(out,'original_raw_0_6_UNIDENTIFIABLE.csv',pd.concat([meta,pd.DataFrame(np.nan,index=range(250),columns=targets)],axis=1))
    (out/'anchor_models.json').write_text(json.dumps(models,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    (out/'full_anchor.json').write_text(json.dumps(models['chemical']['fitted_full250'],ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    grade_table = pd.DataFrame(grades(main['fitted']).astype(int),columns=targets).assign(beer=beer)[['beer']+targets]
    write_csv(out,'all250_fitted_constructed_grades.csv',grade_table)
    write_csv(out,'Beer1-12_fitted_constructed_grades.csv',grade_table.set_index('beer').loc[list(range(1,13))].reset_index())
    export_templates(data/'3.xlsx',grade_table,out)
    params = pd.DataFrame(paramrows)
    summary = dict(raw_0_6_identified=False,predictor_retrained=False,grade_rounding='floor(clip(score,0,6)+0.5)',
        chemical_formula='clip(1+5*(intercept+slope*zhat)/ln(10),0,6)',
        ecdf_formula='6*(count_less+0.5*count_equal)/n_train',
        fitted_chemical_targets=int(((params.context=='fitted_full250')&(params.variant=='chemical')&(params.kind=='chemical')).sum()),
        oof_chemical_target_fold_count=int(((params.context=='oof_outer200')&(params.variant=='chemical')&(params.kind=='chemical')).sum()),
        interval_median_grade_width=float(np.median(grades(main['interval_upper'])-grades(main['interval_lower']))),
        fitted_constant_grade_targets=int(np.sum(np.ptp(grades(main['fitted']),axis=0)==0)),
        template_beer_ids=list(range(1,13)),
        notes=['Full250 fitted mapping is deployment only; OOF mapping uses outer200.',
               'Intervals retain their proper-model centers; anchors fit proper160, not cal40 or test.',
               'No raw-grade accuracy or raw-grade coverage is estimable.',
               'Clove->X4VG is semantic choice; no unknown-unit limonene imported.',
               'Class max OAV is an origin-family working proxy, not an identified mixture sensory law.',
               'All native inverses/threshold units come from local audited attachment evidence.',
               'Positive substitutes for zeros/censoring remain substitutes, not detected concentrations.',
               'Template subitem static values are independent model scores, not original presence-formula responses.',
               'A/F acetaldehyde card-only dimensions remain blank: no observed response model.'])
    validation = validate_output_files(out)
    ss = pd.DataFrame(sensitivity).groupby('role')[['grade_changed_fraction','mean_abs_score_difference']].mean()
    summary['chemical_vs_ecdf_grade_changed_fraction'] = ss.grade_changed_fraction.to_dict()
    summary['chemical_vs_ecdf_mean_absolute_score_difference'] = ss.mean_abs_score_difference.to_dict()
    countrows = params[(params.variant=='chemical')].groupby(['context','fold']).kind.apply(lambda k:int((k=='chemical').sum()))
    lines = ['# Q1：冻结连续预测之上的训练内单调构造等级', '',
        '**这是新映射结果，不是原始0–6评分反演，不是等级精度/覆盖率验证。**', '',
        '## 协议',
        '- 连续预测不重训：复用冻结嵌套选择器的全250拟合值、外折OOF值及proper模型各自中心区间。',
        '- 化学锚只接单位/存储变换/阈值有本地审计证据且校准无不一致的候选；未知单位和旧文献补阈不硬接。',
        '- 训练内相关ρ≥0.1且logOAV=a+bZ的b>0才接化学锚，否则按训练响应的中位秩ECDF回退。',
        '- 连续分s=clip(1+5*(a+bZhat)/ln10,0,6)：OAV1/10分别锚连续分1/6；阈下按logOAV线性延拓，到10**(-1/5)截为0。',
        '- 整数等级固定floor(s+0.5)。ECDF为6*(小于数+并列数/2)/n，仅为相对分位代理；其0和6绝不是感知不存在/主导的实证判定。',
        '- 原始评分不可识别，机读NA及工作簿空白原样保留。', '',
        '## 新算结果（不是旧B数字）', '',
        '|拟锚角色|折|化学维数|', '|---|---:|---:|']
    lines += ['|%s|%d|%d|'%(ctx,fold,n) for (ctx,fold),n in countrows.items()]
    lines += ['', '- 全250构造等级的常数维数：%d。'%summary['fitted_constant_grade_targets'],
        '- proper中心映射区间的整数端点中位宽：%.1f级；这是构造代理区间宽度，不称原始等级覆盖率。'%summary['interval_median_grade_width'],
        '- 化学接入相对于纯ECDF变体的等级变动单元占比：fitted %.5f，OOF %.5f；这是方案敏感性，不是改进率。'%(ss.loc['fitted','grade_changed_fraction'],ss.loc['oof','grade_changed_fraction']), '',
        '## 使用边界',
        '- 外折映射仅拟合对应200训练样本；区间映射仅拟合proper160，不用cal40或test；区间中心始终是其自身proper模型中心。',
        '- 只有固定映射g_proper(Z)在相关假设下可讨论继承的processed-response边际覆盖；不能变成未知原始量表的覆盖保证，亦未量化锚定假设/模型选择的全部不确定性。',
        '- origin家族max-OAV是显式工作代理，不是已验证的混合感知方程。Clove采用X4VG语义候选，不使用未知单位的limonene。',
        '- 阈值不等于分析检出限；10**x包含正替代值，不能把它重新命名为检出浓度。',
        '- Beer1–12卡片按真实beer ID1–12取样，不是CSV前12行。子项显示独立模型分值，静态覆盖原始父强度继承公式，明确标注为模型展示覆盖层。',
        '- 卡上乙醛A/F两维没有4.csv训练目标，保持空白；AG62/AG94杂散/Comments非维度不填。',
        '- 未读取任何joblib，未读取dirty calibrator4。所有输入运行前后SHA256相同。', '',
        '## 复现', '```sh',
        'PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s code -p test_q1_anchor.py',
        'PYTHONDONTWRITEBYTECODE=1 python3 code/q1_anchor.py', '```',
        '默认依赖baseline/hzf和inputs目录；均相对项目位置解析。实际输入哈希和来源路径见manifest。']
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    assert all(sha(p)==h for p,h in initial_hashes.items())
    manifest = dict(input_sha256=initial_hashes,source_sha256=sha(__file__),summary=summary,
                    output_sha256={p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='manifest.json'},
                    validation_all_passed=validation['all_passed'],
                    command='python3 code/q1_anchor.py --baseline-root <baseline> --data-dir <official attachments> --output-dir results/q1')
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    p.add_argument('--baseline-root',default=str(root/'baseline/hzf'))
    p.add_argument('--data-dir',default=str(root/'inputs'))
    p.add_argument('--output-dir',default=str(Path(__file__).resolve().parents[1]/'results/q1'))
    run(p.parse_args())


if __name__=='__main__': main()
