# AI-assisted research diagnostics: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""Postprocess fixed Q3 outputs and independently contract warned linear algebra.
No candidate/model selection, no writes outside the Q3 v2 output scope.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.special import softmax
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import KFold
import matplotlib.pyplot as plt

SEED = 20261023
AGG = ['kcalperc', 'esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum']


def save_table(out, name, frame):
    options = {'compression': {'method': 'gzip', 'mtime': 0}} if name.endswith('.gz') else {}
    frame.to_csv(out / name, index=False, **options)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fit_transform(a, audit):
    raw = audit.set_index('feature').loc[a.columns, 'storage_transform'].eq('identity').to_numpy()
    x = a.to_numpy(float)
    median = np.nanmedian(x, axis=0)
    scale_raw = np.array([np.nanmedian(v[v > 0]) if np.any(v > 0) else 1. for v in x[:, raw].T])
    def work(frame):
        v = np.asarray(frame, dtype=float)
        v = np.where(np.isfinite(v), v, median)
        v[:, raw] = np.log1p(np.maximum(v[:, raw], 0) / scale_raw)
        return v
    w = work(a)
    center = w.mean(axis=0)
    sd = w.std(axis=0, ddof=1)
    sd = np.where(sd > 1e-8, sd, 1.)
    return (lambda x: (work(x) - center) / sd), (w - center) / sd


def numerical_crosscheck(root, out):
    """Independent expressions, not a second scientific candidate or new holdout."""
    d = pd.read_csv(root / '题目/初赛赛题/赛道A/附件/1.csv')
    features = list(d.columns[3:])
    audit = pd.read_csv(root / '赛道A-啤酒/output/q3/scale_threshold_audit.csv')
    membership = pd.read_csv(out / 'split_membership.csv')
    sampleidx = pd.read_csv(out / 'evaluation_sample_index.csv')
    samples = np.load(out / 'evaluation_samples.npz')['native']
    bybeer = d.set_index('beer', drop=False)
    max_cov, max_chol, max_score, max_probability, max_ridge_coef, max_ridge_prediction = 0., 0., 0., 0., 0., 0.
    ridge_n, checks, role_rows = 0, [], []
    for split in range(9):
        role_data = {}
        for role in ['A_generator', 'B_recognizer', 'C_real_holdout']:
            ids = membership[(membership.split == split) & (membership.role == role)].beer
            role_data[role] = bybeer.loc[ids].reset_index(drop=True)
        a, b, c = [role_data[k] for k in ['A_generator', 'B_recognizer', 'C_real_holdout']]
        for role, train in [('A', a), ('B', b)]:
            _, z = fit_transform(train[features], audit)
            residual = z.copy()
            for label in np.unique(train.tasting_category_fine):
                mask = train.tasting_category_fine.to_numpy() == label
                residual[mask] -= z[mask].mean(axis=0)
            lw = LedoitWolf().fit(residual)
            centered = residual - residual.mean(axis=0)
            covariance = np.einsum('ni,nj->ij', centered, centered, optimize=False) / len(centered)
            explicit = (1 - lw.shrinkage_) * covariance + lw.shrinkage_ * np.trace(covariance) / len(features) * np.eye(len(features))
            error = float(np.max(np.abs(lw.covariance_ - explicit)))
            max_cov = max(max_cov, error)
            checks.append(np.allclose(lw.covariance_, explicit, rtol=1e-9, atol=1e-11))
            chol = np.linalg.cholesky(lw.covariance_ + np.eye(len(features)) * 1e-6)
            reconstructed = np.einsum('ik,jk->ij', chol, chol, optimize=False)
            cholerror = float(np.max(np.abs(reconstructed - (explicit + np.eye(len(features)) * 1e-6))))
            max_chol = max(max_chol, cholerror)
            checks.append(np.allclose(reconstructed, explicit + np.eye(len(features)) * 1e-6, rtol=1e-9, atol=1e-11))
            role_rows.append(dict(split=split, role=role, covariance_max_abs_error=error, cholesky_max_abs_error=cholerror))
        bt, zb = fit_transform(b[features], audit)
        clf = LogisticRegression(C=.03, class_weight='balanced', max_iter=2000, random_state=SEED).fit(zb, b.tasting_category_fine)
        eval_samples = samples[sampleidx.split.to_numpy() == split]
        x = np.vstack([zb, bt(c[features]), bt(eval_samples)])
        manual_scores = np.einsum('ij,kj->ik', x, clf.coef_, optimize=False) + clf.intercept_
        native_scores = clf.decision_function(x)
        max_score = max(max_score, float(np.max(np.abs(native_scores - manual_scores))))
        checks.append(np.allclose(native_scores, manual_scores, rtol=1e-9, atol=1e-11))
        manual_probability = softmax(manual_scores, axis=1)
        native_probability = clf.predict_proba(x)
        max_probability = max(max_probability, float(np.max(np.abs(manual_probability - native_probability))))
        checks.append(np.allclose(native_probability, manual_probability, rtol=1e-9, atol=1e-11))
        # Ridge SVD fitted coefficients vs independent alpha10 dual-system solve.
        predictors = [f for f in features if f not in AGG]
        kfold = KFold(3, shuffle=True, random_state=SEED + 30000 + split)
        partitions = [(tr, te) for tr, te in kfold.split(a)] + [(np.arange(len(a)), np.arange(len(a)))]
        for tr, te in partitions:
            transform, xt = fit_transform(a.iloc[tr][predictors], audit)
            xv = transform(a.iloc[te][predictors])
            for f in AGG:
                y = a.iloc[tr][f].to_numpy(float)
                keep = np.isfinite(y)
                y0 = y[keep]
                sd = y0.std(ddof=1)
                sd = sd if sd > 1e-10 else 1.
                target = (y0 - y0.mean()) / sd
                xx = xt[keep]
                reg = Ridge(alpha=10., solver='svd').fit(xx, target)
                mean_x, mean_y = xx.mean(axis=0), target.mean()
                centered = xx - mean_x
                gram = np.einsum('ij,kj->ik', centered, centered, optimize=False)
                dual = np.linalg.solve(gram + 10. * np.eye(len(xx)), target - mean_y)
                coefficient = np.einsum('ij,i->j', centered, dual, optimize=False)
                intercept = mean_y - np.dot(mean_x, coefficient)
                predicted = np.einsum('ij,j->i', xv, coefficient, optimize=False) + intercept
                fitted_prediction = reg.predict(xv)
                max_ridge_coef = max(max_ridge_coef, float(np.max(np.abs(reg.coef_ - coefficient))))
                max_ridge_prediction = max(max_ridge_prediction, float(np.max(np.abs(fitted_prediction - predicted))))
                checks.append(np.allclose(fitted_prediction, predicted, rtol=1e-9, atol=1e-11))
                ridge_n += 1
    # Retain exact triggering operands' provenance, bounds, warning sites and three-backend differences.
    import warnings
    from scipy.linalg.blas import dgemm
    products = []
    cases = [('Logistic_B_C_retained_G_scores_split8', x, clf.coef_.T),
             ('LedoitWolf_residual_crossproduct_B_split8', residual.T, residual),
             ('LedoitWolf_squared_crossproduct_B_split8', (residual ** 2).T, residual ** 2),
             ('Ridge_prediction_last_fullA_sulfur_sum_split8', xv, reg.coef_[:, None])]
    for operation, left, right in cases:
        with warnings.catch_warnings(record=True) as events:
            warnings.simplefilter('always')
            native = left @ right
        stable = np.einsum('ij,jk->ik', left, right, optimize=False)
        blas = dgemm(alpha=1., a=np.asfortranarray(left), b=np.asfortranarray(right))
        finite = bool(np.isfinite(left).all() and np.isfinite(right).all() and np.isfinite(native).all()
                      and np.isfinite(stable).all() and np.isfinite(blas).all())
        passed = finite and np.allclose(native, stable, rtol=1e-9, atol=1e-11) and np.allclose(blas, stable, rtol=1e-9, atol=1e-11)
        checks.append(bool(passed))
        products.append(dict(operation=operation, left_shape=list(left.shape), right_shape=list(right.shape),
            max_abs_left=float(np.abs(left).max()), max_abs_right=float(np.abs(right).max()),
            conservative_product_magnitude_bound=float(left.shape[1] * np.abs(left).max() * np.abs(right).max()),
            all_inputs_outputs_finite=finite, passed=bool(passed),
            numpy_vs_einsum_max_abs_error=float(np.max(np.abs(native - stable))),
            dgemm_vs_einsum_max_abs_error=float(np.max(np.abs(blas - stable))),
            warning_events=[dict(category=w.category.__name__, message=str(w.message), filename=w.filename, line=w.lineno) for w in events]))
    save_table(out, 'matmul_trigger_operations.csv', pd.DataFrame([{k: v for k, v in p.items() if k != 'warning_events'} for p in products]))
    (out / 'matmul_trigger_operations.json').write_text(json.dumps(products, ensure_ascii=False, indent=2))
    np.savez_compressed(out / 'matmul_operands.npz', **{str(i) + suffix: value for i, (_, left, right) in enumerate(cases) for suffix, value in [('_left', left), ('_right', right)]})
    result = dict(all_passed=bool(all(checks)), n_comparisons=len(checks), n_Ridge_fits=ridge_n,
        covariance_vs_explicit_max_abs_error=max_cov, cholesky_vs_explicit_max_abs_error=max_chol,
        logistic_score_vs_explicit_max_abs_error=max_score, probability_vs_explicit_max_abs_error=max_probability,
        ridge_coefficient_vs_dual_max_abs_error=max_ridge_coef, ridge_prediction_vs_dual_max_abs_error=max_ridge_prediction,
        numpy_vs_einsum_product_max_abs_error=max(p['numpy_vs_einsum_max_abs_error'] for p in products),
        dgemm_vs_einsum_product_max_abs_error=max(p['dgemm_vs_einsum_max_abs_error'] for p in products),
        triggering_product_warning_count=sum(len(p['warning_events']) for p in products),
        tolerance='rtol1e-9/atol1e-11 on numerical arrays, no threshold relaxation',
        scope='A/B covariance, B recognizer B/C/retained G samples, every A-inner/full alpha10 Ridge plus retained representative warned matmul operands with NumPy/einsum/dgemm. Warnings remain recorded. Not an independent author audit.')
    (out / 'numerical_crosschecks.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    save_table(out, 'covariance_crosschecks.csv', pd.DataFrame(role_rows))
    assert result['all_passed'], result
    return result


def run_diagnostics(root, out):
    cand = pd.read_csv(out / 'migration_candidates.csv.gz')
    selected = pd.read_csv(out / 'migration_selected.csv')
    budget = pd.read_csv(out / 'migration_budget_sensitivity.csv')
    summary = pd.read_csv(out / 'summary_metrics.csv')
    agg = pd.read_csv(out / 'aggregate_diagnostics.csv.gz')
    sensory = pd.read_csv(out / 'sensory_transfer_diagnostics.csv')
    defects = pd.read_csv(out / 'migration_defects.csv.gz')
    with np.load(out / 'migration_profiles.npz') as archive:
        profiles = {key: archive[key] for key in archive.files}  # Cache once; no repeated whole-array decompression.
    features = list(profiles['columns'])
    meta = pd.read_csv(out / 'defect_units_thresholds.csv').set_index('field')
    # All three points use IDENTICAL C-source rows, B models, and per-split units.
    point_frames = []
    for point, frame in [('source', cand[cand.candidate_index == 0]),
                         ('legacy_alpha1_rho1', cand[np.isclose(cand.alpha, 1.) & np.isclose(cand.rho, 1.)]),
                         ('new_fixed_budget', cand[cand.selected])]:
        piece = frame.copy()
        piece['point'] = point
        point_frames.append(piece)
    points = pd.concat(point_frames, ignore_index=True)
    bysplit = []
    for (split, point), frame in points.groupby(['split', 'point']):
        bysplit.append(dict(split=int(split), point=point, n_sources=len(frame),
            B_target_recognition=float((frame.B_prediction == 'Tripel').mean()),
            B_target_probability=frame.B_target_probability.mean(), B_target_distance=frame.B_target_distance.mean(),
            A_target_distance=frame.dT.mean(), dChange=frame.dChange.mean(), dID=frame.dID.mean(),
            n_fallback=int(frame.fallback.sum()), n_unknown_sources=int((frame.unknown_defect_n > 0).sum()),
            label='independent_B_C_source' if split >= 0 else 'all250_fit_descriptive_NOT_independent'))
    bysplit = pd.DataFrame(bysplit)
    save_table(out, 'migration_point_comparison_by_split.csv', bysplit)
    point_summary = []
    keys = ['B_target_recognition', 'B_target_probability', 'B_target_distance', 'A_target_distance', 'dChange', 'dID']
    for point in ['source', 'legacy_alpha1_rho1', 'new_fixed_budget']:
        raw = points[(points.split >= 0) & (points.point == point)]
        split_rows = bysplit[(bysplit.split >= 0) & (bysplit.point == point)]
        pooled = dict(point=point, weighting='pooled33_C_source_occurrences', n_sources=len(raw), n_splits=9,
            B_target_recognition=float((raw.B_prediction == 'Tripel').mean()),
            B_target_probability=raw.B_target_probability.mean(), B_target_distance=raw.B_target_distance.mean(),
            A_target_distance=raw.dT.mean(), dChange=raw.dChange.mean(), dID=raw.dID.mean())
        point_summary.append(pooled)
        equal = dict(point=point, weighting='equal9_split_mean', n_sources=33, n_splits=9)
        for key in keys:
            equal[key] = float(split_rows[key].mean())
            equal[key + '_SD_over_shared_beer_splits'] = float(split_rows[key].std(ddof=1))
        point_summary.append(equal)
        full = bysplit[(bysplit.split == -1) & (bysplit.point == point)].iloc[0]
        point_summary.append(dict(point=point, weighting='all250_fit_descriptive', n_sources=11, n_splits=0,
                                  **{key: full[key] for key in keys}))
    point_summary = pd.DataFrame(point_summary)
    save_table(out, 'migration_point_comparison_summary.csv', point_summary)
    # Eligibility reasons are separate from chemical feasibility and unknown certificates.
    decisions = cand[['candidate_id', 'split', 'source_beer', 'candidate_index', 'feasible',
                      'fully_observed_certificate', 'finite_native', 'pareto', 'selected', 'fallback']].copy()
    reasons, eligible = [], []
    for _, row in cand.iterrows():
        group = cand[(cand.split == row.split) & (cand.source_beer == row.source_beer)]
        base = float(group[group.candidate_index == 0].dT.iloc[0])
        why = []
        if not row.feasible: why.append('chemical_or_finite_infeasibility')
        if not row.finite_native: why.append('native_NA_original_fallback_exception' if row.candidate_index == 0 else 'nonfinite')
        if row.dChange > .5: why.append('dChange_budget_exceeded')
        if row.dID > .5: why.append('dID_budget_exceeded')
        if not row.dT < base - 1e-12: why.append('no_strict_target_improvement')
        good = not why
        if good and not row.selected: why.append('eligible_but_higher_lexicographic_objective')
        reasons.append(';'.join(why)); eligible.append(good)
    decisions['eligible_for_default_positive_transfer'] = eligible
    decisions['representative_exclusion_reason'] = reasons
    # Count violations in unprojected proposals without inventing unknown source values.
    proposal_bad = []
    for i, row in cand.iterrows():
        dr = defects[defects.candidate_id == row.candidate_id].set_index('feature')
        count = 0
        for f in meta.index:
            native = profiles['unprojected'][i, features.index(f)]
            concentration = 10. ** native if meta.loc[f, 'stored_scale'] == 'log10' else native
            if bool(dr.loc[f, 'source_observed']) and concentration > dr.loc[f, 'source'] + 1e-9:
                count += 1
        proposal_bad.append(count)
    decisions['unprojected_observed_increase_n'] = proposal_bad
    save_table(out, 'migration_candidate_decisions.csv.gz', decisions)
    budget_summary = budget.groupby(['split', 'budget']).agg(
        n_sources=('source_beer', 'size'), n_fallback=('fallback', 'sum'), dT=('dT', 'mean'),
        dChange=('dChange', 'mean'), dID=('dID', 'mean')).reset_index()
    save_table(out, 'migration_budget_by_split.csv', budget_summary)
    # Mean/median original-unit threshold records are never combined into a mixed-unit burden.
    selected_ids = set(cand[cand.selected].candidate_id)
    sd = defects[defects.candidate_id.isin(selected_ids)]
    threshold_rows = []
    for split_group, frame in [('C33_occurrences', sd[sd.split >= 0]), ('full11_descriptive', sd[sd.split == -1])]:
        for f, group in frame.groupby('feature'):
            for convention in ['mean', 'median']:
                threshold = group['threshold_' + convention].iloc[0]
                valid = group.source_observed & group['threshold_' + convention].notna()
                known = group[valid]
                threshold_rows.append(dict(scope=split_group, feature=f, unit=group.unit.iloc[0], convention=convention,
                    threshold=threshold, n_source_observed=int(group.source_observed.sum()), n_unknown_source=int((~group.source_observed).sum()),
                    n_pairs_with_known_threshold=int(valid.sum()),
                    source_above_threshold=int((known.source > threshold).sum()) if valid.any() else np.nan,
                    output_above_threshold=int((known.output > threshold).sum()) if valid.any() else np.nan,
                    mean_source_excess=known['source_excess_' + convention].mean() if valid.any() else np.nan,
                    mean_output_excess=known['output_excess_' + convention].mean() if valid.any() else np.nan,
                    observed_nonincrease_n=int((group.loc[group.source_observed, 'output'] <= group.loc[group.source_observed, 'source'] + 1e-9).sum())))
    save_table(out, 'migration_threshold_summary.csv', pd.DataFrame(threshold_rows))
    aggregate_summary = agg.groupby(['role', 'config', 'feature'], dropna=False).agg(
        n_blocks=('n_observed', 'size'), mean_abs_standardized_residual=('mean_abs_standardized_residual', 'mean'),
        outside_A90_fraction=('outside_A_inner90_fraction', 'mean')).reset_index()
    save_table(out, 'aggregate_summary.csv', aggregate_summary)
    sensory_summary = sensory.groupby('target', sort=False).agg(
        n_sources=('source_beer', 'size'), mean_delta=('delta', 'mean'), min_delta=('delta', 'min'),
        max_delta=('delta', 'max'), proxy_nonincrease_n=('proxy_nonincrease', 'sum')).reset_index()
    save_table(out, 'sensory_transfer_summary.csv', sensory_summary)
    picks = ['X4vg', 'diacetyl', 'dms', 'stale_hops', 't2n']
    fig, ax = plt.subplots(figsize=(7, 3.6))
    p = sensory_summary.set_index('target').loc[picks]
    ax.bar(picks, p.mean_delta, color='#397b9c')
    ax.scatter(np.arange(len(picks)), p.max_delta, marker='x', color='#b9533d', label='Maximum individual proxy increase')
    ax.axhline(0, color='black', lw=.8)
    ax.set(ylabel='Q1 processed-response prediction delta', title='Diagnostic proxy only; chemical nonincrease is NOT sensory safety')
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    for ext in ['png', 'pdf', 'svg']:
        fig.savefig(out / ('sensory_proxy_conflicts.' + ext), dpi=180, bbox_inches='tight')
    plt.close(fig)
    reasons = {
        'main': 'Keep as prespecified comparison/migration anchor, not an ED winner; matched ED worse than real A baseline and underdispersed.',
        'no_mean_shrink': 'Recognition improves but matched ED deteriorates; do not substitute recognizability for distribution fidelity.',
        'strong_shrink': 'Suppresses style signal; worse matched ED. Retained negative control.',
        'diagonal': 'Similar matched ED but worse correlation preservation; no unconditional shared-covariance superiority.',
        'low_temperature': 'Severe diversity collapse; retain as negative temperature sensitivity.',
        'full_temperature': 'Improved diversity but not matched ED; no holdout-driven promotion.',
        'style_bootstrap': '100% exact-copy positive control, original NAs retained; cannot count resampled rows as new evidence.',
        'shared_residual_bootstrap': 'Higher diversity but weaker recognition and measurable near-copy frequency; preserve tradeoff.',
        'factor_gaussian_rank8': 'Slightly lower matched ED than main, still worse than real baseline, and correlation loss; no claimed improvement.',
        'gaussian_copula': 'Better correlation error but lower diversity and worse matched ED; bounded empirical marginals do not establish composition.'}
    method_decisions = summary.copy()
    method_decisions['decision'] = ['fixed_anchor' if c == 'main' else 'retained_comparator_not_promoted' for c in method_decisions.config]
    method_decisions['reason'] = method_decisions.config.map(reasons)
    save_table(out, 'method_decisions.csv', method_decisions)
    solver_events = cand[~cand.solver_success].copy()
    save_table(out, 'solver_nonconvergence.csv', solver_events)
    solver_receipt = dict(n_nonconverged=len(solver_events), n_selected_nonconverged=int(solver_events.selected.sum()),
        n_pareto_nonconverged=int(solver_events.pareto.sum()),
        max_projected_gradient_inf=float(solver_events.solver_projected_gradient_inf.max()) if len(solver_events) else 0.,
        max_upper_violation=float(solver_events.solver_upper_violation_max.max()) if len(solver_events) else 0.,
        all_selected_converged=bool(cand.loc[cand.selected, 'solver_success'].all()),
        global_optimum_claim=False, action='Retain feasible iterates and their Pareto flags as algorithm outputs, not proven optima; no scientific rule changed.')
    (out / 'solver_receipt.json').write_text(json.dumps(solver_receipt, ensure_ascii=False, indent=2))
    numerical = numerical_crosscheck(root, out)
    # Existing scientific measurements are unchanged; this section only rearranges them.
    lines = ['## 补充复核与同口径对照', '',
        '**主要负结果：十个生成配置的三目标匹配ED均不及同样本数A实谱基线。**rank8只比main略低，仍非成功的分布改进；不据此更换预定main。',
        '样本匹配后结论弱于“40生成谱对少量A实谱”的非等样本比较；匹配ED含对角项且每类n很小，统计量仍有有限样本偏差。bootstrap有放回会产生重复，ED高于无放回A基线并不矛盾。',
        '采用/不提升为主方案的逐配置理由见[方法决策表](<method_decisions.csv>)；全部配置与负结果不删除。', '',
        '### source / 原v1约束端点 / 新代表：相同C源上的比较', '',
        '原v1端点即当前网格alpha=1,rho=1（main同一A拟合及投影），不是直接拼接旧报告数字。以下每行使用相同33次C源出现、同一B识别器；pooled33按源出现加权，equal9按split等权，不能混比。33次为11款原啤酒各三次，不是33个独立外部样本。', '',
        '|权重|方案|Tripel识别率|Tripel概率|B目标距离↓|A目标距离↓|', '|---|---|---:|---:|---:|---:|']
    for _, row in point_summary[point_summary.weighting != 'all250_fit_descriptive'].iterrows():
        lines.append('|%s|%s|%.6f|%.6f|%.6f|%.6f|' %
            (row.weighting, row.point, row.B_target_recognition, row.B_target_probability, row.B_target_distance, row.A_target_distance))
    lines.extend(['', '完整逐split值及SD见[九split对照](<migration_point_comparison_by_split.csv>)和[两种权重汇总](<migration_point_comparison_summary.csv>)。',
        '新代表更接近模型目标均值，却不保证比原端点更容易被独立B判为Tripel；它优化的是预定A目标与预算，不是B分类成功率。',
        '固定.5预算当前没有选择原谱回退，不等于无法失败；所有44组原NA回退候选及.25/.5/1预算结果均保留，回退分支经过逐值含NA复核。', '',
        '### 聚合经验一致性与感官代理负结果', '',
        '|聚合项|真实C带外率(9轮均值)|main生成带外率(9轮×22风格宏均值)|', '|---|---:|---:|'])
    for f in AGG:
        cr = aggregate_summary[(aggregate_summary.role == 'C') & (aggregate_summary.feature == f)].outside_A90_fraction.iloc[0]
        gr = aggregate_summary[(aggregate_summary.role == 'G') & (aggregate_summary.config == 'main') & (aggregate_summary.feature == f)].outside_A90_fraction.iloc[0]
        lines.append('|%s|%.4f|%.4f|' % (f, cr, gr))
    lines.extend(['', '这些只是原存储数值的可预测性；生成落入经验带也不能把五个公式unknown变成通过。', '',
        '|感官代理|平均变化|最大个体变化|不增源数/11|', '|---|---:|---:|---:|'])
    for f in picks:
        r = sensory_summary.set_index('target').loc[f]
        lines.append('|%s|%+.6f|%+.6f|%d|' % (f, r.mean_delta, r.max_delta, r.proxy_nonincrease_n))
    full = selected[selected.split == -1]
    lines.extend(['', '全量代表rho=0的源%d/11、rho=.5的源%d/11；固定目标优先会牺牲部分源类残差，不可宣称全部保留个性。' %
        (int((full.rho == 0).sum()), int((full.rho == .5).sum())),
        '[感官逐源变化](<sensory_transfer_diagnostics.csv>)保留所有550项，且没有反馈筛选；[代理冲突图](<sensory_proxy_conflicts.png>)不是真实品评。',
        'mean/median逐原单位阈值汇总见[阈值表](<migration_threshold_summary.csv>)；未加总ug/L与mg/L超阈负担。[候选排除理由](<migration_candidate_decisions.csv.gz>)分开化学可行、预算不符、无严格改进和代理/物理未知。', '',
        '### 数值警告不隐藏', '',
        '运行环境会发出matmul除零/溢出/invalid告警，原始计数与位置保留于[warnings](<warnings.json>)，不是把警告静默当作成功。',
        '以不调用BLAS的einsum重新构造A/B收缩协方差、Cholesky重构、B/C及留存G的Logistic分数/概率，并以独立dual线性方程解核对全部180个A-inner/full Ridge。%d个数组数值比较按rtol1e-9/atol1e-11通过。' % numerical['n_comparisons'],
        '最大绝对差：协方差%.3g、Logistic分数%.3g、Ridge预测%.3g。详见[数值交叉核查](<numerical_crosschecks.json>)。这是对已计算数组的核验，不是外部验证，也不声称已经识别/消除底层告警根因。' %
        (numerical['covariance_vs_explicit_max_abs_error'], numerical['logistic_score_vs_explicit_max_abs_error'], numerical['ridge_prediction_vs_dual_max_abs_error']), ''])
    lines.extend(['NumPy matmul、独立scipy BLAS dgemm及einsum对照的最大绝对差分别为%.3g / %.3g；全部输入与结果有限。触发操作、形状、幅度界、警告位置和可复核操作数见[触发操作](<matmul_trigger_operations.json>)及[操作数](<matmul_operands.npz>)。' %
        (numerical['numpy_vs_einsum_product_max_abs_error'], numerical['dgemm_vs_einsum_product_max_abs_error']),
        '三次非收敛（若数值相同重跑）以实际[solver收据](<solver_receipt.json>)为准：共%d项、被选代表%d项；最大投影梯度残差%.3g、上界违反%.3g。非收敛可行迭代点原样保留，不声称全局QP最优，repair后结果同样没有该最优性证明。' %
        (solver_receipt['n_nonconverged'], solver_receipt['n_selected_nonconverged'], solver_receipt['max_projected_gradient_inf'], solver_receipt['max_upper_violation']), ''])
    report_path = out / 'report.md'
    report = report_path.read_text(encoding='utf-8').split('\n## 补充复核与同口径对照\n')[0]
    report_path.write_text(report.rstrip() + '\n\n' + '\n'.join(lines), encoding='utf-8')
    result = dict(numerical_checks=numerical, source_sha256=sha(__file__),
                  scope='Existing fixed Q3 results reordered; no new candidate or selection tuning')
    (out / 'diagnostic_manifest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result
