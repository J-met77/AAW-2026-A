#!/usr/bin/python3
"""Run the frozen Q1 v2 analysis; Python 3.9; no v1 writes.
AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.stats import spearmanr
from sklearn.model_selection import GroupKFold, KFold
from q1_models import make_model, selection_score, OODDetector

ROOT = Path(__file__).resolve().parents[3]
CODE = Path(__file__).resolve().parent
PROTOCOL = CODE / 'protocol.json'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
OUT_DEFAULT = ROOT / '赛道A-啤酒/output/research_v2/q1'
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
LEGACY = ROOT / '赛道A-啤酒/output/q1'
EVIDENCE = ROOT / '赛道A-啤酒/output/research_v2/evidence'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False),
                          encoding='utf-8')


def read_inputs():
    assert sha(PROTOCOL) == EXPECTED_PROTOCOL, 'Frozen protocol changed: stop for amendment'
    protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    chem = pd.read_csv(DATA / '1.csv')
    panel = pd.read_csv(DATA / '4.csv')
    assert chem.beer.is_unique and panel.beer.is_unique
    assert set(chem.beer) == set(panel.beer)
    panel = panel.set_index('beer').loc[chem.beer].reset_index()
    assert chem.tasting_category_fine.equals(panel.tasting_category_fine)
    features, targets = list(chem.columns[3:]), list(panel.columns[3:])
    assert len(features) == 231 and len(targets) == 50
    x = chem.loc[:, features]
    y = panel.loc[:, targets].to_numpy(float)
    assert not np.isinf(x.to_numpy(float)).any() and np.isfinite(y).all()
    gate = pd.read_csv(EVIDENCE / 'q1_log_ratio_gate.csv')
    assert list(zip(gate.left, gate.right)) == [tuple(p) for p in protocol['q1']['chemistry_pairs']]
    assert gate.both_log10.all() and gate.same_declared_unit.all()
    assert (gate.left_unit == 'mg/L').all() and (gate.right_unit == 'mg/L').all()
    folds = pd.read_csv(LEGACY / 'cv_folds.csv').set_index('beer').loc[chem.beer]
    fold_id = folds.outer_fold.to_numpy(int)
    assert np.array_equal(np.bincount(fold_id)[1:], [50] * 5)
    legacy = {}
    for name in ('ExtraTrees', 'NestedSelector'):
        frame = pd.read_csv(LEGACY / ('oof_%s.csv' % name)).set_index('beer').loc[chem.beer]
        legacy['Legacy' + name] = frame[targets].to_numpy(float)
    return protocol, chem, x, y, features, targets, fold_id, legacy


def metrics(y, p, scale):
    err = y - p
    mse = np.mean(err ** 2, axis=0)
    denom = np.sum((y - y.mean(axis=0)) ** 2, axis=0)
    r2 = np.where(denom > 0., 1. - np.sum(err ** 2, axis=0) / np.maximum(denom, 1e-300),
                  np.where(np.sum(err ** 2, axis=0) == 0., 1., 0.))
    correlations = [float(spearmanr(y[:, j], p[:, j]).statistic)
                    if np.std(y[:, j]) > 1e-12 and np.std(p[:, j]) > 1e-12 else 0.
                    for j in range(y.shape[1])]
    return {'rmse': float(np.sqrt(np.mean(err ** 2))), 'mae': float(np.mean(np.abs(err))),
            'macro_r2': float(np.mean(r2)), 'macro_spearman': float(np.mean(correlations)),
            'macro_nrmse': float(np.mean(np.sqrt(mse) / scale))}


def report_groups(protocol, targets):
    groups = {}
    for name, fields in protocol['q1']['report_groups'].items():
        if isinstance(fields, str):
            prefix = 'A_' if name == 'Aroma' else 'F_'
            fields = [t for t in targets if t.startswith(prefix)]
        groups[name] = [targets.index(t) for t in fields]
    flat = [i for g in groups.values() for i in g]
    assert sorted(flat) == list(range(50))
    return groups


def append_roles(rows, context, fold, role, indices, beer, inner_fold=0):
    for position, i in enumerate(indices):
        rows.append({'context': context, 'outer_fold': fold, 'inner_fold': inner_fold,
                     'role': role, 'position': position, 'row_index': int(i), 'beer': int(beer[i])})


def choose(records, tolerance, order_key):
    best_score = max(r['score'] for r in records)
    return min([r for r in records if best_score - r['score'] <= tolerance], key=order_key)


def search_models(x, y, indices, context, fold, inner_seed, features, targets,
                  protocol, beer, tuning, selections, roles, refit_all=False):
    """Identical inner membership across all candidates; no test/cal labels used."""
    cv = list(KFold(3, shuffle=True, random_state=inner_seed).split(indices))
    for inner_fold, (itr, iva) in enumerate(cv, 1):
        append_roles(roles, context, fold, 'inner_train', indices[itr], beer, inner_fold)
        append_roles(roles, context, fold, 'inner_validation', indices[iva], beer, inner_fold)
    spec = protocol['q1']
    records = []
    for candidate in spec['candidates']:
        name = candidate['id']
        leaf_records = []
        for leaf in candidate.get('leaf_grid', [0]):
            scores = []
            for inner_fold, (itr, iva) in enumerate(cv, 1):
                tr, va = indices[itr], indices[iva]
                model = make_model(name, leaf, features, targets, protocol)
                model.fit(x.iloc[tr], y[tr])
                score = selection_score(model, x.iloc[va], y[va])
                assert np.isfinite(score)
                scores.append(score)
                tuning.append({'context': context, 'outer_fold': fold, 'inner_seed': inner_seed,
                               'candidate': name, 'leaf': leaf, 'inner_fold': inner_fold,
                               'n_train': len(tr), 'n_validation': len(va), 'score': score})
            leaf_records.append({'candidate': name, 'leaf': leaf, 'score': float(np.mean(scores))})
        winner = choose(leaf_records, spec['tie_tolerance'],
                        lambda r: (0 if r['leaf'] == spec['leaf_tie_preference'] else 1, -r['leaf']))
        records.append(winner)
    winner = choose(records, spec['tie_tolerance'], lambda r: spec['tie_order'].index(r['candidate']))
    models = {}
    for r in records:
        selections.append(dict(context=context, outer_fold=fold, inner_seed=inner_seed,
                               selected=(r['candidate'] == winner['candidate']), **r))
        if refit_all or r['candidate'] == winner['candidate']:
            model = make_model(r['candidate'], r['leaf'], features, targets, protocol)
            model.fit(x.iloc[indices], y[indices])
            models[r['candidate']] = model
    print(context, fold, 'winner', winner, flush=True)
    return models, winner, records


def bundle(model, detector, protocol, features, targets, winner, training_indices, beer, **extra):
    return dict(model=model, ood=detector, features=features, targets=targets,
                candidate=winner['candidate'], leaf=winner['leaf'], protocol_sha256=EXPECTED_PROTOCOL,
                label_scale=protocol['label_scale'], original_0_6_identified=False,
                training_beer=[int(beer[i]) for i in training_indices], **extra)


def make_missing(x, tr, te, rate, mechanism, derived_seed):
    a = x.iloc[te].to_numpy(float).copy()
    observed = np.isfinite(a)
    rng = np.random.RandomState(derived_seed)
    threshold = float(x.iloc[tr]['ethanol..v.v.'].median())
    high_fraction = float((x.iloc[tr]['ethanol..v.v.'] > threshold).mean())
    if mechanism == 'MCAR':
        probability = np.full((len(te), 1), rate)
        low_prob = high_prob = rate
    else:
        low_prob = rate / (1. + 2. * high_fraction)
        high_prob = 3. * low_prob
        high = x.iloc[te]['ethanol..v.v.'].to_numpy() > threshold
        probability = np.where(high, high_prob, low_prob)[:, None]
    mask = (rng.uniform(size=a.shape) < probability) & observed
    anchor = x.columns.get_loc('ethanol..v.v.')
    if mechanism == 'MAR':
        mask[:, anchor] = False
    a[mask] = np.nan
    eligible = observed.copy()
    if mechanism == 'MAR':
        eligible[:, anchor] = False
    info = {'threshold': threshold, 'training_high_fraction': high_fraction,
            'low_probability': low_prob, 'high_probability': high_prob,
            'observed_cells_before': int(observed.sum()), 'eligible_cells': int(eligible.sum()),
            'masked_cells': int(mask.sum()),
            'actual_rate_eligible': float(mask.sum() / eligible.sum()),
            'actual_rate_all_observed': float(mask.sum() / observed.sum())}
    return pd.DataFrame(a, index=x.index[te], columns=x.columns), mask, info


def create_figures(out, summary, group_summary, interval_target, missing_summary, ood_table):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 9})
    names = ['Mean', 'JointET', 'GroupedET', 'IndividualET', 'ChemET', 'NoAggregateET', 'NestedSelector']
    frame = summary.set_index('model').loc[names]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.barh(frame.index, frame.primary_fold_macro_nrmse, color=['#94a3b8'] + ['#2563eb'] * 5 + ['#7c3aed'])
    ax.set_xlabel('Mean fold macro-NRMSE (outer-training SD)')
    fig.tight_layout(); fig.savefig(out / 'comparison.png', dpi=160); plt.close(fig)
    groups = group_summary[group_summary.model.isin(['JointET', 'GroupedET', 'IndividualET', 'NestedSelector'])]
    pivot = groups.pivot(index='group', columns='model', values='primary_fold_macro_nrmse')
    ax = pivot.plot.bar(figsize=(10, 4), rot=15)
    ax.set_ylabel('Mean fold macro-NRMSE'); ax.set_xlabel('Target group')
    ax.figure.tight_layout(); ax.figure.savefig(out / 'group_errors.png', dpi=160); plt.close(ax.figure)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].hist(interval_target.coverage, bins=12, color='#0891b2')
    axes[0].axvline(.9, color='black', linestyle='--'); axes[0].set_xlabel('Target marginal coverage')
    axes[0].set_ylabel('Number of targets')
    axes[1].scatter(interval_target.mean_width, interval_target.coverage, s=16)
    axes[1].axhline(.9, color='black', linestyle='--'); axes[1].set_xlabel('Mean width (processed response)')
    axes[1].set_ylabel('Coverage')
    fig.tight_layout(); fig.savefig(out / 'intervals.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    for mechanism, group in missing_summary.groupby('mechanism'):
        ax.errorbar(group.rate, group.primary_mean, yerr=group.primary_sd_over_seeds,
                    marker='o', label=mechanism, capsize=3)
    base = float(summary.set_index('model').loc['NestedSelector', 'primary_fold_macro_nrmse'])
    ax.axhline(base, color='black', linestyle='--', label='No additional missingness')
    ax.set_xlabel('Requested extra masking rate'); ax.set_ylabel('Mean fold macro-NRMSE')
    ax.legend(); fig.tight_layout(); fig.savefig(out / 'missingness.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    for flag, group in ood_table.groupby('ood_flag'):
        ax.scatter(group.robust_max_abs_z, group.sample_train_sd_rmse, s=15,
                   label='OOD flag=' + str(flag), alpha=.7)
    ax.set_xscale('symlog'); ax.set_xlabel('Maximum absolute robust z (training reference)')
    ax.set_ylabel('Sample normalized RMSE'); ax.legend()
    fig.tight_layout(); fig.savefig(out / 'ood.png', dpi=160); plt.close(fig)


def write_report(out, protocol, summary, groups, interval_group, missing_summary,
                 ood_metrics, style_summary, winners, final_winner, runtime):
    main = summary.set_index('model').loc['NestedSelector']
    joint = summary.set_index('model').loc['JointET']
    mean = summary.set_index('model').loc['Mean']
    table = ['|Model|Primary fold macro-NRMSE|Legacy pooled macro-NRMSE|OOF RMSE|Macro R2|',
             '|---|---:|---:|---:|---:|']
    for _, r in summary.iterrows():
        table.append('|%s|%.6f|%.6f|%.6f|%.6f|' % (r.model, r.primary_fold_macro_nrmse,
                     r.legacy_pooled_macro_nrmse, r.rmse, r.macro_r2))
    group_lines = ['|Group|Primary macro-NRMSE|90% marginal coverage|Mean width|',
                   '|---|---:|---:|---:|']
    for _, row in groups[groups.model == 'NestedSelector'].iterrows():
        interval = interval_group[interval_group.group == row['group']].iloc[0]
        group_lines.append('|%s|%.6f|%.4f|%.6f|' % (row['group'], row.primary_fold_macro_nrmse,
                            interval.coverage, interval.mean_width))
    coverage = float(interval_group.weighted_coverage.iloc[0])
    text = '''# Q1 v2：同批样本的冻结探索性再分析

## 主要实测结果

- 主结果为训练内选择器，不是按外测结果挑最好行。五外折选择：{winners}。
- 选择器主指标（折均、外训练SD）={primary:.6f}；旧全Y SD仅报告口径={pooled:.6f}；OOF RMSE={rmse:.6f}，宏R²={r2:.6f}。
- 相对Mean主指标变化={delta_mean:+.6f}，相对JointET={delta_joint:+.6f}。全部正负结果均保留。
- 全250部署点模型：{final_name}，leaf={final_leaf}。它的训练拟合不能作为泛化证据。

{table}

主指标为每外测目标RMSE/该外训练目标总体SD，再按50维及5折等权平均。旧全Y SD列只为对照，不参与选择。内层仍为内训练Y SD归一化负MSE；各外折3内折，候选、tie和leaf规则均按冻结协议。

## 目标分组、区间与角色

{group_table}

分组均精确保存于[target_groups.csv](<target_groups.csv>)，五组无重叠覆盖50维。potential_defect只是潜在、风格相关描述，不能解释成所有风格越低越好。区间模型与点模型分别内选，分组误差列为主200训练选择器而覆盖/宽度来自160proper/40cal校准器，二者中心不能混同。

90% split-conformal使用每外训练200中seed+1000+fold打乱的前160 proper和后40 cal；proper内重新选择六候选，不利用cal调参或重拟合。每目标k=ceil(41*.9)=37阶绝对残差，外测区间中心只来自该proper模型。总体单元边际覆盖={coverage:.4f}，并非50维同时覆盖，不能承诺每风格、缺失或OOD条件下90%。完整cal预测/残差/q及proper/cal/inner索引均落盘。

## 缺失、OOD与风格外推诊断

MCAR/MAR仅额外遮蔽原观测外测输入5/10/20%，三固定seed，不重训/重选。MAR保护ethanol锚，用外训练中位划分高低层，并以外训练高层比例校准3:1概率。实际率与每单元mask保存在CSV/NPZ中。跨seed误差条为固定seed的描述性SD，不是独立样本置信区间。

{missing_lines}

OOD仅以外训练拟合median/IQR、标准化空间NN；IQR/1.349≤1e-12时回退训练SD，再为1。任一|robust-z|>5或NN距离大于训练LOO-NN95%即flag。不删除任何样本。此高维启发式不是支持域证明或概率，flag及未flag样本数量/误差均报告；若flag很多，说明该门限筛选能力有限，而非这些观测均化学无效。

{ood_lines}

固定GroupKFold5按fine style整体留出，JointET leaf3：折均train-SD macroNRMSE={style_primary:.6f}，pooled RMSE={style_rmse:.6f}，宏R²={style_r2:.6f}。这是同批样本的新风格外推诊断，不是新生产商/批次外部独立验证，不加入主选择器。

## 化学特征与标尺边界

Chem只加3个预定义差：ethyl_hexanoate−ethyl_octanoate、ethyl_acetate−isopentyl_acetate、isoamyl_alcohol−isobutanol。两端经证据门禁均为log10且mg/L；正浓度时为log10浓度比，零替代处只能称正替代浓度比；不加交互、不猜aggregate恒等式。NoAggregate只去4个sum。所有中位数插补、缺失指示、X/Y缩放、组合特征及超参选择均在相关训练/proper训练分区内。

Y应称**原作者处理后感官响应**：逐品评员SD缩放和中心化再跨参与者平均，参与者不完全相同。内部Y StandardScaler仅为数值训练处理，不代表可以每属性μ/σ恢复原分。原始0–6仍不可识别，全部raw输出NA。不导出伪装原评分的代理等级。

来源：[原作者Trained panel方法](https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/#Sec21)、[作者公开工作簿](https://zenodo.org/records/10653704)（2026-10-23证据调查）；公共S4与赛题同批，不是外部验证。

## API、复跑与审计

- 独立v2 API见[接口说明](<interface.md>)，不改v1。全250点模型和5个160/40校准器独立保存。interval API默认calibrator1，返回其自身中心，不把q套在full250中心。
- [role_membership.csv](<role_membership.csv>)记录原序、outer/inner/proper/cal/deployment角色；[tuning.csv](<tuning.csv>)保留全部内折分数；[selection.csv](<selection.csv>)保留所有候选选择。
- [predictions.npz](<predictions.npz>)、[fold_metrics.csv](<fold_metrics.csv>)、[per_target_metrics.csv](<per_target_metrics.csv>)与全部候选OOF CSV可机器重算。
- 协议SHA256={protocol_hash}，单线程/usr/bin/python3，主实验运行约{runtime:.2f}秒；源码/输入/环境/命令见[run_manifest.json](<run_manifest.json>)。

```bash
/usr/bin/python3 赛道A-啤酒/code/research_v2/q1_research.py
/usr/bin/python3 赛道A-啤酒/code/research_v2/q1_validate.py
```

这是见过v1后对同250啤酒的本地冻结探索，不是注册确认性研究。不声称原分恢复、化学因果、所有维度高精度、规范盲品、新外部泛化或配方可酿造。
'''.format(winners=', '.join(winners), primary=main.primary_fold_macro_nrmse,
           pooled=main.legacy_pooled_macro_nrmse, rmse=main.rmse, r2=main.macro_r2,
           delta_mean=main.primary_fold_macro_nrmse-mean.primary_fold_macro_nrmse,
           delta_joint=main.primary_fold_macro_nrmse-joint.primary_fold_macro_nrmse,
           final_name=final_winner['candidate'], final_leaf=final_winner['leaf'],
           table='\n'.join(table), group_table='\n'.join(group_lines), coverage=coverage,
           missing_lines='\n'.join('- %s %.0f%%: 主指标 %.6f，seed SD %.6f。' %
                 (r.mechanism, r.rate*100, r.primary_mean, r.primary_sd_over_seeds)
                 for r in missing_summary.itertuples()),
           ood_lines='\n'.join('- %s: n=%d，折均宏NRMSE=%.6f。' %
                 (r.stratum, r.n, r.fold_mean_macro_nrmse) for r in ood_metrics.itertuples()),
           style_primary=style_summary['primary_fold_macro_nrmse'],
           style_rmse=style_summary['rmse'], style_r2=style_summary['macro_r2'],
           protocol_hash=EXPECTED_PROTOCOL, runtime=runtime)
    (out / 'report.md').write_text(text, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=str(OUT_DEFAULT))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    assert out == OUT_DEFAULT or OUT_DEFAULT in out.parents, 'Writes must remain within Q1 scope'
    out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    protocol, chem, x, y, features, targets, fold_id, legacy = read_inputs()
    seed = protocol['seed']; spec = protocol['q1']; beer = chem.beer.to_numpy()
    baseline_path = ROOT / '赛道A-啤酒/output/research_v2/baseline_manifest.json'
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))['files']
    assert all(sha(ROOT / p) == h for p, h in baseline.items()), 'Protected v1/input changed before Q1'
    groups = report_groups(protocol, targets)
    pd.DataFrame([{'group': name, 'target': targets[j], 'target_index': j}
                  for name, js in groups.items() for j in js]).to_csv(out / 'target_groups.csv', index=False)
    candidate_names = [c['id'] for c in spec['candidates']]
    predictions = {name: np.zeros_like(y) for name in candidate_names + ['NestedSelector']}
    predictions.update(legacy)
    tuning, selections, roles, fold_rows, group_fold_rows, target_fold_rows = [], [], [], [], [], []
    winners, main_models, detectors, scales = [], {}, {}, np.empty((5, 50))
    interval_center, interval_lower, interval_upper = np.zeros_like(y), np.zeros_like(y), np.zeros_like(y)
    interval_q, cal_rows, cal_q_rows = [], [], []
    ood_rows, ood_reference_rows = [], []
    missing_rows, missing_masks, missing_predictions, missing_specs = [], [], [], []
    cal_winners = []
    for fold in range(1, 6):
        tr, te = np.flatnonzero(fold_id != fold), np.flatnonzero(fold_id == fold)
        scales[fold-1] = y[tr].std(axis=0, ddof=0)
        append_roles(roles, 'main', fold, 'outer_train', tr, beer)
        append_roles(roles, 'main', fold, 'outer_test', te, beer)
        models, winner, _ = search_models(x, y, tr, 'main', fold, seed+fold, features, targets,
                                         protocol, beer, tuning, selections, roles, refit_all=True)
        winners.append(winner['candidate'])
        for name, model in models.items():
            predictions[name][te] = model.predict(x.iloc[te])
        selected_model = models[winner['candidate']]
        predictions['NestedSelector'][te] = predictions[winner['candidate']][te]
        detector = OODDetector().fit(x.iloc[tr]); detectors[fold] = detector
        diagnosis = detector.diagnose(x.iloc[te])
        for k, i in enumerate(te):
            ood_rows.append(dict(beer=int(beer[i]), row_index=int(i), outer_fold=fold,
                sample_train_sd_rmse=float(np.sqrt(np.mean(((y[i]-predictions['NestedSelector'][i])/scales[fold-1])**2))),
                **{key: value[k] for key, value in diagnosis.items()}))
        for j, field in enumerate(features):
            ood_reference_rows.append({'context': 'main', 'outer_fold': fold, 'feature': field,
                'median': detector.median[j], 'robust_scale': detector.robust_scale[j],
                'fallback_sd': bool(detector.fallback_sd[j]), 'fallback_one': bool(detector.fallback_one[j]),
                'nn_threshold': detector.nn_threshold})
        main_models[fold] = selected_model
        joblib.dump(bundle(selected_model, detector, protocol, features, targets, winner, tr, beer,
                           role='outer200_point', outer_fold=fold), out / ('outer_model_%d.joblib' % fold), compress=3)
        proper_order = np.random.RandomState(seed+1000+fold).permutation(tr)
        proper, cal = proper_order[:160], proper_order[160:]
        append_roles(roles, 'calibration', fold, 'proper_train', proper, beer)
        append_roles(roles, 'calibration', fold, 'calibration', cal, beer)
        append_roles(roles, 'calibration', fold, 'outer_test', te, beer)
        cal_models, cal_winner, _ = search_models(x, y, proper, 'calibration', fold, seed+fold,
            features, targets, protocol, beer, tuning, selections, roles)
        cal_winners.append(cal_winner['candidate'])
        proper_model = cal_models[cal_winner['candidate']]
        cal_pred = proper_model.predict(x.iloc[cal])
        residual = np.abs(y[cal] - cal_pred)
        k_order = int(math.ceil((len(cal)+1)*(1.-spec['intervals']['alpha'])))
        q = np.sort(residual, axis=0)[k_order-1] if k_order <= len(cal) else np.full(50, np.inf)
        interval_q.append(q)
        center = proper_model.predict(x.iloc[te])
        interval_center[te], interval_lower[te], interval_upper[te] = center, center-q, center+q
        for row, i in enumerate(cal):
            for j, target in enumerate(targets):
                cal_rows.append({'outer_fold': fold, 'beer': int(beer[i]), 'cal_position': row,
                    'target': target, 'observed': y[i,j], 'prediction': cal_pred[row,j],
                    'abs_residual': residual[row,j]})
        for j, target in enumerate(targets):
            cal_q_rows.append({'outer_fold': fold, 'target': target, 'n_cal': len(cal),
                               'order_k': k_order, 'alpha': .1, 'q': q[j]})
        proper_detector = OODDetector().fit(x.iloc[proper])
        joblib.dump(bundle(proper_model, proper_detector, protocol, features, targets, cal_winner, proper, beer,
            role='proper160_cal40_interval', outer_fold=fold, q=q, alpha=.1,
            calibration_beer=[int(beer[i]) for i in cal], calibration_predictions=cal_pred,
            calibration_abs_residual=residual), out / ('calibrator_%d.joblib' % fold), compress=3)
        for mechanism_index, mechanism in enumerate(spec['missingness']['mechanisms']):
            for rate_index, rate in enumerate(spec['missingness']['rates']):
                for base_seed in spec['missingness']['seeds']:
                    derived = base_seed + 100*fold + 10000*(mechanism_index*3+rate_index)
                    masked, mask, info = make_missing(x, tr, te, rate, mechanism, derived)
                    pred = selected_model.predict(masked)
                    missing_rows.append(dict(outer_fold=fold, mechanism=mechanism, rate=rate,
                        base_seed=base_seed, derived_seed=derived, **info,
                        **metrics(y[te], pred, scales[fold-1])))
                    missing_masks.append(mask); missing_predictions.append(pred)
                    missing_specs.append((fold, mechanism_index, rate_index, base_seed, derived))
        print('finished outer fold', fold, 'elapsed', round(time.time()-start,2), flush=True)
    # All main and legacy scores, target/group diagnostics, using no result-driven selection.
    for name, pred in predictions.items():
        assert np.isfinite(pred).all()
        for fold in range(1, 6):
            te = np.flatnonzero(fold_id == fold); scale = scales[fold-1]
            fold_rows.append(dict(model=name, outer_fold=fold, n_test=len(te), **metrics(y[te], pred[te], scale)))
            for group, js in groups.items():
                group_fold_rows.append(dict(model=name, outer_fold=fold, group=group, n_targets=len(js),
                                           **metrics(y[te][:,js], pred[te][:,js], scale[js])))
            for j, target in enumerate(targets):
                target_fold_rows.append({'model': name, 'outer_fold': fold, 'target': target,
                    'train_sd': scale[j], 'rmse': float(np.sqrt(np.mean((y[te,j]-pred[te,j])**2))),
                    'nrmse': float(np.sqrt(np.mean((y[te,j]-pred[te,j])**2))/scale[j])})
        pd.concat([chem.iloc[:,:3], pd.DataFrame(pred,columns=targets)],axis=1).to_csv(out/('oof_%s.csv'%name),index=False)
    fold_table = pd.DataFrame(fold_rows)
    summary_rows = []
    per_target = []
    for name, pred in predictions.items():
        met = metrics(y, pred, y.std(axis=0))
        met['legacy_pooled_macro_nrmse'] = met.pop('macro_nrmse')
        summary_rows.append(dict(model=name, primary_fold_macro_nrmse=float(fold_table[fold_table.model==name].macro_nrmse.mean()), **met))
        for j, target in enumerate(targets):
            met_j = metrics(y[:,j:j+1],pred[:,j:j+1],y[:,j:j+1].std(axis=0))
            per_target.append(dict(model=name, target=target, **met_j))
    summary = pd.DataFrame(summary_rows)
    group_fold = pd.DataFrame(group_fold_rows)
    group_summary = group_fold.groupby(['model','group'],sort=False).macro_nrmse.mean().reset_index(name='primary_fold_macro_nrmse')
    coverage = (y >= interval_lower) & (y <= interval_upper)
    widths = interval_upper - interval_lower
    interval_target = pd.DataFrame({'target': targets, 'coverage': coverage.mean(axis=0), 'mean_width': widths.mean(axis=0)})
    interval_group = pd.DataFrame([{'group': group, 'n_targets': len(js),
        'coverage': float(coverage[:,js].mean()), 'mean_width': float(widths[:,js].mean()),
        'weighted_coverage': float(coverage.mean())} for group, js in groups.items()])
    interval_fold_rows = [dict(outer_fold=fold, target=t, coverage=float(coverage[fold_id==fold,j].mean()),
        mean_width=float(widths[fold_id==fold,j].mean())) for fold in range(1,6) for j,t in enumerate(targets)]
    missing_table = pd.DataFrame(missing_rows)
    missing_by_seed = missing_table.groupby(['mechanism','rate','base_seed'],sort=False).macro_nrmse.mean().reset_index(name='primary')
    missing_summary = missing_by_seed.groupby(['mechanism','rate'],sort=False).primary.agg(['mean','std']).reset_index().rename(columns={'mean':'primary_mean','std':'primary_sd_over_seeds'})
    ood_table = pd.DataFrame(ood_rows).sort_values('row_index')
    ood_metrics_rows = []
    for flag in (False, True):
        idx = ood_table.loc[ood_table.ood_flag==flag,'row_index'].to_numpy(int)
        if len(idx):
            values = [metrics(y[sel], predictions['NestedSelector'][sel], scales[f-1])['macro_nrmse']
                      for f in range(1,6) for sel in [idx[fold_id[idx]==f]] if len(sel)]
            ood_metrics_rows.append({'stratum': 'flagged' if flag else 'unflagged', 'n': len(idx),
                'nonempty_folds': len(values), 'fold_mean_macro_nrmse': float(np.mean(values)),
                'pooled_rmse': float(np.sqrt(np.mean((y[idx]-predictions['NestedSelector'][idx])**2)))})
    ood_metrics = pd.DataFrame(ood_metrics_rows)
    # Style extrapolation is fixed and excluded from candidate selection.
    style_pred = np.zeros_like(y); style_fold = np.zeros(len(y),dtype=int); style_rows=[]
    for fold, (tr,te) in enumerate(GroupKFold(5).split(x,y,chem.tasting_category_fine),1):
        append_roles(roles,'style_extrapolation',fold,'train',tr,beer)
        append_roles(roles,'style_extrapolation',fold,'test',te,beer)
        model=make_model('JointET',3,features,targets,protocol).fit(x.iloc[tr],y[tr])
        style_pred[te]=model.predict(x.iloc[te]);style_fold[te]=fold
        style_rows.append(dict(outer_fold=fold,n_train=len(tr),n_test=len(te),**metrics(y[te],style_pred[te],y[tr].std(axis=0))))
    style_summary=metrics(y,style_pred,y.std(axis=0))
    style_summary['primary_fold_macro_nrmse']=float(np.mean([r['macro_nrmse'] for r in style_rows]))
    # Deployment tuning uses legacy full-data inner seed+100, separate from all evaluation.
    all_idx=np.arange(len(y));append_roles(roles,'deployment',0,'full_train',all_idx,beer)
    final_models,final_winner,_=search_models(x,y,all_idx,'deployment',0,seed+100,features,targets,
        protocol,beer,tuning,selections,roles)
    final_model=final_models[final_winner['candidate']]
    final_detector=OODDetector().fit(x)
    joblib.dump(bundle(final_model,final_detector,protocol,features,targets,final_winner,all_idx,beer,
        role='full250_point_only'),out/'point_model.joblib',compress=3)
    pd.concat([chem.iloc[:,:3],pd.DataFrame(final_model.predict(x),columns=targets)],axis=1).to_csv(out/'predictions_fitted_processed.csv',index=False)
    pd.concat([chem.iloc[:,:3],pd.DataFrame(np.nan,index=range(len(y)),columns=targets)],axis=1).to_csv(out/'original_raw_0_6_UNIDENTIFIABLE.csv',index=False)
    # Pair every fold against the original frozen OOF and training means, no p-value claim.
    paired=[]
    pivot=fold_table.pivot(index='outer_fold',columns='model',values='macro_nrmse')
    for f in pivot.index:
        for model in candidate_names+['NestedSelector']:
            for reference in ['Mean','LegacyExtraTrees','LegacyNestedSelector']:
                paired.append({'outer_fold':int(f),'model':model,'reference':reference,
                               'delta_macro_nrmse':float(pivot.loc[f,model]-pivot.loc[f,reference])})
    tables={'metrics.csv':summary,'fold_metrics.csv':fold_table,'per_target_metrics.csv':pd.DataFrame(per_target),
        'per_target_fold_metrics.csv':pd.DataFrame(target_fold_rows),'group_metrics.csv':group_summary,
        'group_fold_metrics.csv':group_fold,'role_membership.csv':pd.DataFrame(roles),
        'tuning.csv':pd.DataFrame(tuning),'selection.csv':pd.DataFrame(selections),
        'calibration_residuals.csv':pd.DataFrame(cal_rows),'calibration_quantiles.csv':pd.DataFrame(cal_q_rows),
        'interval_per_target.csv':interval_target,'interval_group.csv':interval_group,
        'interval_fold_target.csv':pd.DataFrame(interval_fold_rows),'missingness_fold.csv':missing_table,
        'missingness_seed.csv':missing_by_seed,'missingness_summary.csv':missing_summary,
        'ood_diagnostics.csv':ood_table,'ood_stratified_metrics.csv':ood_metrics,
        'ood_reference.csv':pd.DataFrame(ood_reference_rows),'style_extrapolation_fold.csv':pd.DataFrame(style_rows),
        'paired_fold_differences.csv':pd.DataFrame(paired),
        'cv_folds.csv':pd.DataFrame({'beer':beer,'outer_fold':fold_id}),
        'style_extrapolation_membership.csv':pd.DataFrame({'beer':beer,'style':chem.tasting_category_fine,'fold':style_fold})}
    for filename,table in tables.items():table.to_csv(out/filename,index=False)
    np.savez_compressed(out/'predictions.npz',beer=beer,targets=np.array(targets),model_names=np.array(list(predictions)),
        y=y,predictions=np.stack(list(predictions.values())),fold_id=fold_id,train_sd=scales,
        interval_center=interval_center,interval_lower=interval_lower,interval_upper=interval_upper,
        interval_q=np.array(interval_q),style_predictions=style_pred,style_fold=style_fold)
    np.savez_compressed(out/'missingness.npz',masks=np.stack(missing_masks),predictions=np.stack(missing_predictions),
        specs=np.array(missing_specs,dtype=np.int64),features=np.array(features),
        test_indices=np.stack([np.flatnonzero(fold_id==f) for f in range(1,6)]))
    json_write(out/'style_extrapolation_summary.json',style_summary)
    json_write(out/'run_summary.json',{'winners':winners,'calibrator_winners':cal_winners,
        'deployment':final_winner,'protocol_sha256':EXPECTED_PROTOCOL,'features':features,'targets':targets,
        'main_primary':float(summary.set_index('model').loc['NestedSelector','primary_fold_macro_nrmse']),
        'interval_marginal_coverage':float(coverage.mean()),'interval_mean_width':float(widths.mean()),
        'n_ood_flagged':int(ood_table.ood_flag.sum()),'runtime_seconds':time.time()-start,
        'deployment_inner_seed':seed+100})
    create_figures(out,summary,group_summary,interval_target,missing_summary,ood_table)
    write_report(out,protocol,summary,group_summary,interval_group,missing_summary,ood_metrics,
                 style_summary,winners,final_winner,time.time()-start)
    assert all(sha(ROOT/p)==h for p,h in baseline.items()),'Protected v1/input changed during Q1'
    source_files=sorted(CODE.glob('q1*.py'))
    input_paths=[DATA/'1.csv',DATA/'4.csv',LEGACY/'cv_folds.csv',LEGACY/'oof_ExtraTrees.csv',
                 LEGACY/'oof_NestedSelector.csv',EVIDENCE/'q1_log_ratio_gate.csv',PROTOCOL]
    manifest={'protocol_sha256':EXPECTED_PROTOCOL,'command':[sys.executable]+sys.argv,
        'python':sys.version,'platform':platform.platform(),'versions':{'numpy':np.__version__,
        'pandas':pd.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__,'joblib':joblib.__version__},
        'threads':{k:os.environ[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')},
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in source_files},
        'input_sha256':{str(p.relative_to(ROOT)):sha(p) for p in input_paths},
        'seed':seed,'proper_seed_rule':'seed+1000+fold','inner_seed_rule':'seed+fold',
        'deployment_inner_seed':seed+100,'missing_seed_rule':spec['missingness']['seed_rule'],
        'runtime_seconds':time.time()-start,'protected_files_checked':len(baseline),
        'protected_files_unchanged':True,'scientific_artifact_sha256':{p.name:sha(p) for p in sorted(out.glob('*'))
        if p.is_file() and p.suffix in ('.csv','.npz')},'output_dir':str(out)}
    json_write(out/'run_manifest.json',manifest)
    print('Q1 DONE',json.dumps({'runtime_seconds':time.time()-start,'winners':winners,
        'primary':float(summary.set_index('model').loc['NestedSelector','primary_fold_macro_nrmse']),
        'coverage':float(coverage.mean())}),flush=True)


if __name__=='__main__':
    main()
