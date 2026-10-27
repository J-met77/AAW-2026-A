#!/usr/bin/env python3
"""Unified v3 Q2: prespecified streaming null and robust numeric diagnostics.

This is subsequent internal research on the same already-explored observations,
not new validation. Imports v2 mathematical methods, never old result artifacts.
"""
import argparse
import hashlib
from pathlib import Path
import time

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from retrain_q2 import (METHODS, MODELS, FLOOR, dot, _finite, rankz, residualize,
                        fit_ranking, complete_groups, joint_style_permutation,
                        bh_adjust, NumericStyleRidge, _selection_rows, _group_rows)
from unified_common import (load_dataset, load_protocol, build_outer_roles,
                            prepare_output, save_csv, save_json, RobustTransform)

STREAM_FORMAT = 'permutation-major, feature-major, target-major; C-order IEEE754 little-endian float64; absolute style-adjusted rank correlation; no header'


def _positive_integer(value, name):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or value < 1:
        raise ValueError('%s must be a positive integer' % name)
    return int(value)


def _permutation_evidence(x, y, styles, B, seed, audit_n=199, comparison_atol=1e-12):
    """Compute all-pair null counts + digest without retaining the full stream.

    For a within-style permutation P, ranks commute with P, style means are
    unchanged, M_style P=P M_style, and residual L2 norms are invariant. Thus
    Xr.T @ Yr[P] / fixed_norms is mathematically identical to refitting the
    impute/rank/pop-SD/style-center correlation pipeline for every permutation.
    Numeric equivalence to full refits is tested (floating summation roundoff
    can differ at machine precision). No rank-Ridge solve is needed for this
    predeclared correlation statistic. Descriptive Top3 uses separate refits.

    Seed stream is default_rng(seed), sorted unique styles, rng.permutation on
    each style's original row-index array including singletons. Digest updates
    use one p-by-t matrix per iteration in STREAM_FORMAT order. No early stop.
    Audit retention never affects RNG, counts, or full-budget digest. Counts
    use absolute >= observed - comparison_atol, a fixed conservative tie
    tolerance (default 1e-12); raw statistics and stream digest are unchanged.
    """
    B = _positive_integer(B, 'B')
    if isinstance(comparison_atol, (bool, np.bool_)) or not np.isscalar(comparison_atol):
        raise ValueError('comparison_atol must be a finite nonnegative scalar')
    comparison_atol = float(comparison_atol)
    if not np.isfinite(comparison_atol) or comparison_atol < 0:
        raise ValueError('comparison_atol must be a finite nonnegative scalar')
    if isinstance(audit_n, (bool, np.bool_)) or not isinstance(audit_n, (int, np.integer)) or audit_n < 0:
        raise ValueError('audit_n must be a nonnegative integer')
    started = time.perf_counter()
    x, y, styles = np.asarray(x, dtype=float), _finite(y, 'responses'), np.asarray(styles, str)
    if x.ndim != 2 or y.ndim != 2 or len(x) != len(y) or len(styles) != len(y) or len(x) == 0:
        raise ValueError('Invalid permutation evidence shapes')
    if x.shape[1] < 1 or y.shape[1] < 1:
        raise ValueError('Empty permutation family')
    # Keep BLAS inputs in their final layout; no repeated rank fitting or solves.
    xr, yr = residualize(rankz(x), styles), residualize(rankz(y), styles)
    xt = np.asfortranarray(xr.T)
    denominator = np.sqrt(np.sum(xr * xr, axis=0))[:, None] * np.sqrt(np.sum(yr * yr, axis=0))[None, :]
    valid = denominator > FLOOR
    def statistic(permuted):
        cross = dot(xt, np.asfortranarray(permuted))
        result = np.divide(cross, denominator, out=np.zeros_like(cross), where=valid)
        return np.abs(np.clip(result, -1., 1.))
    observed = statistic(yr)
    # Fixed conservative tolerance counts mathematical ties despite BLAS
    # summation-order roundoff. Raw statistics/digest are never rounded.
    comparison_threshold = observed - comparison_atol
    counts = np.zeros(observed.shape, dtype=np.int64)
    audit_n = min(int(audit_n), B)
    audit = np.empty((audit_n,) + observed.shape, dtype=float)
    audit_indices = np.empty((audit_n, len(y)), dtype=np.int64)
    rng = np.random.default_rng(seed)
    style_rows = [np.flatnonzero(styles == style) for style in np.unique(styles)]
    digest = hashlib.sha256()
    with threadpool_limits(limits=1):
        for iteration in range(B):
            indices = np.arange(len(y))
            for rows in style_rows:
                indices[rows] = rng.permutation(rows)
            absolute = statistic(yr[indices])
            counts += absolute >= comparison_threshold
            digest.update(np.asarray(absolute, dtype='<f8', order='C').tobytes(order='C'))
            if iteration < audit_n:
                audit[iteration] = absolute
                audit_indices[iteration] = indices
    pvalues = (1. + counts) / (B + 1.)
    return {'counts': counts, 'p': pvalues, 'q': bh_adjust(pvalues), 'digest': digest.hexdigest(),
            'audit_statistics': audit, 'audit_indices': audit_indices, 'observed_absolute': observed,
            'B': B, 'seed': int(seed), 'audit_n': audit_n, 'stream_format': STREAM_FORMAT,
            'stream_bytes': int(B * observed.size * 8),
            'comparison_atol': comparison_atol,
            'comparison_rule': 'absolute >= observed_absolute - comparison_atol',
            'elapsed_seconds': float(time.perf_counter() - started)}


def permutation_evidence(x, y, styles, B, seed, audit_n=199, comparison_atol=1e-12):
    """Public single-thread evidence API; returns counts,p,q,digest and audit arrays.

    See _permutation_evidence for exact RNG, algebraic equivalence and byte order.
    """
    with threadpool_limits(limits=1):
        return _permutation_evidence(x, y, styles, B, seed, audit_n, comparison_atol)


class RobustStyleRidge:
    """Fit training-only robust asinh, then numeric impute/scale/style Ridge.

    Y is always processed continuous Y, never rank-transformed. An unseen style
    uses training global X/Y centers. Empty feature subsets are StyleMean.
    """
    def __init__(self, alpha=25.):
        self.alpha = float(alpha)

    def fit(self, x, y, styles):
        x = np.asarray(x, dtype=float)
        self.robust_ = RobustTransform(kind='asinh').fit(x) if x.shape[1] else None
        transformed = self.robust_.transform(x) if self.robust_ is not None else x
        self.numeric_ = NumericStyleRidge(self.alpha).fit(transformed, y, styles)
        return self

    def predict(self, x, styles):
        transformed = self.robust_.transform(x) if self.robust_ is not None else np.asarray(x, float)
        return self.numeric_.predict(transformed, styles)


def fit_outer_fold(x, y, styles, role, alpha=25., threshold=.7):
    """Independent training-only selections, groups, robust fits, numeric Y OOF."""
    x, y, styles = np.asarray(x, float), np.asarray(y, float), np.asarray(styles, str)
    train, test = np.asarray(role['train'], int), np.asarray(role['test'], int)
    xt, yt, st = x[train], y[train], styles[train]
    ranking = fit_ranking(xt, yt, st, alpha)
    labels, groups = complete_groups(ranking['correlation'], threshold)
    tops = ranking['tops']['consensus']
    predictions, subsets = {}, {}
    for name in ('StyleMean', 'Full217'):
        features = np.arange(x.shape[1]) if name == 'Full217' else np.array([], dtype=int)
        model = RobustStyleRidge(alpha).fit(xt[:, features], yt, st)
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
            model = RobustStyleRidge(alpha).fit(xt[:, features], yt[:, target], st)
            predictions[name][:, target] = model.predict(x[test][:, features], styles[test])[:, 0]
            subsets[name].append(features)
    sd = np.sqrt(np.mean((yt - yt.mean(axis=0)) ** 2, axis=0))
    return {'fold': int(role['fold']), 'tops': tops, 'labels': labels, 'groups': groups,
            'ranking': ranking, 'subsets': subsets, 'predictions': predictions,
            'train_sd': np.maximum(sd, FLOOR),
            'style_seen_in_train': np.isin(styles[test], np.unique(st))}


def _bootstrap(x, y, styles, beer, names, targets, cfg, out):
    rows, draws, group_rows, frequencies = [], [], [], {}
    rng = np.random.default_rng(int(cfg['bootstrap']['seed']))
    for scheme in ('style_stratified', 'ordinary_pairs'):
        budget = _positive_integer(cfg['bootstrap'][scheme], scheme)
        counts = {method: np.zeros((len(names), len(targets)), dtype=int) for method in METHODS}
        for replicate in range(budget):
            if scheme == 'style_stratified':
                indices = np.concatenate([rng.choice(ix, len(ix), replace=True)
                                          for ix in (np.flatnonzero(styles == s) for s in np.unique(styles))])
            else:
                indices = rng.choice(len(x), len(x), replace=True)
            fitted = fit_ranking(x[indices], y[indices], styles[indices], float(cfg['ridge_alpha']))
            labels, groups = complete_groups(fitted['correlation'], float(cfg['complete_link_threshold']))
            group_rows.extend(dict(row, scheme=scheme, replicate=replicate + 1)
                              for row in _group_rows(labels, groups, names, 'bootstrap'))
            rows.extend(_selection_rows(fitted, names, targets, 'bootstrap', replicate + 1, scheme))
            for method in METHODS:
                for target in range(len(targets)):
                    counts[method][fitted['tops'][method][:, target], target] += 1
            draws.extend({'scheme': scheme, 'replicate': replicate + 1, 'draw_position': j,
                          'source_row': int(index), 'beer': int(beer[index])} for j, index in enumerate(indices))
        frequencies[scheme] = counts
    save_csv(out / 'bootstrap_selections.csv.gz', rows)
    save_csv(out / 'bootstrap_draws.csv.gz', draws)
    save_csv(out / 'bootstrap_groups.csv.gz', group_rows)
    return frequencies


def _descriptive_null(x, y, styles, names, targets, labels, groups, cfg, out):
    null_cfg = cfg['descriptive_null']
    budget = _positive_integer(null_cfg['permutations'], 'descriptive_permutations')
    rng = np.random.default_rng(int(null_cfg['seed']))
    counts = {method: np.zeros((len(names), len(targets)), dtype=int) for method in METHODS}
    group_counts = {method: np.zeros((len(groups), len(targets)), dtype=int) for method in METHODS}
    rows, permutation_rows = [], []
    for replicate in range(budget):
        permuted, indices = joint_style_permutation(y, styles, rng)
        # Full ranking refits, not the high-budget correlation-only shortcut.
        fitted = fit_ranking(x, permuted, styles, float(cfg['ridge_alpha']))
        rows.extend(_selection_rows(fitted, names, targets, 'descriptive_joint_y_null', replicate + 1))
        permutation_rows.extend({'replicate': replicate + 1, 'destination_row': j,
                                 'source_row': int(index)} for j, index in enumerate(indices))
        for method in METHODS:
            for target in range(len(targets)):
                selected = fitted['tops'][method][:, target]
                counts[method][selected, target] += 1
                group_counts[method][np.unique(labels[selected]), target] += 1
    group_rows = []
    for group, members in enumerate(groups):
        for target, name in enumerate(targets):
            row = {'group': 'G%03d' % (group + 1), 'group_size': len(members),
                   'target': name, 'descriptive_null_permutations': budget}
            for method in METHODS:
                row[method + '_null_anymember_count'] = int(group_counts[method][group, target])
                row[method + '_null_anymember_frequency'] = float(group_counts[method][group, target] / budget)
            group_rows.append(row)
    save_csv(out / 'null_selections.csv.gz', rows)
    save_csv(out / 'descriptive_null_permutations.csv.gz', permutation_rows)
    save_csv(out / 'group_null_frequencies.csv', group_rows)
    return counts


def _outer_validation(x, y, styles, beer, names, targets, data, protocol, cfg, out):
    fold_metrics, style_metrics, oof, selected_rows, group_rows, role_rows, subset_rows = [], [], [], [], [], [], []
    held_out, unknown_style_rows = [], set()
    for role in build_outer_roles(data, protocol):
        train, test = np.asarray(role['train'], int), np.asarray(role['test'], int)
        if np.intersect1d(train, test).size:
            raise ValueError('Outer train/test overlap')
        held_out.extend(test.tolist())
        result = fit_outer_fold(x, y, styles, role, float(cfg['ridge_alpha']), float(cfg['complete_link_threshold']))
        fold = result['fold']
        for role_name in ('train', 'test', 'proper', 'cal'):
            role_rows.extend({'fold': fold, 'role': role_name, 'source_row': int(index), 'beer': int(beer[index])}
                             for index in role.get(role_name, []))
        group_rows.extend(_group_rows(result['labels'], result['groups'], names, 'outer_training', fold))
        for target, target_name in enumerate(targets):
            for rank, index in enumerate(result['tops'][:, target], 1):
                selected_rows.append({'fold': fold, 'target': target_name, 'rank': rank,
                                      'feature': names[index], 'feature_index': int(index),
                                      'group': 'G%03d' % (int(result['labels'][index]) + 1),
                                      'group_size': len(result['groups'][int(result['labels'][index])])})
            for model_name in MODELS:
                features = (np.arange(len(names)) if model_name == 'Full217' else
                            np.array([], int) if model_name == 'StyleMean' else
                            result['subsets'][model_name][target])
                # One membership row per feature; zero-feature models still have
                # explicit n_features=0 rows in fold-target error tables below.
                subset_rows.extend({'fold': fold, 'target': target_name, 'model': model_name,
                                    'feature': names[index], 'feature_index': int(index)} for index in features)
        for model_name in MODELS:
            prediction = result['predictions'][model_name]
            errors = prediction - y[test]
            for target, target_name in enumerate(targets):
                sd = float(result['train_sd'][target])
                n_features = (len(names) if model_name == 'Full217' else 0 if model_name == 'StyleMean'
                              else len(result['subsets'][model_name][target]))
                rmse = float(np.sqrt(np.mean(errors[:, target] ** 2)))
                fold_metrics.append({'fold': fold, 'model': model_name, 'target': target_name,
                                     'numeric_transform': 'asinh', 'n_features': n_features,
                                     'n_train': len(train), 'n_test': len(test), 'train_population_sd': sd,
                                     'rmse': rmse, 'mae': float(np.mean(np.abs(errors[:, target]))), 'nrmse': rmse / sd})
                for style in np.unique(styles[test]):
                    mask = styles[test] == style
                    local_rmse = float(np.sqrt(np.mean(errors[mask, target] ** 2)))
                    style_metrics.append({'fold': fold, 'model': model_name, 'target': target_name,
                                          'style': style, 'n_test': int(mask.sum()), 'rmse': local_rmse,
                                          'mae': float(np.mean(np.abs(errors[mask, target]))),
                                          'train_population_sd': sd, 'nrmse': local_rmse / sd,
                                          'style_seen_in_train': bool(np.all(result['style_seen_in_train'][mask]))})
                for local, index in enumerate(test):
                    seen = bool(result['style_seen_in_train'][local])
                    if not seen:
                        unknown_style_rows.add(int(index))
                    oof.append({'fold': fold, 'source_row': int(index), 'beer': int(beer[index]),
                                'style': styles[index], 'style_seen_in_train': seen,
                                'support_status': 'seen_style_not_a_validity_certificate' if seen else 'unknown_style_global_fallback_not_validated',
                                'target': target_name, 'model': model_name, 'numeric_transform': 'asinh',
                                'observed_processed_y': float(y[index, target]),
                                'predicted_processed_y': float(prediction[local, target]),
                                'error': float(errors[local, target]), 'train_population_sd': sd})
    if sorted(held_out) != list(range(len(x))):
        raise ValueError('Outer test roles must cover every row exactly once')
    save_csv(out / 'outer_roles.csv', role_rows)
    save_csv(out / 'outer_groups.csv', group_rows)
    save_csv(out / 'outer_selected_top3.csv', selected_rows)
    save_csv(out / 'outer_model_features.csv.gz', subset_rows)
    save_csv(out / 'fold_target_errors.csv', fold_metrics)
    save_csv(out / 'fold_target_style_errors.csv.gz', style_metrics)
    save_csv(out / 'oof_predictions.csv.gz', oof)
    metrics = pd.DataFrame(fold_metrics)
    target_means = metrics.groupby(['target', 'model'], sort=False)['nrmse'].mean()
    comparisons = []
    for target in targets:
        baseline, selected = float(target_means.loc[target, 'StyleMean']), float(target_means.loc[target, 'SelectedTop3'])
        comparisons.append({'target': target, 'style_mean_outer_nrmse': baseline,
                            'selected_top3_mean_outer_nrmse': selected,
                            'selected_top3_better_than_style': bool(selected < baseline),
                            **{name + '_mean_outer_nrmse': float(target_means.loc[target, name])
                               for name in MODELS if name not in ('StyleMean', 'SelectedTop3')}})
    save_csv(out / 'target_outer_comparisons.csv', comparisons)
    return metrics, {row['target']: row for row in comparisons}, len(unknown_style_rows)


def _run(data, protocol, output_dir):
    started = time.perf_counter()
    requested = Path(output_dir)
    if requested.is_symlink():
        raise ValueError('Output must not be a symlink')
    if requested.exists() and (not requested.is_dir() or any(requested.iterdir())):
        raise FileExistsError('Output must be new or empty')
    out = Path(prepare_output(requested))
    cfg = protocol['q2']
    save_json(out / 'protocol_used.json', protocol)
    names, targets = list(data['molecules']), list(data['targets'])
    if len(set(names)) != len(names) or names != [name for name in data['features'] if name in set(names)]:
        raise ValueError('Molecule identities must uniquely preserve original feature order')
    x = data['x'].loc[:, names].to_numpy(dtype=float)
    y, styles, beer = _finite(data['y'], 'responses'), np.asarray(data['styles'], str), np.asarray(data['beer'])
    if y.shape != (len(x), len(targets)) or len(styles) != len(x):
        raise ValueError('Response/style shape mismatch')
    alpha, threshold = float(cfg['ridge_alpha']), float(cfg['complete_link_threshold'])
    observed = fit_ranking(x, y, styles, alpha)
    labels, groups = complete_groups(observed['correlation'], threshold)
    save_csv(out / 'full_groups.csv', _group_rows(labels, groups, names, 'all_sample_descriptive'))
    save_csv(out / 'full_selections.csv', _selection_rows(observed, names, targets, 'all_sample', 0))
    save_csv(out / 'source_identity_evidence.csv', [
        {'feature': name, 'feature_index': index, 'identity_status': 'static_schema_identity',
         'source_status': 'unknown', 'chemical_source_verified': False,
         'source_evidence': 'identity_only_no_verified_provenance_in_this_module'} for index, name in enumerate(names)])
    bootstrap_started = time.perf_counter()
    boot = _bootstrap(x, y, styles, beer, names, targets, cfg, out)
    bootstrap_seconds = time.perf_counter() - bootstrap_started
    null_cfg = cfg['null']
    evidence = permutation_evidence(x, y, styles, B=null_cfg['permutations'], seed=int(null_cfg['seed']),
                                    audit_n=int(null_cfg.get('audit_n', 199)),
                                    comparison_atol=null_cfg.get('comparison_atol', 1e-12))
    np.savez_compressed(out / 'permutation_evidence.npz', counts=evidence['counts'], p=evidence['p'], q=evidence['q'],
                        observed_absolute=evidence['observed_absolute'], molecules=np.asarray(names), targets=np.asarray(targets))
    np.savez_compressed(out / 'null_audit.npz', absolute_correlation=evidence['audit_statistics'],
                        source_row_indices=evidence['audit_indices'], molecules=np.asarray(names), targets=np.asarray(targets))
    evidence_metadata = {key: evidence[key] for key in ('B', 'seed', 'audit_n', 'stream_format', 'stream_bytes', 'elapsed_seconds', 'comparison_atol', 'comparison_rule')}
    evidence_metadata.update(stream_sha256=evidence['digest'],
                             statistic='absolute style-adjusted average-rank correlation',
                             optimization='cache rank/style residuals; permute complete Y rows within styles; no Ridge solves',
                             comparison='absolute >= observed_absolute - comparison_atol; fixed conservative ties; no adaptive stopping',
                             p_formula='(1+counts)/(B+1)', bh_family_size=len(names) * len(targets))
    save_json(out / 'permutation_metadata.json', evidence_metadata)
    descriptive_started = time.perf_counter()
    null_counts = _descriptive_null(x, y, styles, names, targets, labels, groups, cfg, out)
    descriptive_seconds = time.perf_counter() - descriptive_started
    metrics, comparison, unknown_rows = _outer_validation(x, y, styles, beer, names, targets, data, protocol, cfg, out)
    all_pairs, top_rows = [], []
    screen = cfg['priority_screen']
    for target_index, target_name in enumerate(targets):
        selected = set(observed['tops']['consensus'][:, target_index])
        local_rows = {}
        for feature, name in enumerate(names):
            main_frequency = boot['style_stratified']['consensus'][feature, target_index] / int(cfg['bootstrap']['style_stratified'])
            row = {'target': target_name, 'feature': name, 'feature_index': feature,
                   'consensus_rank': int(observed['ranks']['consensus'][feature, target_index]),
                   'correlation_ordinal_rank': int(observed['ranks']['correlation'][feature, target_index]),
                   'ridge_ordinal_rank': int(observed['ranks']['ridge'][feature, target_index]),
                   'mean_ordinal_rank': float(observed['meanrank'][feature, target_index]),
                   'adjusted_rank_correlation': float(observed['adjusted'][feature, target_index]),
                   'rank_ridge_coefficient': float(observed['beta'][feature, target_index]),
                   'zero_residual_x': bool(observed['zero_residual_x'][feature]),
                   'zero_residual_y': bool(observed['zero_residual_y'][target_index]),
                   'group': 'G%03d' % (int(labels[feature]) + 1), 'group_size': len(groups[int(labels[feature])]),
                   'null_statistic_exceedance_count': int(evidence['counts'][feature, target_index]),
                   'null_permutations': evidence['B'], 'permutation_p': float(evidence['p'][feature, target_index]),
                   'bh_q': float(evidence['q'][feature, target_index]), 'is_selected_top3': feature in selected,
                   'priority_screen': bool(main_frequency >= screen['stratified_frequency_min']
                                          and evidence['q'][feature, target_index] <= screen['fdr_max']
                                          and comparison[target_name]['selected_top3_better_than_style']),
                   'source_status': 'unknown', 'chemical_source_verified': False,
                   'numeric_transform': 'asinh',
                   **{key: value for key, value in comparison[target_name].items() if key != 'target'}}
            for scheme in ('style_stratified', 'ordinary_pairs'):
                for method in METHODS:
                    count = int(boot[scheme][method][feature, target_index])
                    row[scheme + '_' + method + '_count'] = count
                    row[scheme + '_' + method + '_frequency'] = count / int(cfg['bootstrap'][scheme])
            for method in METHODS:
                count = int(null_counts[method][feature, target_index])
                row[method + '_null_top3_count'] = count
                row[method + '_null_top3_frequency'] = count / int(cfg['descriptive_null']['permutations'])
            row['descriptive_null_permutations'] = int(cfg['descriptive_null']['permutations'])
            all_pairs.append(row)
            local_rows[feature] = row
        top_rows.extend(local_rows[int(feature)].copy() for feature in observed['tops']['consensus'][:, target_index])
    save_csv(out / 'all_pairs.csv', all_pairs)
    save_csv(out / 'top3.csv', top_rows)
    style_sizes = {style: int(np.sum(styles == style)) for style in np.unique(styles)}
    save_csv(out / 'style_effective_samples.csv', [
        {'style': style, 'sample_count': size, 'permutable_sample_count': size if size > 1 else 0,
         'within_style_residual_degrees_of_freedom': size - 1, 'singleton_unpermuted': size == 1}
        for style, size in style_sizes.items()])
    summary = {'protocol_id': protocol.get('id', ''), 'input_hashes': data['input_hashes'],
               'scope': 'Subsequent internal exploration on already-explored observations; not new external validation or causality.',
               'implementation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               'ranking_implementation_sha256': hashlib.sha256(Path(__file__).with_name('retrain_q2.py').read_bytes()).hexdigest(),
               'protocol_snapshot_sha256': hashlib.sha256((out / 'protocol_used.json').read_bytes()).hexdigest(),
               'n': len(x), 'candidate_count': len(names), 'molecule_count': len(names), 'target_count': len(targets),
               'all_pair_count': len(all_pairs), 'top3_count': len(top_rows),
               'priority_screen_count': sum(row['priority_screen'] for row in top_rows),
               'bh_discovery_count_all_pairs': int(np.sum(evidence['q'] <= screen['fdr_max'])),
               'ridge_alpha': alpha, 'complete_link_threshold': threshold, 'numeric_transform': 'asinh',
               'full_group_count': len(groups), 'bootstrap': cfg['bootstrap'],
               'stratified_bootstraps': int(cfg['bootstrap']['style_stratified']),
               'ordinary_bootstraps': int(cfg['bootstrap']['ordinary_pairs']),
               'null_permutations': evidence['B'], 'null_seed': evidence['seed'],
               'null_stream_sha256': evidence['digest'], 'null_stream_format': STREAM_FORMAT,
               'null_comparison_atol': evidence['comparison_atol'],
               'null_comparison_rule': evidence['comparison_rule'],
               'null_stream_bytes': evidence['stream_bytes'], 'audit_permutations': evidence['audit_n'],
               'descriptive_null_permutations': int(cfg['descriptive_null']['permutations']),
               'descriptive_null_seed': int(cfg['descriptive_null']['seed']),
               'minimum_attainable_permutation_p': 1. / (evidence['B'] + 1),
               'bh_family_size': len(names) * len(targets),
               'permutable_sample_count': sum(size for size in style_sizes.values() if size > 1),
               'within_style_residual_degrees_of_freedom': len(x) - len(style_sizes),
               'singleton_style_count': sum(size == 1 for size in style_sizes.values()),
               'outer_unknown_style_sample_count': unknown_rows,
               'verified_source_count': 0, 'unknown_source_count': len(names),
               'mean_outer_nrmse': {model: float(metrics.loc[metrics.model == model, 'nrmse'].mean()) for model in MODELS},
               'elapsed_seconds': float(time.perf_counter() - started),
               'phase_seconds': {'bootstrap': float(bootstrap_seconds), 'correlation_null': evidence['elapsed_seconds'],
                                 'descriptive_null': float(descriptive_seconds)},
               'boundaries': [
                   'Same previously explored observations; larger fixed null budget is follow-up research, not independent validation.',
                   'Training-only median, average ranks, population SD, style residualization; ordinal ties use original feature order.',
                   'Complete-link groups use pre-style absolute rank correlation and are local to each fit.',
                   'All-missing bootstrap columns keep their identity with outcome-independent zero-median fallback.',
                   '249999 correlation permutations fixed before results, never extended adaptively; exact plus-one p and global BH.',
                   '999 separate complete-ranking null permutations are descriptive; not a p-value for bootstrap frequency.',
                   'Singleton styles do not permute; within-style observational exchangeability is not assured.',
                   'Numeric diagnostics use training-only robust asinh then impute/scale/style residual Ridge alpha25; Y stays numeric.',
                   'Unknown styles receive global numeric fallback, not an OOD or validity pass.',
                   'Static molecule identities only: unknown provenance is not verified evidence and is never treated as passed.',
                   'Priority screen is exploratory, not causal or external significance; all original-order Top3 and negative pairs retained.']}
    save_json(out / 'summary.json', summary)
    _write_report(out, summary)
    return summary


def _write_report(out, summary):
    text = '''# Unified v3 Q2: follow-up internal exploration

{scope}

## Fixed budgets and evidence
- Pool {candidate_count}; targets {target_count}; observations {n}.
- All {all_pair_count} pairwise tests and original-order {top3_count} Top3 rows retained, including negative/null results.
- Full bootstrap refits: {stratified_bootstraps} stratified + {ordinary_bootstraps} ordinary, with every draw, selection and training-local complete-link group saved.
- Actual correlation null budget {null_permutations}, seed {null_seed}; protocol default **249999**, fixed before looking at results, never adaptively extended. Each iteration computes every absolute style-adjusted rank correlation. Rank/style residual caching is algebraically equivalent to within-style joint-Y full refitting; no 249999 Ridge solves.
- Actual descriptive complete-ranking null budget {descriptive_null_permutations}, separately seeded; full protocol default **999**. Its Top3/group-any-member frequencies are descriptions, NOT bootstrap-frequency p-values.
- Plus-one p=(1+exceedances)/(1+B), comparison **absolute >= observed_absolute - {null_comparison_atol:.9g}**. This fixed conservative tie tolerance includes mathematical ties despite floating summation roundoff; the original raw-statistic digest is unchanged and unrounded. This is a v3 comparison improvement; frozen v2 is not rewritten. Minimum p={minimum_attainable_permutation_p:.9g}; one BH family of {bh_family_size}. Full budget minimum 4e-6 is below .05/10850 (~4.61e-6), resolving the old 199-permutation limitation but NOT establishing exchangeability, power or causality.
- Full stream SHA256: `{null_stream_sha256}`. Ordering: {null_stream_format}. {null_stream_bytes} stream bytes were hashed, not saved in full. Counts/p/q are in `permutation_evidence.npz`; first {audit_permutations} full matrices + Y-row source indices in `null_audit.npz`; seed/budget/format in `permutation_metadata.json` permit complete independent replay. No early stopping.
- Permutable n={permutable_sample_count}; singleton styles={singleton_style_count}; within-style residual df={within_style_residual_degrees_of_freedom}. Singleton rows remain unchanged, joint target dependence remains intact.

## Numeric outer-fold diagnostics, not rank predictions
Five models: StyleMean, per-target SelectedTop3, Top3GroupUnion, Full217, Full217MinusGroups. Every outer-training fold independently selects and rebuilds groups. Predictor preprocessing is training-only robust **asinh**, then median imputation, population-SD scaling and training-style X centering; fixed Ridge alpha25. Responses remain numeric processed Y; training style Y means are added with global fallback. No test-Y ranks or alpha selection. Groups use pre-style rank correlation, not the adjusted correlation used for ranking/testing.

All fold groups, selected molecules, complete model-feature membership and roles are saved. `oof_predictions.csv.gz` contains every numeric observed/predicted target, signed error, fold training SD and unknown-style flags. Fold-target and fold-target-style errors allow exact NRMSE recomputation; mean outer NRMSE is mean fold RMSE / that fold's training population SD, not pooled RMSE. Unknown style rows={outer_unknown_style_sample_count}: global fallback is explicitly **not validated**, not passed. Known styles likewise are not chemical/physical certificates.

Exploratory priority requires stratified consensus frequency>=.5, global BHq<=.05 and that target's mean outer SelectedTop3 NRMSE below StyleMean. Priority Top3 rows={priority_screen_count}; all-pair BH discoveries={bh_discovery_count_all_pairs}. Screening does not reorder/suppress Top3, and no discovery does not prove no association.

## Identity and interpretation boundary
This module supplies only static schema identities. Verified chemical-source claims={verified_source_count}; unknown provenance={unknown_source_count}. `source_identity_evidence.csv` marks every unknown explicitly; unknown is not a pass, no fabricated provenance or literature certification. Group sizes and descriptive null any-member frequencies are separate and cannot establish mechanisms. Nonexchangeable observational styles, repeated use of the same observations and post-v2 budget changes preclude new external/causal validation claims.

Elapsed seconds={elapsed_seconds:.3f}; phase timing is in summary. Larger fixed permutation budget only improves Monte Carlo resolution; bootstrap stability is not significance and numerical/association screens are not sensory, chemistry or brewing guarantees.
'''.format(**summary)
    (out / 'report.md').write_text(text, encoding='utf-8')


def run(data, protocol, output_dir):
    with threadpool_limits(limits=1):
        return _run(data, protocol, output_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=None)
    parser.add_argument('--output-dir', type=Path,
                        default=Path(__file__).resolve().parents[1] / 'results' / 'unified_v3' / 'q2')
    args = parser.parse_args()
    summary = run(load_dataset(args.data_dir), load_protocol(), args.output_dir)
    print('Q2 v3 complete: %d pairs, %d Top3, %d exploratory priorities; null B=%d, stream SHA256=%s' %
          (summary['all_pair_count'], summary['top3_count'], summary['priority_screen_count'],
           summary['null_permutations'], summary['null_stream_sha256']))


if __name__ == '__main__':
    main()
