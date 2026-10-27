#!/usr/bin/env python3
"""Independent saved-output checks; does not import either training module."""
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import linalg, stats
from retrain_common import build_outer_roles


def _assert(ok, message):
    if not bool(ok):
        raise ValueError('Saved-result verification: ' + message)


def _close(a, b, message, protocol):
    cfg = protocol['reproducibility']
    _assert(np.allclose(np.asarray(a, float), np.asarray(b, float),
                        rtol=cfg['numeric_rtol'], atol=cfg['numeric_atol'], equal_nan=False), message)


def _identities(frame, data, beer_column, target_column, observed_column):
    b = {int(v): i for i, v in enumerate(data['beer'])}
    t = {v: i for i, v in enumerate(data['targets'])}
    rows = np.asarray([b[int(v)] for v in frame[beer_column]], int)
    cols = np.asarray([t[v] for v in frame[target_column]], int)
    _assert(np.isfinite(frame[observed_column].to_numpy(float)).all(), 'observed values finite')
    return rows, cols, data['y'][rows, cols]


def verify_q1(root, data, protocol):
    root = Path(root)
    oof = pd.read_csv(root / 'oof.csv.gz')
    names = [s['id'] for s in protocol['q1']['selection_candidates']] + ['StyleMean', 'Selector']
    n, t = len(data['beer']), len(data['targets'])
    _assert(len(oof) == n*t*len(names), 'Q1 complete OOF shape')
    _assert(set(oof.model) == set(names), 'Q1 candidate identities')
    _assert(not oof.duplicated(['model', 'beer', 'target']).any(), 'Q1 unique OOF keys')
    rows, cols, truth = _identities(oof, data, 'beer', 'target', 'observed')
    _close(oof.observed, truth, 'Q1 true responses from official input', protocol)
    _close(oof.residual, truth-oof.predicted.to_numpy(), 'Q1 saved residuals', protocol)
    roles = build_outer_roles(data, protocol)
    fold_for_row = np.zeros(n, int)
    sd = {}
    for role in roles:
        fold_for_row[role['test']] = role['fold']
        sd[role['fold']] = np.maximum(np.std(data['y'][role['train']], axis=0), protocol['q1']['target_sd_floor'])
    _assert(np.array_equal(oof['fold'], fold_for_row[rows]), 'Q1 OOF role membership')
    _close(oof.training_sd, [sd[int(f)][j] for f, j in zip(oof['fold'], cols)], 'Q1 training SD', protocol)
    target = oof.groupby(['fold', 'model', 'target'], sort=True).agg(
        mse=('residual', lambda a: np.mean(np.square(a))), sd=('training_sd', 'first'))
    target['nrmse'] = np.sqrt(target['mse']) / target['sd']
    fold = target.groupby(['fold', 'model'])['nrmse'].mean()
    saved_fold = pd.read_csv(root / 'fold_metrics.csv').set_index(['fold', 'model']).macro_nrmse.sort_index()
    _close(fold.sort_index(), saved_fold, 'Q1 fold macro errors', protocol)
    selection = pd.read_csv(root / 'selection.csv')
    for role in roles:
        f = role['fold']
        chosen = selection[(selection.context == 'outer') & (selection['fold'] == f)].iloc[0].selected
        sub = oof[oof['fold'] == f]
        a = sub[sub.model == 'Selector'].set_index(['beer', 'target']).predicted.sort_index()
        b = sub[sub.model == chosen].set_index(['beer', 'target']).predicted.sort_index()
        _close(a, b, 'Q1 selector equals training-selected candidate', protocol)
    intervals = pd.read_csv(root / 'intervals.csv.gz')
    _assert(len(intervals) == n*t and not intervals.duplicated(['beer', 'target']).any(), 'Q1 complete interval keys')
    ir, ic, truth = _identities(intervals, data, 'beer', 'target', 'observed')
    _close(intervals.observed, truth, 'Q1 interval truth', protocol)
    _assert(np.array_equal(intervals['fold'], fold_for_row[ir]), 'Q1 interval outer-role membership')
    _close(intervals.lower, intervals.center-intervals.q, 'Q1 lower own-center endpoint', protocol)
    _close(intervals.upper, intervals.center+intervals.q, 'Q1 upper own-center endpoint', protocol)
    fits = pd.read_csv(root / 'fit_predictions.csv.gz')
    alpha = protocol['q1']['interval']['alpha']
    for role in roles:
        f = role['fold']
        cal = fits[(fits.context == 'proper') & (fits.fit_role == 'cal') & (fits['fold'] == f)]
        _assert(set(cal.beer) == set(data['beer'][role['cal']]), 'Q1 cal identities')
        _assert(len(cal) == len(role['cal'])*t and not cal.duplicated(['beer','target']).any(), 'Q1 complete unique cal predictions')
        _, _, cal_truth = _identities(cal, data, 'beer', 'target', 'observed')
        _close(cal.observed, cal_truth, 'Q1 calibration labels bound to official inputs', protocol)
        _close(cal.residual, cal.observed-cal.predicted, 'Q1 calibration residuals', protocol)
        for name in data['targets']:
            _assert(set(cal[cal.target == name].beer) == set(data['beer'][role['cal']]), 'Q1 complete per-target calibration keys')
        selected = selection[(selection.context == 'proper') & (selection['fold'] == f)].iloc[0].selected
        _assert(set(cal.model) == {selected}, 'Q1 cal own proper model')
        k = math.ceil((len(role['cal'])+1)*(1-alpha))
        for name in data['targets']:
            c = cal[cal.target == name]
            q = np.sort(np.abs(c.observed.to_numpy()-c.predicted.to_numpy()))[k-1]
            sub = intervals[(intervals['fold'] == f) & (intervals.target == name)]
            _close(sub.q, q, 'Q1 exact cal order statistic', protocol)
            _assert(set(sub.proper_selected) == {selected} and set(sub.order_k) == {k}, 'Q1 proper/quantile IDs')
    covered = (intervals.observed >= intervals.lower) & (intervals.observed <= intervals.upper)
    _assert(np.array_equal(covered, intervals.covered.astype(bool)), 'Q1 interval coverage flags')
    per_model = {}
    for name in names:
        sub = oof[oof.model == name]
        den = sub.groupby('target')['observed'].transform(lambda a: np.sum((a-a.mean())**2))
        num = sub.groupby('target').residual.transform(lambda a: np.sum(a**2))
        # Constant response dimensions are separately disclosed by training code.
        r2 = np.where(den > 0, 1-num/np.maximum(den, 1e-300), np.where(num == 0, 1., 0.))
        per_model[name] = {'primary_macro_nrmse': float(fold.xs(name, level='model').mean()),
                           'pooled_oof_macro_r2': float(np.mean(r2)),
                           'pooled_oof_rmse': float(np.sqrt(np.mean(sub.residual**2)))}
    return {'passed': True, 'oof_cells': len(oof), 'interval_cells': len(intervals),
            'calibration_quantiles_recomputed_from_saved_cal_predictions': True,
            'marginal_cell_coverage': float(covered.mean()),
            'mean_interval_width': float((intervals.upper-intervals.lower).mean()),
            'per_model': per_model}


def _rank_residual(a, styles):
    a = np.asarray(a, float)
    med = np.array([np.median(c[np.isfinite(c)]) if np.isfinite(c).any() else 0. for c in a.T])
    ranks = stats.rankdata(np.where(np.isnan(a), med, a), method='average', axis=0)
    ranks -= ranks.mean(axis=0)
    sd = np.sqrt(np.mean(ranks*ranks, axis=0))
    z = ranks/np.where(sd > 1e-12, sd, 1.)
    for style in np.unique(styles):
        ix = styles == style
        z[ix] -= z[ix].mean(axis=0)
    return z


def verify_q2(root, data, protocol):
    root = Path(root)
    pairs = pd.read_csv(root/'all_pairs.csv')
    top = pd.read_csv(root/'top3.csv')
    p, t, n = len(data['molecules']), len(data['targets']), len(data['beer'])
    _assert(len(pairs) == p*t and not pairs.duplicated(['target', 'feature']).any(), 'Q2 full pair coverage')
    _assert(len(top) == 3*t and not top.duplicated(['target', 'feature']).any(), 'Q2 150 unique Top3')
    for name in data['targets']:
        sub = pairs[pairs.target == name]
        _assert(set(sub.feature) == set(data['molecules']), 'Q2 complete candidate identities')
        _assert(list(top[top.target == name].consensus_rank) == [1, 2, 3], 'Q2 unchanged rank order')
    authoritative = pairs[pairs.consensus_rank <= 3].set_index(['target','feature']).sort_index()
    actual_top = top.set_index(['target','feature']).sort_index()
    _assert(authoritative.index.equals(actual_top.index), 'Q2 Top3 binds to full-pair authoritative selection')
    _assert(list(authoritative.columns) == list(actual_top.columns), 'Q2 Top3/full pair columns')
    for column in authoritative.columns:
        if pd.api.types.is_numeric_dtype(authoritative[column]):
            _close(actual_top[column], authoritative[column], 'Q2 Top3/full-pair '+column, protocol)
        else:
            _assert(np.array_equal(actual_top[column].to_numpy(),authoritative[column].to_numpy()), 'Q2 Top3/full-pair '+column)
    index = pd.MultiIndex.from_product([data['molecules'], data['targets']], names=['feature', 'target'])
    ordered = pairs.set_index(['feature', 'target']).loc[index]
    with np.load(root/'null_statistics.npz', allow_pickle=False) as saved:
        null = saved['absolute_correlation']
        perm = saved['source_row_indices']
        observed = saved['observed_absolute_correlation']
        _assert(list(saved['molecules']) == data['molecules'] and list(saved['targets']) == data['targets'], 'Q2 NPZ axes')
    b = protocol['q2']['null']['permutations']
    _assert(null.shape == (b, p, t) and perm.shape == (b, n), 'Q2 null artifact dimensions')
    xr = _rank_residual(data['x'].loc[:, data['molecules']].to_numpy(), data['styles'])
    yr = _rank_residual(data['y'], data['styles'])
    denominator = np.sqrt(np.sum(xr*xr, axis=0))[:, None] * np.sqrt(np.sum(yr*yr, axis=0))[None, :]
    def correlation(y):
        cross = linalg.blas.dgemm(1., xr.T, y)
        return np.clip(np.divide(cross, denominator, out=np.zeros_like(cross), where=denominator > 1e-12), -1., 1.)
    actual = np.abs(correlation(yr))
    _close(observed, actual, 'Q2 observed correlation from raw data', protocol)
    _close(ordered.adjusted_rank_correlation.abs().to_numpy().reshape(p,t), observed, 'Q2 pair statistic', protocol)
    for replicate, indices in enumerate(perm):
        _assert(np.array_equal(np.sort(indices), np.arange(n)), 'Q2 permutation bijection')
        _assert(np.array_equal(data['styles'][indices], data['styles']), 'Q2 permutation stays within style')
        _close(null[replicate], np.abs(correlation(yr[indices])), 'Q2 every null statistic recomputed', protocol)
    pvalue = (1+np.sum(null >= observed[None, :, :], axis=0))/(1+b)
    qvalue = stats.false_discovery_control(pvalue.ravel(), method='bh').reshape(p,t)
    _close(ordered.permutation_p.to_numpy().reshape(p,t), pvalue, 'Q2 plus-one p-values', protocol)
    _close(ordered.bh_q.to_numpy().reshape(p,t), qvalue, 'Q2 full-family BH', protocol)
    selections = pd.read_csv(root/'bootstrap_selections.csv.gz')
    for scheme in ('style_stratified', 'ordinary_pairs'):
        total = protocol['q2']['bootstrap'][scheme]
        sub = selections[(selections.scheme == scheme) & (selections.method == 'consensus')]
        _assert(len(sub) == total*3*t and not sub.duplicated(['replicate', 'target', 'rank']).any(), 'Q2 bootstrap coverage')
        counts = sub.groupby(['feature', 'target']).size().reindex(index, fill_value=0).to_numpy()
        _close(ordered[scheme+'_consensus_frequency'], counts/total, 'Q2 bootstrap frequency recount', protocol)
    pred = pd.read_csv(root/'oof_predictions.csv.gz')
    names = ['StyleMean','SelectedTop3','Top3GroupUnion','Full217','Full217MinusGroups']
    _assert(len(pred) == len(names)*n*t and not pred.duplicated(['model','beer','target']).any(), 'Q2 complete numeric OOF')
    rows, cols, truth = _identities(pred,data,'beer','target','observed_processed_y')
    _close(pred.observed_processed_y, truth, 'Q2 raw processed target truth', protocol)
    _close(pred.error, pred.predicted_processed_y.to_numpy()-truth, 'Q2 errors', protocol)
    fold_for_row = np.zeros(n,int)
    scales = {}
    for role in build_outer_roles(data, protocol):
        fold_for_row[role['test']] = role['fold']
        scales[role['fold']] = np.maximum(np.std(data['y'][role['train']],axis=0),1e-12)
    _assert(np.array_equal(pred['fold'],fold_for_row[rows]),'Q2 OOF roles')
    _close(pred.train_population_sd,[scales[int(f)][j] for f,j in zip(pred['fold'],cols)],'Q2 training SD',protocol)
    recalculated=pred.groupby(['fold','model','target']).agg(mse=('error',lambda a:np.mean(a*a)),sd=('train_population_sd','first'))
    recalculated['nrmse']=np.sqrt(recalculated.mse)/recalculated.sd
    saved_errors=pd.read_csv(root/'fold_target_errors.csv').set_index(['fold','model','target']).nrmse.sort_index()
    _close(recalculated.nrmse.sort_index(),saved_errors,'Q2 fold errors from saved predictions',protocol)
    comparisons=pred.groupby(['model','fold','target']).agg(mse=('error',lambda a:np.mean(a*a)),sd=('train_population_sd','first'))
    comparisons['nrmse']=np.sqrt(comparisons.mse)/comparisons.sd
    mean_target=comparisons.nrmse.groupby(['model','target']).mean()
    better={name:mean_target['SelectedTop3'][name] < mean_target['StyleMean'][name] for name in data['targets']}
    screen=protocol['q2']['priority_screen']
    expected=(top.style_stratified_consensus_frequency>=screen['stratified_frequency_min']) & (top.bh_q<=screen['fdr_max']) & top.target.map(better)
    _assert(np.array_equal(expected,top.priority_screen.astype(bool)),'Q2 priority screen reconstructed')
    return {'passed':True,'pair_rows':len(pairs),'top3_rows':len(top),'null_statistics_recomputed':int(null.size),
            'oof_cells':len(pred),'priority_screen_count':int(expected.sum()),
            'minimum_permutation_p':float(pvalue.min()), 'fdr_discoveries':int(np.sum(qvalue<=.05)),
            'mean_outer_nrmse':{name:float(recalculated.xs(name,level='model').nrmse.mean()) for name in names}}


def verify_outputs(root, data, protocol, modules):
    functions={'q1':verify_q1,'q2':verify_q2}
    return {name:functions[name](Path(root)/name,data,protocol) for name in modules}
