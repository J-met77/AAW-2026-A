#!/usr/bin/env python3
"""Frozen-protocol Q2 retraining; raw observations only, internal exploration.

Ranking is on within-style rank residuals. Replacement groups instead describe
absolute *pre-style* rank correlations. Outer predictions use numeric processed
responses, never test-target ranks. No historical scientific results are read.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import linalg, stats
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from threadpoolctl import threadpool_limits

from retrain_common import (load_dataset, load_protocol, build_outer_roles,
                            save_json, save_csv, sha256, check_output_dir)

METHODS = ('correlation', 'ridge', 'consensus')
MODELS = ('StyleMean', 'SelectedTop3', 'Top3GroupUnion', 'Full217', 'Full217MinusGroups')
FLOOR = 1e-12


def dot(a, b):
    """Use scipy BLAS rather than NumPy/Accelerate matrix multiplication."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.shape[1] == 0:
        return np.zeros((a.shape[0], b.shape[1]))
    result = linalg.blas.dgemm(alpha=1., a=a, b=b)
    if not np.isfinite(result).all():
        raise ValueError('Nonfinite BLAS result')
    return result


def _finite(a, name):
    a = np.asarray(a, dtype=float)
    if not np.isfinite(a).all():
        raise ValueError('%s must be finite' % name)
    return a


def median_fill(a):
    """Fit each median locally. All-missing columns get fixed zero, never dropped.

    The zero fallback is outcome-independent and matters only when a bootstrap
    draw has no observed values for a retained molecule. Infinities are invalid.
    """
    a = np.asarray(a, dtype=float)
    if a.ndim != 2 or np.isinf(a).any():
        raise ValueError('Expected a 2D finite-or-NaN numeric matrix')
    med = np.array([np.median(col[~np.isnan(col)]) if np.any(~np.isnan(col)) else 0.
                    for col in a.T])
    return np.where(np.isnan(a), med, a), med


def rankz(a):
    filled, _ = median_fill(a)
    ranked = stats.rankdata(filled, axis=0, method='average')
    ranked -= ranked.mean(axis=0)
    sd = np.sqrt(np.mean(ranked * ranked, axis=0))
    return ranked / np.where(sd > FLOOR, sd, 1.)


def residualize(a, styles):
    result = a.copy()
    for style in np.unique(styles):
        ix = np.flatnonzero(styles == style)
        result[ix] -= result[ix].mean(axis=0)
    return result


def ordinal_desc(scores):
    """Ordinal, not average, score ranks; original molecule order breaks ties."""
    order = np.argsort(-scores, axis=0, kind='stable')
    return np.argsort(order, axis=0, kind='stable') + 1


def fit_ranking(x, y, styles, alpha=25.):
    x, y, styles = np.asarray(x, float), _finite(y, 'responses'), np.asarray(styles, str)
    if x.shape[0] != len(y) or len(styles) != len(y) or len(y) == 0 or x.shape[1] < 1:
        raise ValueError('Empty or mismatched ranking data')
    xz, yz = rankz(x), rankz(y)
    xr, yr = residualize(xz, styles), residualize(yz, styles)
    cross = dot(xr.T, yr)
    nx, ny = np.sqrt(np.sum(xr * xr, axis=0)), np.sqrt(np.sum(yr * yr, axis=0))
    denominator = nx[:, None] * ny[None, :]
    adjusted = np.divide(cross, denominator, out=np.zeros_like(cross), where=denominator > FLOOR)
    adjusted = np.clip(adjusted, -1., 1.)
    gram = dot(xr.T, xr) + alpha * np.eye(x.shape[1])
    beta = linalg.cho_solve(linalg.cho_factor(gram, lower=True), cross)
    corr_rank, ridge_rank = ordinal_desc(np.abs(adjusted)), ordinal_desc(np.abs(beta))
    meanrank = (corr_rank + ridge_rank) / 2.
    scores = {'correlation': np.abs(adjusted), 'ridge': np.abs(beta), 'consensus': -meanrank}
    ranks = {name: ordinal_desc(score) for name, score in scores.items()}
    tops = {name: np.argsort(-score, axis=0, kind='stable')[:min(3, len(x.T))]
            for name, score in scores.items()}
    corr = np.clip(dot(xz.T, xz) / len(x), -1., 1.)
    np.fill_diagonal(corr, 1.)
    return {'adjusted': adjusted, 'beta': beta, 'correlation': corr,
            'meanrank': meanrank, 'ranks': ranks, 'tops': tops,
            'zero_residual_x': nx <= FLOOR, 'zero_residual_y': ny <= FLOOR}


def complete_groups(correlation, threshold=.7):
    """Complete link on 1-|pre-style rank correlation|; IDs follow feature order."""
    correlation = _finite(correlation, 'group correlation')
    if len(correlation) == 1:
        return np.array([0]), [np.array([0])]
    distance = np.clip(1. - np.abs(correlation), 0., 1.)
    distance = (distance + distance.T) / 2.
    np.fill_diagonal(distance, 0.)
    tree = linkage(squareform(distance, checks=True), method='complete')
    raw = fcluster(tree, t=1. - threshold, criterion='distance')
    groups = [np.flatnonzero(raw == k) for k in np.unique(raw)]
    groups.sort(key=lambda indices: int(indices[0]))
    labels = np.zeros(len(correlation), dtype=int)
    for group_id, indices in enumerate(groups):
        labels[indices] = group_id
        if len(indices) > 1 and np.min(np.abs(correlation[np.ix_(indices, indices)])) < threshold - 1e-10:
            raise AssertionError('Invalid complete-link group')
    return labels, groups


def joint_style_permutation(y, styles, rng):
    styles = np.asarray(styles, str)
    indices = np.arange(len(styles))
    for style in np.unique(styles):
        rows = np.flatnonzero(styles == style)
        indices[rows] = rng.permutation(rows)
    return np.asarray(y)[indices].copy(), indices


def permutation_pvalues(observed_absolute, null_absolute):
    observed_absolute = _finite(observed_absolute, 'observed statistic')
    null_absolute = _finite(null_absolute, 'null statistic')
    counts = np.sum(null_absolute >= observed_absolute[None, :, :], axis=0)
    return (1. + counts) / (1. + len(null_absolute)), counts


def bh_adjust(p):
    p = _finite(p, 'p values')
    if np.any((p < 0) | (p > 1)):
        raise ValueError('Invalid p values')
    flat = p.ravel()
    order = np.argsort(flat, kind='stable')
    q = flat[order] * len(flat) / np.arange(1, len(flat) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    result = np.empty_like(flat)
    result[order] = np.minimum(q, 1.)
    return result.reshape(p.shape)


class NumericStyleRidge:
    """Training-only numeric impute/scale/style centers with numeric Y Ridge.

    Rank transforms are intentionally absent here. The global fallback applies
    to both X and Y for an unseen test style. alpha is never tuned.
    """
    def __init__(self, alpha=25.):
        self.alpha = float(alpha)

    def fit(self, x, y, styles):
        x, self.median_ = median_fill(x)
        y = _finite(y, 'numeric responses')
        if y.ndim == 1:
            y = y[:, None]
        styles = np.asarray(styles, str)
        self.mean_ = x.mean(axis=0)
        sd = np.sqrt(np.mean((x - self.mean_) ** 2, axis=0))
        self.scale_ = np.where(sd > FLOOR, sd, 1.)
        xz = (x - self.mean_) / self.scale_
        self.global_x_, self.global_y_ = xz.mean(axis=0), y.mean(axis=0)
        self.style_x_, self.style_y_ = {}, {}
        xr, yr = xz.copy(), y.copy()
        for style in np.unique(styles):
            indices = np.flatnonzero(styles == style)
            self.style_x_[style] = xz[indices].mean(axis=0)
            self.style_y_[style] = y[indices].mean(axis=0)
            xr[indices] -= self.style_x_[style]
            yr[indices] -= self.style_y_[style]
        if x.shape[1]:
            gram = dot(xr.T, xr) + self.alpha * np.eye(x.shape[1])
            self.beta_ = linalg.cho_solve(linalg.cho_factor(gram, lower=True), dot(xr.T, yr))
        else:
            self.beta_ = np.empty((0, y.shape[1]))
        return self

    def transform(self, x, styles):
        x = np.asarray(x, dtype=float)
        if np.isinf(x).any():
            raise ValueError('Infinite test predictor')
        z = (np.where(np.isnan(x), self.median_, x) - self.mean_) / self.scale_
        for i, style in enumerate(np.asarray(styles, str)):
            z[i] -= self.style_x_.get(style, self.global_x_)
        return z

    def predict(self, x, styles):
        styles = np.asarray(styles, str)
        base = np.array([self.style_y_.get(style, self.global_y_) for style in styles])
        return base + dot(self.transform(x, styles), self.beta_)


def fit_outer_fold(x, y, styles, role, alpha=25., threshold=.7):
    """No held-out X or Y is accessed until predictions/error normalization."""
    train, test = np.asarray(role['train'], int), np.asarray(role['test'], int)
    xt, yt, st = x[train], y[train], styles[train]
    fit = fit_ranking(xt, yt, st, alpha)
    labels, groups = complete_groups(fit['correlation'], threshold)
    tops = fit['tops']['consensus']
    predictions, subsets = {}, {}
    for name in ('StyleMean', 'Full217'):
        features = np.arange(x.shape[1]) if name == 'Full217' else np.array([], dtype=int)
        model = NumericStyleRidge(alpha).fit(xt[:, features], yt, st)
        predictions[name] = model.predict(x[test][:, features], styles[test])
    for name in ('SelectedTop3', 'Top3GroupUnion', 'Full217MinusGroups'):
        predictions[name] = np.empty((len(test), y.shape[1]))
        subsets[name] = []
    for target in range(y.shape[1]):
        selected = tops[:, target]
        union = np.flatnonzero(np.isin(labels, labels[selected]))
        choices = {'SelectedTop3': selected, 'Top3GroupUnion': union,
                   'Full217MinusGroups': np.setdiff1d(np.arange(x.shape[1]), union)}
        for name, features in choices.items():
            model = NumericStyleRidge(alpha).fit(xt[:, features], yt[:, target], st)
            predictions[name][:, target] = model.predict(x[test][:, features], styles[test])[:, 0]
            subsets[name].append(features)
    sd = np.sqrt(np.mean((yt - yt.mean(axis=0)) ** 2, axis=0))
    return {'fold': int(role['fold']), 'tops': tops, 'labels': labels,
            'groups': groups, 'ranking': fit, 'subsets': subsets,
            'predictions': predictions, 'train_sd': np.maximum(sd, FLOOR)}


def _selection_rows(fit, names, targets, source, replicate, scheme='not_applicable'):
    rows = []
    for method in METHODS:
        for target, target_name in enumerate(targets):
            for rank, feature in enumerate(fit['tops'][method][:, target], 1):
                rows.append({'source': source, 'scheme': scheme, 'replicate': int(replicate),
                             'method': method, 'target': target_name, 'rank': rank,
                             'feature': names[feature], 'feature_index': int(feature),
                             'adjusted_rank_correlation': float(fit['adjusted'][feature, target]),
                             'rank_ridge_coefficient': float(fit['beta'][feature, target]),
                             'mean_ordinal_rank': float(fit['meanrank'][feature, target])})
    return rows


def _group_rows(labels, groups, names, source, fold=0):
    return [{'source': source, 'fold': int(fold), 'group': 'G%03d' % (int(labels[i]) + 1),
             'group_size': len(groups[int(labels[i])]), 'feature': name, 'feature_index': i}
            for i, name in enumerate(names)]


def _run(data, protocol, output_dir):
    # Check the user-supplied path before common's resolve(), which would hide
    # an output-directory symlink (including one pointing at an empty folder).
    requested = Path(output_dir)
    if requested.is_symlink():
        raise ValueError('Q2 output directory must not be a symlink')
    out = check_output_dir(requested)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        # This also rejects a pre-existing symlink anywhere inside the output,
        # so no artifact writer can follow one into another directory/file.
        raise FileExistsError('Q2 output must be a new or empty directory: %s' % out)
    out.mkdir(parents=True, exist_ok=True)
    save_json(out / 'protocol_used.json', protocol)
    cfg = protocol['q2']
    alpha, threshold = float(cfg['ridge_alpha']), float(cfg['complete_link_threshold'])
    names, targets = list(data['molecules']), list(data['targets'])
    if names != [feature for feature in data['features'] if feature in set(names)]:
        raise ValueError('Molecule order must preserve original feature order')
    x = data['x'].loc[:, names].to_numpy(dtype=float)
    y, styles, beer = _finite(data['y'], 'responses'), np.asarray(data['styles'], str), np.asarray(data['beer'])
    if y.shape != (len(x), len(targets)) or len(styles) != len(x):
        raise ValueError('Data shapes do not match names')
    p, t = x.shape[1], y.shape[1]
    observed = fit_ranking(x, y, styles, alpha)
    labels, groups = complete_groups(observed['correlation'], threshold)
    save_csv(out / 'full_groups.csv', _group_rows(labels, groups, names, 'all_sample_descriptive'))
    save_csv(out / 'full_selections.csv', _selection_rows(observed, names, targets, 'all_sample', 0))

    bootstrap_rows, draw_rows, bootstrap_group_rows, bootstrap_counts = [], [], [], {}
    rng = np.random.default_rng(int(cfg['bootstrap']['seed']))
    for scheme in ('style_stratified', 'ordinary_pairs'):
        b_count = int(cfg['bootstrap'][scheme])
        if b_count < 1:
            raise ValueError('At least one bootstrap required per scheme')
        counts = {method: np.zeros((p, t), dtype=int) for method in METHODS}
        for replicate in range(b_count):
            if scheme == 'style_stratified':
                indices = np.concatenate([rng.choice(ix, len(ix), replace=True)
                                          for ix in (np.flatnonzero(styles == s) for s in np.unique(styles))])
            else:
                indices = rng.choice(len(x), len(x), replace=True)
            fitted = fit_ranking(x[indices], y[indices], styles[indices], alpha)
            # Replacement sets are rebuilt on this resample, not copied from
            # full-data groups. Their local IDs must not be compared directly.
            resample_labels, resample_groups = complete_groups(fitted['correlation'], threshold)
            local_groups = _group_rows(resample_labels, resample_groups, names, 'bootstrap')
            bootstrap_group_rows.extend(dict(row, scheme=scheme, replicate=replicate + 1)
                                        for row in local_groups)
            bootstrap_rows.extend(_selection_rows(fitted, names, targets, 'bootstrap', replicate + 1, scheme))
            for method in METHODS:
                for target in range(t):
                    counts[method][fitted['tops'][method][:, target], target] += 1
            draw_rows.extend({'scheme': scheme, 'replicate': replicate + 1, 'draw_position': j,
                              'source_row': int(i), 'beer': int(beer[i])} for j, i in enumerate(indices))
        bootstrap_counts[scheme] = counts
    save_csv(out / 'bootstrap_selections.csv.gz', bootstrap_rows)
    save_csv(out / 'bootstrap_draws.csv.gz', draw_rows)
    save_csv(out / 'bootstrap_groups.csv.gz', bootstrap_group_rows)

    b_null = int(cfg['null']['permutations'])
    if b_null < 1:
        raise ValueError('At least one null permutation required')
    rng = np.random.default_rng(int(cfg['null']['seed']))
    null_stats = np.empty((b_null, p, t))
    null_permutations = np.empty((b_null, len(x)), dtype=int)
    null_counts = {method: np.zeros((p, t), dtype=int) for method in METHODS}
    group_counts = {method: np.zeros((len(groups), t), dtype=int) for method in METHODS}
    null_rows = []
    for replicate in range(b_null):
        permuted, indices = joint_style_permutation(y, styles, rng)
        fitted = fit_ranking(x, permuted, styles, alpha)
        null_stats[replicate] = np.abs(fitted['adjusted'])
        null_permutations[replicate] = indices
        null_rows.extend(_selection_rows(fitted, names, targets, 'within_style_joint_y_null', replicate + 1))
        for method in METHODS:
            for target in range(t):
                selected = fitted['tops'][method][:, target]
                null_counts[method][selected, target] += 1
                group_counts[method][np.unique(labels[selected]), target] += 1
    pvalues, exceedances = permutation_pvalues(np.abs(observed['adjusted']), null_stats)
    qvalues = bh_adjust(pvalues)  # One family over every molecule-target pair.
    np.savez_compressed(out / 'null_statistics.npz', absolute_correlation=null_stats,
                        source_row_indices=null_permutations,
                        observed_absolute_correlation=np.abs(observed['adjusted']),
                        molecules=np.asarray(names), targets=np.asarray(targets))
    save_csv(out / 'null_selections.csv.gz', null_rows)
    group_null_rows = []
    for group_id, members in enumerate(groups):
        for target, target_name in enumerate(targets):
            row = {'group': 'G%03d' % (group_id + 1), 'group_size': len(members), 'target': target_name}
            for method in METHODS:
                row[method + '_null_anymember_count'] = int(group_counts[method][group_id, target])
                row[method + '_null_anymember_frequency'] = float(group_counts[method][group_id, target] / b_null)
            group_null_rows.append(row)
    save_csv(out / 'group_null_frequencies.csv', group_null_rows)

    fold_metrics, style_metrics, oof, selected_rows, fold_groups, roles_rows = [], [], [], [], [], []
    role_list = build_outer_roles(data, protocol)
    held_out = []
    for role in role_list:
        train, test = np.asarray(role['train'], int), np.asarray(role['test'], int)
        if np.intersect1d(train, test).size:
            raise ValueError('Outer train/test overlap')
        held_out.extend(test.tolist())
        result = fit_outer_fold(x, y, styles, role, alpha, threshold)
        fold = result['fold']
        for role_name in ('train', 'test', 'proper', 'cal'):
            for index in role.get(role_name, []):
                roles_rows.append({'fold': fold, 'role': role_name, 'source_row': int(index), 'beer': int(beer[index])})
        fold_groups.extend(_group_rows(result['labels'], result['groups'], names, 'outer_training', fold))
        for target, target_name in enumerate(targets):
            for rank, index in enumerate(result['tops'][:, target], 1):
                selected_rows.append({'fold': fold, 'target': target_name, 'rank': rank,
                                      'feature': names[index], 'feature_index': int(index),
                                      'group': 'G%03d' % (int(result['labels'][index]) + 1),
                                      'group_size': len(result['groups'][int(result['labels'][index])])})
        for model_name in MODELS:
            prediction = result['predictions'][model_name]
            errors = prediction - y[test]
            for target, target_name in enumerate(targets):
                sd = float(result['train_sd'][target])
                rmse = float(np.sqrt(np.mean(errors[:, target] ** 2)))
                fold_metrics.append({'fold': fold, 'model': model_name, 'target': target_name,
                                     'n_train': len(train), 'n_test': len(test), 'train_population_sd': sd,
                                     'rmse': rmse, 'mae': float(np.mean(np.abs(errors[:, target]))), 'nrmse': rmse / sd})
                for style in np.unique(styles[test]):
                    mask = styles[test] == style
                    rmse_s = float(np.sqrt(np.mean(errors[mask, target] ** 2)))
                    style_metrics.append({'fold': fold, 'model': model_name, 'target': target_name,
                                          'style': style, 'n_test': int(mask.sum()), 'rmse': rmse_s,
                                          'mae': float(np.mean(np.abs(errors[mask, target]))),
                                          'train_population_sd': sd, 'nrmse': rmse_s / sd})
                for local_index, index in enumerate(test):
                    oof.append({'fold': fold, 'source_row': int(index), 'beer': int(beer[index]),
                                'style': styles[index], 'target': target_name, 'model': model_name,
                                'observed_processed_y': float(y[index, target]),
                                'predicted_processed_y': float(prediction[local_index, target]),
                                'error': float(errors[local_index, target]), 'train_population_sd': sd})
    if sorted(held_out) != list(range(len(x))):
        raise ValueError('Outer test roles must cover every row exactly once')
    save_csv(out / 'outer_roles.csv', roles_rows)
    save_csv(out / 'outer_groups.csv', fold_groups)
    save_csv(out / 'outer_selected_top3.csv', selected_rows)
    save_csv(out / 'fold_target_errors.csv', fold_metrics)
    save_csv(out / 'fold_target_style_errors.csv.gz', style_metrics)
    save_csv(out / 'oof_predictions.csv.gz', oof)
    metrics = pd.DataFrame(fold_metrics)
    target_means = metrics.groupby(['target', 'model'], sort=False)['nrmse'].mean()
    target_comparisons = []
    for target_name in targets:
        base = float(target_means.loc[target_name, 'StyleMean'])
        selected = float(target_means.loc[target_name, 'SelectedTop3'])
        target_comparisons.append({'target': target_name, 'style_mean_outer_nrmse': base,
                                   'selected_top3_mean_outer_nrmse': selected,
                                   'selected_top3_better_than_style': bool(selected < base),
                                   **{name + '_mean_outer_nrmse': float(target_means.loc[target_name, name])
                                      for name in MODELS if name not in ('StyleMean', 'SelectedTop3')}})
    save_csv(out / 'target_outer_comparisons.csv', target_comparisons)
    comparison = {row['target']: row for row in target_comparisons}

    all_pairs, top_rows = [], []
    screen_cfg = cfg['priority_screen']
    for target, target_name in enumerate(targets):
        selected_set = set(observed['tops']['consensus'][:, target])
        for feature, feature_name in enumerate(names):
            main_frequency = bootstrap_counts['style_stratified']['consensus'][feature, target] / int(cfg['bootstrap']['style_stratified'])
            row = {'target': target_name, 'feature': feature_name, 'feature_index': feature,
                   'consensus_rank': int(observed['ranks']['consensus'][feature, target]),
                   'correlation_ordinal_rank': int(observed['ranks']['correlation'][feature, target]),
                   'ridge_ordinal_rank': int(observed['ranks']['ridge'][feature, target]),
                   'mean_ordinal_rank': float(observed['meanrank'][feature, target]),
                   'adjusted_rank_correlation': float(observed['adjusted'][feature, target]),
                   'rank_ridge_coefficient': float(observed['beta'][feature, target]),
                   'zero_residual_x': bool(observed['zero_residual_x'][feature]),
                   'zero_residual_y': bool(observed['zero_residual_y'][target]),
                   'group': 'G%03d' % (int(labels[feature]) + 1),
                   'group_size': len(groups[int(labels[feature])]),
                   'null_statistic_exceedance_count': int(exceedances[feature, target]),
                   'null_permutations': b_null, 'permutation_p': float(pvalues[feature, target]),
                   'bh_q': float(qvalues[feature, target]), 'is_selected_top3': feature in selected_set,
                   'priority_screen': bool(main_frequency >= screen_cfg['stratified_frequency_min']
                                          and qvalues[feature, target] <= screen_cfg['fdr_max']
                                          and comparison[target_name]['selected_top3_better_than_style']),
                   **{key: value for key, value in comparison[target_name].items() if key != 'target'}}
            for scheme in ('style_stratified', 'ordinary_pairs'):
                for method in METHODS:
                    count = int(bootstrap_counts[scheme][method][feature, target])
                    row[scheme + '_' + method + '_count'] = count
                    row[scheme + '_' + method + '_frequency'] = count / int(cfg['bootstrap'][scheme])
            for method in METHODS:
                row[method + '_null_top3_count'] = int(null_counts[method][feature, target])
                row[method + '_null_top3_frequency'] = float(null_counts[method][feature, target] / b_null)
            all_pairs.append(row)
        # Keep the original full-data Top3 order; do not reorder by screen/frequency/q.
        rows_by_feature = {row['feature_index']: row for row in all_pairs[-p:]}
        top_rows.extend(rows_by_feature[int(feature)].copy() for feature in observed['tops']['consensus'][:, target])
    save_csv(out / 'all_pairs.csv', all_pairs)
    save_csv(out / 'top3.csv', top_rows)
    style_sizes = {style: int(np.sum(styles == style)) for style in np.unique(styles)}
    style_rows = [{'style': style, 'sample_count': size, 'permutable_sample_count': size if size > 1 else 0,
                   'within_style_residual_degrees_of_freedom': size - 1, 'singleton_unpermuted': size == 1}
                  for style, size in style_sizes.items()]
    save_csv(out / 'style_effective_samples.csv', style_rows)
    summary = {'protocol_id': protocol.get('id', ''), 'input_hashes': data['input_hashes'],
               'scope': 'Internal exploratory within-style observational association; not causal or external validation.',
               'implementation_sha256': sha256(Path(__file__)),
               'protocol_snapshot_sha256': sha256(out / 'protocol_used.json'),
               'n': len(x), 'candidate_count': p, 'molecule_count': p, 'target_count': t, 'all_pair_count': p * t,
               'top3_count': len(top_rows), 'priority_screen_count': sum(row['priority_screen'] for row in top_rows),
               'ridge_alpha': alpha, 'complete_link_threshold': threshold, 'full_group_count': len(groups),
               'bootstrap': cfg['bootstrap'], 'stratified_bootstraps': int(cfg['bootstrap']['style_stratified']),
               'ordinary_bootstraps': int(cfg['bootstrap']['ordinary_pairs']), 'null_permutations': b_null,
               'minimum_attainable_permutation_p': 1. / (b_null + 1),
               'bh_family_size': p * t,
               'permutable_sample_count': sum(size for size in style_sizes.values() if size > 1),
               'within_style_residual_degrees_of_freedom': len(x) - len(style_sizes),
               'singleton_style_count': sum(size == 1 for size in style_sizes.values()),
               'mean_outer_nrmse': {model: float(metrics.loc[metrics.model == model, 'nrmse'].mean()) for model in MODELS},
               'boundaries': [
                   'Internal exploratory within-style observational association, not causality or external validation.',
                   'No alpha selection. All medians, scales, ranks, style centers and outer groups are training-only.',
                   'Groups use pre-style absolute rank correlation; ranking/test statistic use style-adjusted rank correlation.',
                   'All-missing resample columns use fixed-zero median fallback, remain in original feature order.',
                   'Null Top3 frequency is descriptive selection probability, not a p-value for bootstrap frequency.',
                   'Group size and null any-member frequency are separate; group hits do not establish mechanisms.',
                   'Joint Y rows permuted within styles; singleton styles unchanged. Observational exchangeability is not assured.',
                   'Finite permutation resolution limits discovery; BH uses every molecule-target pair, including negative/null results.',
                   'Numeric outer Ridge predicts processed continuous Y, adding training style Y means with global fallback.',
                   'Priority screen is exploratory only; all original-order Top3 and every pair are retained.']}
    save_json(out / 'summary.json', summary)
    _write_report(out, summary)
    return summary


def _write_report(out, summary):
    minimum_p = summary['minimum_attainable_permutation_p']
    family = summary['bh_family_size']
    resolution_rank = int(np.ceil(minimum_p * family / .05 - 1e-12))
    text = '''# Q2 internal exploratory retraining

## Scope and retained results

{scope}

- Observations: {n}; molecule pool: {candidate_count}; targets: {target_count}.
- Retained all {all_pair_count} molecule-target pairs in `all_pairs.csv`, all
  {top3_count} Top3 rows in their original consensus order in `top3.csv`, including
  negative and null results. Exploratory priority rows: {priority_screen_count}.
- Bootstrap refits: {stratified_bootstraps} style-stratified (primary) and
  {ordinary_bootstraps} ordinary-pairs (sensitivity). Each fit independently
  imputes medians, ranks/standardizes, residualizes styles and refits alpha-25
  rank Ridge. Full Top3 selection rows for all three methods, sampled row IDs,
  per-pair frequencies and resample-rebuilt complete-link groups are retained.
- {null_permutations} joint-Y-row within-style null refits preserve target
  dependence. `null_statistics.npz` retains all absolute adjusted-rank statistics
  and source-row permutations; `null_selections.csv.gz` retains selection rows.
- Permutable observations: {permutable_sample_count}; singleton styles:
  {singleton_style_count}; within-style residual degrees of freedom:
  {within_style_residual_degrees_of_freedom}. Singleton Y rows never move.
  Style-by-style counts are in `style_effective_samples.csv`.

## Statistic, multiplicity, and limited resolution

The predeclared statistic is absolute **style-adjusted rank correlation**, not
bootstrap frequency or consensus rank. The permutation p-value is
`(1 + number of null statistics >= observed statistic) / (1 + B)`; BH adjustment
uses all {bh_family_size} pairs as one family, not just Top3 or promising rows.

Here the minimum attainable p is {minimum_p:.9g}. With 199 permutations in the
frozen full protocol it is 0.005 across 10,850 pairs. At BH q=0.05, the cutoff
only reaches that minimum at sorted rank {resolution_rank} for this run
(1,085 in the full protocol). This coarse Monte Carlo resolution substantially
limits discoveries. **No discoveries is not evidence of no association/effect**.
Observational within-style exchangeability is also not guaranteed, and no
causal or external significance claim is made.

Null Top3 frequency is a **descriptive selection probability**, never a p-value
for bootstrap stability. Group sizes and null any-member Top3 frequencies are
reported separately in `group_null_frequencies.csv`; larger groups can have
higher any-member probabilities without identifying a mechanism. Groups use
absolute rank correlation before style residualization, whereas rankings and
null tests use style-adjusted ranks. Group IDs are local to each training fit.

## Independent outer-fold numeric diagnostics

Each outer training fold independently rebuilds ranking and complete-link
replacement groups. Numeric processed Y, not test-target ranks, is predicted
using fixed-alpha-25 Ridge after training-only median imputation, numeric
population-SD scaling and training-style X/Y centering. Training style Y means
are added back, with training global X/Y fallback for an unseen style.

Five models are retained: StyleMean, each target's SelectedTop3, Top3GroupUnion,
Full217, and Full217MinusGroups. `outer_selected_top3.csv` and `outer_groups.csv`
record selections and training-local groups. `oof_predictions.csv.gz` records
every predicted and observed processed target, error and training SD;
`fold_target_errors.csv` and `fold_target_style_errors.csv.gz` record errors.
The primary comparison averages per-fold RMSE divided by that fold's training
population SD, separately for each target. Test outcomes never enter selection.

Priority screening requires primary stratified consensus frequency >= 0.5,
BH q <= 0.05, and the corresponding target's mean outer SelectedTop3 NRMSE
strictly below StyleMean. This only prioritizes internal exploration; it does
not reorder or suppress any of the original Top3 rows. The same previously
explored observations are not external validation. All null/negative results,
all pairwise tests and the style baseline are kept.
'''.format(minimum_p=minimum_p, resolution_rank=resolution_rank, **summary)
    (out / 'report.md').write_text(text, encoding='utf-8')


def run(data, protocol, output_dir):
    with threadpool_limits(limits=1):
        return _run(data, protocol, output_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=None,
                        help='Raw official input directory; byte hashes are checked by load_dataset')
    parser.add_argument('--output-dir', type=Path,
                        default=Path(__file__).resolve().parents[1] / 'results' / 'retrain_v2' / 'q2')
    args = parser.parse_args()
    check_output_dir(args.output_dir)
    summary = run(load_dataset(args.data_dir), load_protocol(), args.output_dir)
    print('Q2 complete: %d pairs, %d original-order Top3, %d exploratory priority rows' %
          (summary['all_pair_count'], summary['top3_count'], summary['priority_screen_count']))


if __name__ == '__main__':
    main()
