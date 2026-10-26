"""Frozen Q3 generation and geometric screening; no Y and no real-data fitting at import.

Afit fits generators/geometry, Acal normalizes/calibrates gates, B alone fits the
independent recognizer/reference, C is used only for final measurement. No retry,
no best-batch selection, no configuration selection on C. Native values always
mean *stored* measurement scale, not a claim about physical/chemical units.
"""
from __future__ import annotations

import json
from contextlib import nullcontext
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist, pdist
from scipy.stats import ks_2samp, norm, rankdata

SEED = 20261027
CONFIGS = ('shared_residual_bootstrap', 'factor_shrink_rank8', 'per_style_copula_shrink')
QUANTILES = (0.8, 0.9, 0.95, 1.0)
ROLE_NAMES = ('afit', 'acal', 'b', 'c')


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except ImportError:
        return nullcontext()


def _json(value):
    if isinstance(value, dict):
        return {str(k): _json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [_json(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    return value


def _mm(a, b):
    # Small fixed matrices: einsum avoids platform BLAS floating-flag artifacts
    # and runs single-threaded without repeated p-by-p solves.
    result = np.einsum('ij,jk->ik', a, b, optimize=False)
    if not np.isfinite(result).all():
        raise FloatingPointError('Nonfinite low-rank matrix product')
    return result


def _validate_protocol(protocol):
    spec = protocol.get('q3', {})
    fixed = {'seed': SEED, 'kappa': 5., 'rank': 8, 'temperature': .65,
             'near_copy_noise': 1e-4, 'copy_epsilon': 1e-8, 'attempts': 1,
             'gate_quantile_grid': list(QUANTILES), 'generation_configs': list(CONFIGS)}
    for key, value in fixed.items():
        if key in spec and spec[key] != value:
            raise ValueError(f'Q3 frozen protocol mismatch: {key}')


def _matrix(x):
    value = np.asarray(x, dtype=float)
    if value.ndim != 2:
        raise ValueError('Expected a two-dimensional feature matrix')
    return value


def _labels(styles, n):
    labels = np.asarray(styles, dtype=str)
    if labels.shape != (n,):
        raise ValueError('styles must contain one label per row')
    return labels


def _upper_quantile(x, q):
    # Explicit order statistic, equivalent to quantile(method='higher').
    x = np.sort(np.asarray(x, dtype=float))
    return float(x[int(np.ceil((len(x) - 1) * q))])


class LocalScale:
    """Common robust asinh transform plus Afit/B-local finite imputation.

    Imputation is only for fitted math. Query missingness remains visible and is
    never interpreted as passing a gate or as complete external evidence.
    """
    def fit(self, x):
        from unified_common import RobustTransform
        x = _matrix(x)
        if not len(x):
            raise ValueError('Cannot fit a scale on zero rows')
        self.n_features_ = x.shape[1]
        finite = np.isfinite(x)
        self.observed_ = finite.any(axis=0)
        clean = np.where(finite, x, np.nan)
        fill, local_scale = np.zeros(x.shape[1]), np.ones(x.shape[1])
        for j in range(x.shape[1]):
            if self.observed_[j]:
                column = clean[finite[:, j], j]
                fill[j] = np.median(column)
                iqr = np.quantile(column, .75) - np.quantile(column, .25)
                sd = np.std(column)
                local_scale[j] = iqr if iqr > 1e-12 else sd if sd > 1e-12 else 1.
        # Fit on observed local coordinates BEFORE imputation, preserving the
        # finite-only median/IQR even when a column has substantial missingness.
        complete = np.where(finite, x, fill)
        self.transform_ = RobustTransform(kind='asinh').fit(clean)
        z = np.asarray(self.transform_.transform(complete), float)
        self.fill_ = np.median(z, axis=0)
        self.center_ = fill.copy()
        self.scale_ = local_scale
        self.fit_rows_ = len(x)
        return self

    def transform(self, x):
        x = _matrix(x)
        if x.shape[1] != self.n_features_:
            raise ValueError('Feature count does not match fit')
        z = np.asarray(self.transform_.transform(np.where(np.isfinite(x), x, np.nan)), float)
        return np.where(np.isfinite(z), z, self.fill_)

    def inverse(self, z):
        z = np.asarray(z, float)
        try:
            return np.asarray(self.transform_.inverse(z), float)
        except (ValueError, FloatingPointError, OverflowError):
            # No clipping/retry/resampling: unrepresentable rows remain unknown.
            result = np.full(z.shape, np.nan)
            for i in range(len(z)):
                try:
                    result[i] = self.transform_.inverse(z[i:i+1])[0]
                except (ValueError, FloatingPointError, OverflowError):
                    pass
            return result

    def audit(self):
        return _json({'fit_rows': self.fit_rows_, 'observed_columns': self.observed_,
                      'raw_finite_median': self.center_, 'raw_finite_iqr': self.scale_,
                      'transformed_imputation': self.fill_,
                      'common_transform': self.transform_.audit()})


def _factor(residual, rank=8):
    rank = max(0, min(rank, residual.shape[0] - 1, residual.shape[1]))
    if not rank:
        return np.empty((0, residual.shape[1])), np.empty(0), np.std(residual, axis=0)
    with _single_thread():
        _, singular, vt = np.linalg.svd(residual, full_matrices=False)
    basis = vt[:rank]
    sd = singular[:rank] / np.sqrt(max(1, len(residual) - 1))
    remainder = residual - _mm(_mm(residual, basis.T), basis)
    diagonal = np.sqrt(np.mean(remainder ** 2, axis=0))
    return basis, sd, diagonal


class Generator:
    """Reusable fitted generator. sample(style,n,rng)->native ndarray; audit()->dict.

    Fixed formulas, no gate feedback. All configurations learn a *global* scale
    from Afit, never from Acal/B/C. Missing source columns stay NaN in output.
    """
    def __init__(self, config, protocol):
        if config not in CONFIGS:
            raise ValueError(f'Unknown fixed generator configuration: {config}')
        _validate_protocol(protocol)
        self.config, self.protocol = config, protocol

    def fit(self, x, styles):
        x = _matrix(x)
        styles = _labels(styles, len(x))
        self.supported = len(x) >= 2
        self.native = x.copy()
        self.styles = styles.copy()
        if not self.supported:
            self.transform, self.z, self.local = None, np.empty_like(x), {}
            return self
        self.transform = LocalScale().fit(x)
        self.z = self.transform.transform(x)
        self.global_mean = self.z.mean(axis=0)
        self.local = {}
        residual = np.empty_like(self.z)
        for style in sorted(set(styles)):
            z = self.z[styles == style]
            mean = z.mean(axis=0)
            partial = (len(z) * mean + 5. * self.global_mean) / (len(z) + 5.)
            self.local[style] = {'z': z, 'native': x[styles == style],
                                 'fit_indices': np.flatnonzero(styles == style),
                                 'mean': mean, 'partial': partial,
                                 'n': len(z), 'fallback': 'global' if len(z) < 8 else None}
            residual[styles == style] = z - mean
        self.residual = residual
        self.basis, self.factor_sd, self.diagonal = _factor(residual, 8)
        # Empirical Gaussian copulas: finite fixed shrinkage; no matrix solve per point.
        self.global_copula = self._copula(self.z)
        self.style_copulas = {}
        if self.config == 'per_style_copula_shrink':
            for style, info in self.local.items():
                if info['n'] >= 8:
                    self.style_copulas[style] = self._copula(info['z'])
        return self

    @staticmethod
    def _copula(z):
        n, p = z.shape
        scores = np.column_stack([norm.ppf((rankdata(z[:, j]) - .5) / n) for j in range(p)])
        scores -= scores.mean(axis=0)
        denom = np.std(scores, axis=0, ddof=0)
        denom[denom < 1e-12] = 1.
        scores /= denom
        # Covariance shrinkage to identity represented as low-rank + diagonal.
        # Thus sample costs O(n*p), never a p-by-p solve per generated row.
        return {'sorted': np.sort(z, axis=0), 'scores': scores,
                'rho': n / (n + p + 5.)}

    def sample(self, style, n, rng):
        if not isinstance(n, (int, np.integer)) or n < 0:
            raise ValueError('n must be a nonnegative integer')
        if not hasattr(rng, 'normal'):
            raise TypeError('Pass an explicit numpy random generator')
        if style not in self.local:
            return np.full((n, self.z.shape[1]), np.nan)
        info = self.local[style]
        p = self.z.shape[1]
        if self.config == 'shared_residual_bootstrap':
            z = info['partial'] + self.residual[rng.integers(len(self.residual), size=n)]
        elif self.config == 'factor_shrink_rank8':
            low = _mm(rng.normal(size=(n, len(self.factor_sd))) * self.factor_sd, self.basis)
            z = info['partial'] + .65 * (low + rng.normal(size=(n, p)) * self.diagonal)
        else:
            copula = self.style_copulas.get(style, self.global_copula)
            scores, rho = copula['scores'], copula['rho']
            latent = (np.sqrt(rho) * _mm(rng.normal(size=(n, len(scores))), scores) /
                      np.sqrt(len(scores)) + np.sqrt(1. - rho) * rng.normal(size=(n, p)))
            u = norm.cdf(latent)
            grid = (np.arange(len(scores)) + .5) / len(scores)
            z = np.column_stack([np.interp(u[:, j], grid, copula['sorted'][:, j]) for j in range(p)])
        native = self.transform.inverse(z)
        native[:, ~self.transform.observed_] = np.nan
        return native

    def audit(self):
        if not self.supported:
            return {'config': self.config, 'fit_rows': len(self.z), 'supported': False,
                    'reason': 'global_fit_n_lt_2', 'unknown_output': True, 'styles': {}}
        return _json({'config': self.config, 'fit_rows': len(self.z), 'supported': True,
                      'rank': len(self.factor_sd),
                      'partial_pooling_kappa': 5., 'factor_temperature': .65,
                      'copula_min_style_n': 8, 'sample_attempts_K': 1,
                      'scale': self.transform.audit(),
                      'styles': {s: {'n': v['n'], 'fallback':
                                    v['fallback'] if self.config == 'per_style_copula_shrink' else None}
                                 for s, v in self.local.items()},
                      'unknown_style_policy': 'all_NaN; not a certified style-specific sample'})


def make_controls(generator, style, n, rng, return_sources=False):
    """Afit-only controls, optionally with donor indices relative to generator fit.

    Memory donors are exact native rows; perturbation is 1e-4 in Afit-asinh
    units, retaining donor missingness. Independent columns record each donor.
    """
    info = generator.local.get(style)
    kinds = ('copy_memory', 'near_copy_memory', 'column_independent', 'mean_diagonal_noise')
    if info is None:
        bad = np.full((n, generator.z.shape[1]), np.nan)
        result = {k: bad.copy() for k in kinds}
        sources = {k: [[] for _ in range(n)] for k in kinds}
        return (result, sources) if return_sources else result
    source = info['z']
    rows = rng.integers(len(source), size=n)
    copied = source[rows]
    near = copied + 1e-4 * rng.normal(size=copied.shape)
    column_rows = rng.integers(len(source), size=(source.shape[1], n)).T
    independent = np.column_stack([source[column_rows[:, j], j] for j in range(source.shape[1])])
    mean_noise = source.mean(axis=0) + rng.normal(size=(n, source.shape[1])) * source.std(axis=0)
    result = {k: generator.transform.inverse(v) for k, v in
              [('near_copy_memory', near), ('column_independent', independent),
               ('mean_diagonal_noise', mean_noise)]}
    result['copy_memory'] = info['native'][rows].copy()
    result['near_copy_memory'][~np.isfinite(info['native'][rows])] = np.nan
    for j in range(source.shape[1]):
        missing = ~np.isfinite(info['native'][column_rows[:, j], j])
        result['column_independent'][missing, j] = np.nan
    for value in result.values():
        value[:, ~generator.transform.observed_] = np.nan
    fit_ids = info['fit_indices']
    sources = {'copy_memory': [[int(fit_ids[i])] for i in rows],
               'near_copy_memory': [[int(fit_ids[i])] for i in rows],
               'column_independent': fit_ids[column_rows].tolist(),
               'mean_diagonal_noise': [fit_ids.tolist() for _ in range(n)]}
    return (result, sources) if return_sources else result


class Gate:
    def __init__(self, protocol):
        _validate_protocol(protocol)
        self.protocol = protocol

    def _unknown_cases(self, style, x_acal, s_acal, control_gen, rng, reason):
        real = x_acal[s_acal == style]
        controls, sources = make_controls(control_gen, style, len(real), rng, return_sources=True)
        batches = [('acal_real_positive', real, 'positive')]
        batches += [(k, v, 'memory' if 'memory' in k else 'negative') for k, v in controls.items()]
        for kind, values, label in batches:
            for i, native in enumerate(values):
                self.calibration_native.append(native.copy())
                self.calibration_cases.append({'style': style, 'kind': kind, 'label': label,
                    'case': i, 'acal_index': int(np.flatnonzero(s_acal == style)[i]) if label == 'positive' else None,
                    'afit_source_indices': [] if label == 'positive' else sources[kind][i],
                    'finite': bool(np.isfinite(native).all()), 'residual': None, 'nearest': None,
                    'extrapolation': None, 'geometry': None, 'exact_copy': None,
                    'decision': 'unknown', 'status': reason})

    def fit(self, x_afit, s_afit, x_acal, s_acal):
        x_afit, x_acal = _matrix(x_afit), _matrix(x_acal)
        s_afit, s_acal = _labels(s_afit, len(x_afit)), _labels(s_acal, len(x_acal))
        if x_afit.shape[1] != x_acal.shape[1]:
            raise ValueError('Afit/Acal feature mismatch')
        self.n_fit, self.n_cal = len(x_afit), len(x_acal)
        self.models, self.calibration_cases, self.threshold_cases = {}, [], []
        self.calibration_native = []
        self.transform = LocalScale().fit(x_afit) if len(x_afit) >= 2 else None
        self.p = x_afit.shape[1]
        control_gen = Generator(CONFIGS[0], self.protocol).fit(x_afit, s_afit)
        if self.transform is None:
            for si, style in enumerate(sorted(set(s_afit) | set(s_acal))):
                self.models[style] = {'n_afit': int(np.sum(s_afit == style)),
                    'n_acal': int(np.sum(s_acal == style)), 'calibrated': False,
                    'reason': 'global_afit_n_lt_2', 'threshold_grid': []}
                self._unknown_cases(style, x_acal, s_acal, control_gen,
                                    np.random.default_rng(SEED + si), 'global_afit_n_lt_2')
            return self
        zfit = self.transform.transform(x_afit)
        zcal = self.transform.transform(x_acal)
        for style_index, style in enumerate(sorted(set(s_afit) | set(s_acal))):
            af = zfit[s_afit == style]
            finite_fit = np.isfinite(x_afit[s_afit == style]).all(axis=1)
            ac = zcal[s_acal == style]
            finite_cal = np.isfinite(x_acal[s_acal == style]).all(axis=1)
            model = {'n_afit': len(af), 'n_acal': len(ac), 'calibrated': False,
                     'reason': None, 'threshold_grid': []}
            self.models[style] = model
            if len(af) < 2 or len(ac) < 2:
                model['reason'] = 'afit_or_acal_n_lt_2'
                self._unknown_cases(style, x_acal, s_acal, control_gen,
                    np.random.default_rng(SEED + 7919 * (style_index + 1)), model['reason'])
                continue
            if not self.transform.observed_.all() or finite_fit.sum() < 2 or finite_cal.sum() < 2:
                model['reason'] = 'insufficient_finite_support'
                self._unknown_cases(style, x_acal, s_acal, control_gen,
                    np.random.default_rng(SEED + 7919 * (style_index + 1)), model['reason'])
                continue
            # Missing training rows may be imputed locally for generator math,
            # but do not count as complete geometric reference points.
            af = af[finite_fit]
            model['reference'] = af
            model['mean'] = af.mean(axis=0)
            centered = af - model['mean']
            model['basis'], model['factor_sd'], _ = _factor(centered, 8)
            model['coordinate_sd'] = np.maximum(np.std(af, axis=0), .1)
            self.models[style] = model
            positive = self._raw(ac[finite_cal], model)
            center = np.median(positive, axis=0)
            spread = np.quantile(positive, .75, axis=0) - np.quantile(positive, .25, axis=0)
            model['score_center'] = center
            model['score_scale'] = np.maximum(spread, 1e-8)
            controls, control_sources = make_controls(control_gen, style, len(ac),
                                     np.random.default_rng(SEED + 7919 * (style_index + 1)),
                                     return_sources=True)
            positives = np.max((positive - center) / model['score_scale'], axis=1)
            positive_copies = self._copy_distance(ac[finite_cal], model) <= 1e-8
            negative_scores, negative_copies = [], []
            all_cases = [('acal_real_positive', x_acal[s_acal == style], 'positive')]
            all_cases.extend((kind, value, 'memory' if 'memory' in kind else 'negative')
                             for kind, value in controls.items())
            for kind, native, label in all_cases:
                z = self.transform.transform(native)
                raw = self._raw(z, model)
                geometry = np.max((raw - center) / model['score_scale'], axis=1)
                finite = np.isfinite(native).all(axis=1)
                if label != 'positive':
                    negative_scores.extend(geometry[finite].tolist())
                    negative_copies.extend((self._copy_distance(z[finite], model) <= 1e-8).tolist())
                for i in range(len(native)):
                    sources = ([] if label == 'positive' else control_sources[kind][i])
                    acal_index = int(np.flatnonzero(s_acal == style)[i]) if label == 'positive' else None
                    self.calibration_native.append(native[i].copy())
                    self.calibration_cases.append({'style': style, 'kind': kind, 'label': label,
                        'case': i, 'acal_index': acal_index, 'afit_source_indices': sources,
                        'finite': bool(finite[i]), 'residual': raw[i, 0] if finite[i] else None,
                        'nearest': raw[i, 1] if finite[i] else None,
                        'extrapolation': raw[i, 2] if finite[i] else None,
                        'geometry': geometry[i] if finite[i] else None,
                        'exact_copy': (bool(self._copy_distance(z[i:i+1], model)[0] <= 1e-8)
                                       if finite[i] else None)})
            negative_scores = np.asarray(negative_scores)
            negative_copies = np.asarray(negative_copies, dtype=bool)
            if not len(negative_scores):
                model['reason'] = 'no_finite_negative_calibration'
                continue
            for q in QUANTILES:
                threshold = _upper_quantile(positives, q)
                tpr_geometry = float(np.mean(positives <= threshold))
                tnr_geometry = float(np.mean(negative_scores > threshold))
                tpr = float(np.mean((positives <= threshold) & ~positive_copies))
                tnr = float(np.mean((negative_scores > threshold) | negative_copies))
                row = {'style': style, 'quantile': q, 'threshold': threshold,
                       'positive_acceptance': tpr, 'negative_rejection': tnr,
                       'balanced_accuracy': .5 * (tpr + tnr),
                       'geometry_only_positive_acceptance': tpr_geometry,
                       'geometry_only_negative_rejection': tnr_geometry,
                       'geometry_only_balanced_accuracy': .5 * (tpr_geometry + tnr_geometry),
                       'selection_mechanism': 'geometry_AND_not_exact_copy'}
                model['threshold_grid'].append(row)
                self.threshold_cases.append(row)
            # Strictly greater update / max first-tie semantics is frozen.
            chosen = max(model['threshold_grid'], key=lambda v: v['balanced_accuracy'])
            model['threshold'], model['selected_quantile'] = chosen['threshold'], chosen['quantile']
            model['calibrated'] = True
            for row in model['threshold_grid']:
                row['selected'] = row is chosen
            for case in self.calibration_cases:
                if case['style'] == style:
                    case['decision'] = ('unknown' if not case['finite'] else
                        'accept' if case['geometry'] <= model['threshold'] and not case['exact_copy'] else 'reject')
                    case['status'] = 'calibrated' if case['finite'] else 'nonfinite_unknown'
        return self

    def _raw(self, z, model):
        centered = z - model['mean']
        basis = model['basis']
        projection = _mm(_mm(centered, basis.T), basis)
        residual = np.sqrt(np.mean((centered - projection) ** 2, axis=1))
        with _single_thread():
            nearest = np.min(cdist(z, model['reference']), axis=1) / np.sqrt(self.p)
        extrapolation = np.max(np.abs(centered) / model['coordinate_sd'], axis=1)
        return np.column_stack([residual, nearest, extrapolation])

    @staticmethod
    def _copy_distance(z, model):
        # L-infinity in common Afit robust-asinh standard units.
        return np.min(cdist(z, model['reference'], metric='chebyshev'), axis=1)

    def score(self, x, styles):
        x = _matrix(x)
        labels = _labels(styles, len(x))
        if x.shape[1] != self.p:
            raise ValueError('Feature count mismatch')
        result = {'geometry': np.full(len(x), np.nan),
                  'geometry_threshold': np.full(len(x), np.nan),
                  'geometry_only_pass': np.zeros(len(x), bool), 'exact_copy': np.zeros(len(x), bool),
                  'near_copy_distance': np.full(len(x), np.nan),
                  'finite': np.isfinite(x).all(axis=1), 'supported': np.zeros(len(x), bool),
                  'residual': np.full(len(x), np.nan), 'nearest': np.full(len(x), np.nan),
                  'extrapolation': np.full(len(x), np.nan)}
        if self.transform is None:
            return result
        z = self.transform.transform(x)
        for style in sorted(set(labels)):
            idx = np.flatnonzero(labels == style)
            model = self.models.get(style)
            if model is None or not model['calibrated']:
                continue
            valid = idx[result['finite'][idx]]
            if not len(valid):
                continue
            raw = self._raw(z[valid], model)
            distance = self._copy_distance(z[valid], model)
            result['geometry'][valid] = np.max((raw - model['score_center']) / model['score_scale'], axis=1)
            result['geometry_threshold'][valid] = model['threshold']
            result['geometry_only_pass'][valid] = result['geometry'][valid] <= model['threshold']
            result['near_copy_distance'][valid] = distance
            result['exact_copy'][valid] = distance <= 1e-8
            result['supported'][valid] = True
            for j, name in enumerate(('residual', 'nearest', 'extrapolation')):
                result[name][valid] = raw[:, j]
        return result

    def decide(self, x, styles):
        labels = _labels(styles, len(x))
        scores = self.score(x, labels)
        decision = np.full(len(labels), 'unknown', dtype=object)
        for style in sorted(set(labels)):
            idx = np.flatnonzero((labels == style) & scores['finite'] & scores['supported'] &
                                 np.isfinite(scores['geometry']))
            if not len(idx):
                continue
            model = self.models[style]
            passed = (scores['geometry'][idx] <= model['threshold']) & ~scores['exact_copy'][idx]
            decision[idx] = np.where(passed, 'accept', 'reject')
        return decision

    def audit(self):
        styles = {}
        keys = ('n_afit', 'n_acal', 'calibrated', 'reason', 'threshold_grid',
                'threshold', 'selected_quantile', 'score_center', 'score_scale')
        for style, model in self.models.items():
            styles[style] = {k: model[k] for k in keys if k in model}
            if model.get('calibrated'):
                styles[style].update({k: model[k] for k in
                    ('mean', 'basis', 'coordinate_sd', 'reference')})
        return _json({'fit_rows': self.n_fit, 'calibration_rows': self.n_cal,
                      'scale': self.transform.audit() if self.transform else None,
                      'quantile_grid': QUANTILES, 'selection': 'joint_gate_balanced_accuracy_first_tie',
                      'selection_mechanism': 'geometry_AND_not_exact_copy; geometry-only grid also saved',
                      'normalization': 'Acal real score median/IQR only',
                      'negative_source': 'Afit only; column/diagonal/copy/near-copy geometry',
                      'anti_copy': {'eps': 1e-8, 'metric': 'Linf_Afit_asinh_units',
                                    'separate_mechanism': True,
                                    'not_authenticity_certification': True},
                      'styles': styles})


def fit_gate(x_afit, s_afit, x_acal, s_acal, protocol):
    return Gate(protocol).fit(x_afit, s_afit, x_acal, s_acal)


def sample_reference(indices, m, rng):
    """Without replacement, never top up from Acal/C or replicate scarce B rows."""
    indices = np.asarray(indices, dtype=int)
    drawn = rng.choice(indices, size=min(len(indices), m), replace=False)
    return drawn, {'available': len(indices), 'requested': m, 'drawn': len(drawn),
                   'replace': False, 'sample_count_matched': len(drawn) == m}


def distribution_metrics(candidate, reference):
    """Biased empirical energy distance: 2 E||X-Y||-E||X-X'||-E||Y-Y'||.

    Matching counts is mandatory for this comparison. Distances are evaluated
    on a separately fitted Afit scale by run(); this helper just consumes the
    supplied coordinates. No generated point is counted as an experiment.
    """
    candidate, reference = _matrix(candidate), _matrix(reference)
    n, m = len(candidate), len(reference)
    result = {'n_candidate': n, 'n_reference': m, 'sample_count_matched': n == m,
              'energy_distance': None, 'mean_marginal_ks': None,
              'mean_absolute_mean_difference': None, 'mean_absolute_sd_difference': None,
              'spearman_mae': None, 'spearman_pairs': 0,
              'structure_status': 'n_lt_3_unknown' if min(n, m) < 3 else 'pending',
              'status': 'ok',
              'energy_estimator': 'biased_V_statistic_including_self_distances'}
    if candidate.shape[1] != reference.shape[1]:
        raise ValueError('Metric feature dimension mismatch')
    if n != m:
        result['status'] = 'sample_count_mismatch'
        result['structure_status'] = 'sample_count_mismatch_unknown'
        return result
    if n == 0:
        result['status'] = 'empty'
        result['structure_status'] = 'empty_unknown'
        return result
    if not np.isfinite(candidate).all() or not np.isfinite(reference).all():
        result['status'] = 'nonfinite_unknown'
        result['structure_status'] = 'nonfinite_unknown'
        return result
    cross = cdist(candidate, reference).mean()
    within_x = 2 * pdist(candidate).sum() / (n * n)
    within_y = 2 * pdist(reference).sum() / (m * m)
    result['energy_distance'] = float(max(0., 2 * cross - within_x - within_y))
    result['mean_marginal_ks'] = float(np.mean([ks_2samp(candidate[:, j], reference[:, j]).statistic
                                               for j in range(candidate.shape[1])]))
    result['mean_absolute_mean_difference'] = float(np.mean(np.abs(candidate.mean(0) - reference.mean(0))))
    if n >= 2:
        result['mean_absolute_sd_difference'] = float(np.mean(np.abs(candidate.std(0, ddof=1) - reference.std(0, ddof=1))))
    if n >= 3 and candidate.shape[1] >= 2:
        ranks_a = np.column_stack([rankdata(candidate[:, j]) for j in range(candidate.shape[1])])
        ranks_b = np.column_stack([rankdata(reference[:, j]) for j in range(reference.shape[1])])
        variable = (ranks_a.std(0) > 0) & (ranks_b.std(0) > 0)
        if variable.sum() >= 2:
            a, b = np.corrcoef(ranks_a[:, variable], rowvar=False), np.corrcoef(ranks_b[:, variable], rowvar=False)
            upper = np.triu_indices(int(variable.sum()), k=1)
            result['spearman_mae'] = float(np.mean(np.abs(a[upper] - b[upper])))
            result['spearman_pairs'] = len(upper[0])
            result['structure_status'] = 'ok'
        else:
            result['structure_status'] = 'insufficient_nonconstant_feature_pairs_unknown'
    elif n >= 3:
        result['structure_status'] = 'feature_count_lt_2_unknown'
    return result


class StyleRecognizer:
    """Independent nearest centroid; *all* scale/imputation fitting is B-only."""
    def fit(self, x, styles):
        x = _matrix(x)
        styles = _labels(styles, len(x))
        self.p = x.shape[1]
        self.labels = sorted(set(styles))
        self.transform = LocalScale().fit(x) if len(x) >= 2 else None
        if self.transform is not None:
            z = self.transform.transform(x)
            self.centroids = np.vstack([z[styles == s].mean(0) for s in self.labels])
        return self

    def evaluate(self, x, target_style):
        x = _matrix(x)
        result = {'accuracy': None, 'coverage': 0., 'n': len(x), 'n_known': 0, 'status': 'ok'}
        if target_style not in self.labels:
            result['status'] = 'target_style_absent_in_B'
            return result
        if self.transform is None or not self.transform.observed_.all():
            result['status'] = 'unsupported_B_scale'
            return result
        valid = np.isfinite(x).all(axis=1)
        if valid.any():
            predictions = np.asarray(self.labels)[cdist(self.transform.transform(x[valid]), self.centroids).argmin(axis=1)]
            result['accuracy'] = float(np.mean(predictions == target_style))
            result['n_known'] = int(valid.sum())
            result['coverage'] = float(valid.mean())
        else:
            result['status'] = 'nonfinite_or_empty_unknown'
        return result

    def audit(self):
        return {'styles': self.labels, 'scale_source': 'B_only',
                'scale': self.transform.audit() if self.transform else None}


def validate_roles(roles, n):
    for role in roles:
        all_indices = []
        for name in ROLE_NAMES:
            idx = np.asarray(role[name], dtype=int)
            if idx.ndim != 1 or np.any(idx < 0) or np.any(idx >= n):
                raise ValueError('Invalid generation role indices')
            all_indices.extend(idx.tolist())
        if len(all_indices) != len(set(all_indices)):
            raise ValueError('Generation roles must be pairwise disjoint')
        if set(all_indices) != set(range(n)):
            raise ValueError('Generation roles must exhaust global data rows')


def _build_roles(data, protocol):
    from unified_common import build_generation_roles
    return build_generation_roles(data, protocol)


def _get(data, name):
    return data[name] if isinstance(data, dict) else getattr(data, name)


def _write_csv(path, rows):
    from unified_common import save_csv
    empty_columns = {
        'roles.csv': ['split', 'role', 'global_row', 'beer', 'style'],
        'gate_calibration_cases.csv': ['split', 'style', 'kind', 'label', 'case', 'sample_row', 'decision', 'status'],
        'gate_threshold_grid.csv': ['split', 'style', 'quantile', 'threshold', 'balanced_accuracy', 'selected'],
        'gate_test_scores.csv': ['split', 'style', 'kind', 'config', 'batch_row', 'sample_row', 'decision'],
        'control_provenance.csv': ['split', 'style', 'kind', 'batch_row', 'afit_source_global_rows', 'afit_source_beer'],
        'sample_index.csv': ['sample_row', 'split', 'style', 'kind', 'config', 'batch_row', 'source_beer', 'evidence'],
    }
    if not rows:
        rows = pd.DataFrame(columns=empty_columns.get(Path(path).name, ['status']))
    save_csv(path, rows)


def _rate_rows(split, style, kind, config, decisions, scores):
    n = len(decisions)
    known = int(np.sum(decisions != 'unknown'))
    accepted = int(np.sum(decisions == 'accept'))
    rejected = int(np.sum(decisions == 'reject'))
    positive = kind == 'c_real_positive'
    negative = kind in ('column_independent', 'mean_diagonal_noise')
    memory = kind in ('copy_memory', 'near_copy_memory')
    return {'split': split, 'style': style, 'kind': kind, 'config': config,
            'status': 'no_C_rows_unknown' if n == 0 else 'evaluated_with_unknowns_retained',
            'geometry_only_accepted': int(np.sum(scores['geometry_only_pass'])),
            'geometry_only_acceptance_known': float(np.sum(scores['geometry_only_pass']) / known) if known else None,
            'anti_copy_rejections': int(np.sum(scores['exact_copy'] & scores['supported'])),
            'anti_copy_is_authenticity_certificate': False,
            'n': n, 'n_known': known, 'accepted': accepted, 'rejected': rejected,
            'unknown': n - known, 'unknown_rate': (n - known) / n if n else None,
            'coverage': known / n if n else None,
            'acceptance': accepted / n if n else None,
            'acceptance_known': accepted / known if known else None,
            'FRR_known': rejected / known if positive and known else None,
            'FAR_known': accepted / known if (negative or memory) and known else None,
            'FAR_all': accepted / n if (negative or memory) and n else None,
            'FRR_all': rejected / n if positive and n else None,
            'interpretation': ('measurement_positive_not_external_data' if positive else
                               'memory_control_not_authenticity_validation' if memory else
                               'synthetic_negative' if negative else 'generated_not_ground_truth')}


def _aggregate_rates(rows):
    result = []
    frame = pd.DataFrame(rows)
    if frame.empty:
        return result
    columns = ('coverage', 'unknown_rate', 'acceptance', 'acceptance_known',
               'geometry_only_acceptance_known', 'FAR_known', 'FRR_known', 'FAR_all', 'FRR_all')
    for key, group in frame.groupby(['style', 'kind', 'config'], dropna=False, sort=True):
        row = dict(zip(('style', 'kind', 'config'), key))
        row.update({'split_count': len(group), 'unit': 'split_style_batch',
                    'independent_replicates': False, 'row_weighted_inference': False})
        for name in columns:
            values = pd.to_numeric(group[name], errors='coerce').dropna()
            row[name + '_split_mean'] = float(values.mean()) if len(values) else None
            row[name + '_split_min'] = float(values.min()) if len(values) else None
            row[name + '_split_max'] = float(values.max()) if len(values) else None
        result.append(row)
    return result


def _aggregate_metrics(rows):
    result = []
    frame = pd.DataFrame(rows)
    if frame.empty:
        return result
    names = ('energy_distance', 'mean_marginal_ks', 'mean_absolute_mean_difference',
             'mean_absolute_sd_difference', 'spearman_mae', 'recognizer_accuracy')
    for key, group in frame.groupby(['style', 'config', 'kind'], sort=True, dropna=False):
        row = dict(zip(('style', 'config', 'kind'), key))
        row.update({'split_count': len(group), 'independent_replicates': False,
                    'unit': 'split_style_batch', 'selection_on_C': False})
        for name in names:
            values = pd.to_numeric(group[name], errors='coerce').dropna()
            row[name + '_split_mean'] = float(values.mean()) if len(values) else None
            row[name + '_known_splits'] = len(values)
        result.append(row)
    return result


def run(data, protocol, out):
    """Fit frozen Q3 protocol and save complete artifacts. Never accesses data.y.

    `out` is the Q3 artifact directory (created if absent). Return JSON-safe
    summary. Descriptive full-data refits are explicitly separate, not evidence.
    """
    from unified_common import prepare_output, save_json, source_hashes
    _validate_protocol(protocol)
    out = prepare_output(out)
    x = _matrix(_get(data, 'x'))
    styles = _labels(_get(data, 'styles'), len(x))
    beer = np.asarray(_get(data, 'beer'))
    if beer.shape != (len(x),):
        raise ValueError('beer IDs must align with rows')
    features = list(map(str, _get(data, 'features')))
    if len(features) != x.shape[1]:
        raise ValueError('features must align with native sample columns')
    roles = list(_build_roles(data, protocol))
    validate_roles(roles, len(x))
    role_rows, calibration, grids, tests, rates, metrics = [], [], [], [], [], []
    support, control_provenance = [], []
    audits, sample_blocks, sample_index = [], [], []
    offset = 0

    def save_samples(values, split, style, kind, config, source_beer=None, evidence='heldout'):
        nonlocal offset
        start = offset
        sample_blocks.append(values)
        for j in range(len(values)):
            sample_index.append({'sample_row': offset + j, 'split': split, 'style': style,
                'kind': kind, 'config': config, 'batch_row': j,
                'source_beer': None if source_beer is None else source_beer[j],
                'evidence': evidence, 'seed': SEED, 'attempt': 1, 'selected_best_batch': False})
        offset += len(values)
        return start

    for role in roles:
        split = int(role['split'])
        ids = {k: np.asarray(role[k], dtype=int) for k in ROLE_NAMES}
        for name, rows in ids.items():
            for i in rows:
                role_rows.append({'split': split, 'role': name, 'global_row': int(i),
                                  'beer': beer[i], 'style': styles[i]})
        gate = fit_gate(x[ids['afit']], styles[ids['afit']], x[ids['acal']], styles[ids['acal']], protocol)
        for native, case in zip(gate.calibration_native, gate.calibration_cases):
            row = dict(case, split=split, sample_row=offset)
            acal_index = row.pop('acal_index')
            donors = np.asarray(row.pop('afit_source_indices'), dtype=int)
            row['beer'] = beer[ids['acal'][acal_index]] if acal_index is not None else None
            row['afit_source_global_rows'] = json.dumps(ids['afit'][donors].tolist())
            row['afit_source_beer'] = json.dumps(_json(beer[ids['afit'][donors]]))
            calibration.append(row)
            save_samples(native[None], split, case['style'], case['kind'], 'gate_calibration',
                         [row['beer']], evidence='Acal_positive_or_Afit_control_calibration_not_external')
        grids.extend(dict(row, split=split) for row in gate.threshold_cases)
        recognizer = StyleRecognizer().fit(x[ids['b']], styles[ids['b']])
        generators = {config: Generator(config, protocol).fit(x[ids['afit']], styles[ids['afit']])
                      for config in CONFIGS}
        audits.append({'split': split, 'gate': gate.audit(), 'recognizer': recognizer.audit(),
                       'generators': {k: g.audit() for k, g in generators.items()}})
        for style_index, style in enumerate(sorted(set(styles))):
            cids = ids['c'][styles[ids['c']] == style]
            bids = ids['b'][styles[ids['b']] == style]
            m = len(cids)
            rng = np.random.default_rng(SEED + 1000 * split + 37 * style_index)
            reference_ids, reference_audit = sample_reference(bids, m, rng)
            real_c = x[cids]
            real_b = x[reference_ids]
            c_sample_start = save_samples(real_c, split, style, 'c_real_positive', 'real', beer[cids])
            save_samples(real_b, split, style, 'b_real_reference', 'real', beer[reference_ids])
            c_recognition = recognizer.evaluate(real_c, style)
            support.append({'split': split, 'style': style,
                'C_recognizer_accuracy': c_recognition['accuracy'],
                'C_recognizer_coverage': c_recognition['coverage'],
                'C_recognizer_status': c_recognition['status'],
                **{f'n_{k}': int(np.sum(styles[v] == style)) for k, v in ids.items()},
                'gate_calibrated': gate.models.get(style, {}).get('calibrated', False),
                'gate_status': gate.models.get(style, {}).get('reason') or
                    ('calibrated' if gate.models.get(style, {}).get('calibrated', False) else 'no_style_fit_support'),
                'C_status': 'no_C_rows_unknown' if m == 0 else 'n_lt_3_structure_unknown' if m < 3 else 'available',
                'B_available': len(bids), 'B_drawn': len(reference_ids),
                'B_count_matched': reference_audit['sample_count_matched']})
            controls, donor_sources = make_controls(generators[CONFIGS[0]], style, m, rng,
                                                    return_sources=True)
            for kind, sources in donor_sources.items():
                for j, donors in enumerate(sources):
                    donors = np.asarray(donors, dtype=int)
                    control_provenance.append({'split': split, 'style': style, 'kind': kind,
                        'batch_row': j, 'afit_source_global_rows': json.dumps(ids['afit'][donors].tolist()),
                        'afit_source_beer': json.dumps(_json(beer[ids['afit'][donors]])),
                        'column_order': 'features order' if kind == 'column_independent' else 'not_columnwise'})
            batches = [('c_real_positive', 'real', real_c), *[(k, 'control', v) for k, v in controls.items()]]
            for config_index, config in enumerate(CONFIGS):
                values = generators[config].sample(style, m, np.random.default_rng(
                    SEED + 100000 * split + 1000 * style_index + 13 * config_index))
                batches.append(('generated', config, values))
            for kind, config, values in batches:
                if kind != 'c_real_positive':
                    sample_start = save_samples(values, split, style, kind, config)
                else:
                    sample_start = c_sample_start
                score = gate.score(values, [style] * len(values))
                decisions = gate.decide(values, [style] * len(values))
                rates.append(_rate_rows(split, style, kind, config, decisions, score))
                for j, decision in enumerate(decisions):
                    tests.append({'split': split, 'style': style, 'kind': kind, 'config': config,
                        'batch_row': j, 'sample_row': sample_start + j,
                        'beer': beer[cids[j]] if kind == 'c_real_positive' else None,
                        'decision': decision, **{key: value[j] for key, value in score.items()},
                        'memory_control': 'memory' in kind,
                        'geometric_authenticity_certificate': False})
                # Gate scores never replace structural/marginal external evaluation.
                if kind == 'c_real_positive':
                    continue
                metric = _external_metrics(gate, values, real_c, recognizer, style)
                metrics.append(dict(metric, split=split, style=style, kind=kind, config=config,
                                    reference_source='C', reference_available=m,
                                    reference_drawn=m, sample_count_requested=m))
            reference_metric = _external_metrics(gate, real_b, real_c, recognizer, style)
            metrics.append(dict(reference_metric, split=split, style=style,
                                kind='b_real_reference', config='real', reference_source='C',
                                reference_available=reference_audit['available'],
                                reference_drawn=reference_audit['drawn'], sample_count_requested=m))

    # Full-data descriptive generation is not inserted into held-out metric/rate tables.
    descriptive_audits = []
    if len(x):
        for ci, config in enumerate(CONFIGS):
            generator = Generator(config, protocol).fit(x, styles)
            descriptive_audits.append(generator.audit())
            for si, style in enumerate(('Tripel', 'Kriek', 'Lambic')):
                values = generator.sample(style, 200, np.random.default_rng(SEED + 9000000 + 100 * ci + si))
                save_samples(values, -1, style, 'full_data_descriptive', config,
                             evidence='descriptive_full_data_refit_not_heldout_evidence')
    aggregate_rates = _aggregate_rates(rates)
    aggregate_metrics = _aggregate_metrics(metrics)
    tables = {'roles.csv': role_rows, 'style_support.csv': support,
              'control_provenance.csv': control_provenance, 'gate_calibration_cases.csv': calibration,
              'gate_threshold_grid.csv': grids, 'gate_test_scores.csv': tests,
              'style_split_rates.csv': rates, 'distribution_metrics.csv': metrics,
              'aggregate_rates.csv': aggregate_rates, 'aggregate_metrics.csv': aggregate_metrics,
              'sample_index.csv': sample_index}
    for filename, rows in tables.items():
        _write_csv(out / filename, rows)
    np.savez_compressed(out / 'samples_native.npz',
                        x=np.vstack(sample_blocks) if sample_blocks else np.empty((0, x.shape[1])),
                        features=np.asarray(features, dtype=str))
    audit = {'seed': SEED, 'splits': audits, 'descriptive_full_data_refits': descriptive_audits,
             'protocol_q3': protocol.get('q3', {}), 'source_hashes': source_hashes(),
             'role_algorithm': 'common.build_generation_roles; disjoint and exhaustive validation',
             'repeated_splits_are_independent': False, 'generated_rows_are_experimental_n': False}
    save_json(out / 'audit.json', _json(audit))
    summary = {'seed': SEED, 'uses_y': False, 'n_rows': len(x), 'n_features': x.shape[1],
               'n_splits': len(roles), 'configs': list(CONFIGS), 'K': 1,
               'raw_rate_batches': len(rates), 'raw_metric_batches': len(metrics),
               'style_split_support': support,
               'aggregate_rates': aggregate_rates, 'aggregate_metrics': aggregate_metrics,
               'artifacts': [*tables, 'samples_native.npz', 'audit.json', 'summary.json'],
               'evidence_limits': [
                   'Repeated nine splits are dependent reuse of the same original beers; no iid split CI.',
                   'Generated rows are not independent experimental replication.',
                   'C is a held-out measurement positive, not newly collected external data.',
                   'Memory controls measure memorization; exact-copy rejection does not certify authenticity.',
                   'All three fixed configurations reported; no model or threshold selection on B/C.',
                   'Structural/marginal/geometric results are separate, not a chemical certificate.',
                   'Full-data 3-style 200/config generation is descriptive only.',
                   'Unavailable/missing/nonfinite/uncalibrated evidence remains unknown.']}
    summary = _json(summary)
    save_json(out / 'summary.json', summary)
    return summary


def _external_metrics(gate, candidate, real_c, recognizer, style):
    # Preserve native missingness instead of silently making imputed evidence.
    scale_supported = gate.transform is not None and gate.transform.observed_.all()
    if scale_supported and np.isfinite(candidate).all() and np.isfinite(real_c).all():
        candidate_z, c_z = gate.transform.transform(candidate), gate.transform.transform(real_c)
    elif scale_supported:
        candidate_z, c_z = candidate, real_c  # nonfinite => unknown, never imputed evidence
    else:
        candidate_z = np.full(candidate.shape, np.nan)
        c_z = np.full(real_c.shape, np.nan)
    result = distribution_metrics(candidate_z, c_z)
    if not scale_supported:
        result['status'] = 'unsupported_Afit_scale_unknown'
    recognition = recognizer.evaluate(candidate, style)
    result.update({'metric_scale': 'Afit_robust_asinh',
                   'recognizer_accuracy': recognition['accuracy'],
                   'recognizer_coverage': recognition['coverage'],
                   'recognizer_status': recognition['status']})
    return result
