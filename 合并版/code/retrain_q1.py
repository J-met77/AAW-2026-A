#!/usr/bin/env python3
"""Frozen Q1 retraining. No historical scientific result is read by this module.

The only model inputs are supplied x/y/styles and the frozen protocol. All fitted
transforms are local to the fitting role. Outer test labels are used only after
selection; calibration labels are used only for absolute-residual quantiles.
"""
import os
for _thread_var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                    'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_thread_var] = '1'

import argparse
import math
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from scipy.linalg import solve
from scipy.linalg.blas import dgemm
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.model_selection import KFold
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from retrain_common import (load_dataset, load_protocol, build_outer_roles,
                            save_json, save_csv, sha256, check_output_dir)


CANDIDATE_IDS = ('Mean', 'Ridge_a1', 'Ridge_a10', 'Ridge_a100',
                 'JointET_leaf3', 'JointET_leaf8', 'IndividualET_leaf3')


def finite(value, name):
    a = np.asarray(value, dtype=float)
    if not np.isfinite(a).all():
        raise ValueError('%s contains non-finite values' % name)
    return a


def target_scales(train_y, floor=1e-12):
    """Population SD for metrics, NOT StandardScaler's constant-column scale=1."""
    y = finite(train_y, 'training responses')
    if y.ndim != 2 or len(y) < 2 or not np.isfinite(floor) or floor <= 0:
        raise ValueError('Need a response matrix, >=2 fitting rows and positive SD floor')
    sd = finite(np.std(y, axis=0, ddof=0), 'training population SD')
    return np.maximum(sd, floor)


def macro_nrmse(truth, prediction, train_y, floor=1e-12):
    y = finite(truth, 'truth')
    p = finite(prediction, 'prediction')
    if y.shape != p.shape or y.ndim != 2 or len(y) == 0:
        raise ValueError('Prediction/truth shapes must be equal nonempty matrices')
    score = np.mean(np.sqrt(np.mean(np.square(y-p), axis=0)) /
                    target_scales(train_y, floor))
    return float(finite(score, 'macro NRMSE'))


def conformal_quantile(absolute_residuals, alpha):
    """Exact finite-sample order statistic; no interpolated quantile/clamping."""
    r = finite(absolute_residuals, 'calibration residuals')
    if r.ndim != 2 or len(r) == 0 or np.any(r < 0) or not 0 < alpha < 1:
        raise ValueError('Need nonnegative calibration residual matrix and 0<alpha<1')
    k = int(math.ceil((len(r)+1)*(1-alpha)))
    if k > len(r):
        raise ValueError('Calibration too small for finite conformal order statistic')
    return np.sort(r, axis=0)[k-1]


def _array_x(x):
    a = np.asarray(x, dtype=float)
    if a.ndim != 2 or np.isinf(a).any():
        raise ValueError('Predictors must be numeric matrix without infinity; NaN is imputable')
    return a


def _warn_call(operation, log, context, function, *args, **kwargs):
    """Capture warnings per operation for the audit AND re-emit them, never globally ignore."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        result = function(*args, **kwargs)
    for item in caught:
        log.append(dict(context, operation=operation, category=item.category.__name__,
                        message=str(item.message)))
        warnings.warn_explicit(str(item.message), item.category,
                               filename=item.filename, lineno=item.lineno)
    return result


class FoldModel:
    """Role-local median+indicator/X scaler/Y scaler and deterministic estimator.

    Ridge uses SciPy BLAS rather than NumPy/Accelerate matrix multiplication.
    Entirely missing fitting features are retained with a zero fill and indicator.
    StyleMean is diagnostic only and uses fitting-only style/global response means.
    """
    def __init__(self, spec, protocol, warning_log=None, context=None):
        self.spec = dict(spec)
        self.protocol = protocol
        self.warning_log = warning_log if warning_log is not None else []
        self.context = dict(context or {}, model=self.spec['id'])

    def fit(self, x, y, styles):
        with threadpool_limits(limits=1):
            return _warn_call('fit', self.warning_log, self.context,
                              self._fit, x, y, styles)

    def _fit(self, x, y, styles):
        x = _array_x(x)
        y = finite(y, 'fit responses')
        styles = np.asarray(styles, dtype=str)
        if y.ndim != 2 or len(y) != len(x) or len(styles) != len(x) or len(x) < 2:
            raise ValueError('Invalid fit role shapes')
        self.n_targets = y.shape[1]
        self.n_features = x.shape[1]
        self.n_train = len(x)
        self.imputer = SimpleImputer(strategy='median', add_indicator=True,
                                     keep_empty_features=True)
        filled = finite(self.imputer.fit_transform(x), 'imputed fitting predictors')
        self.x_scaler = StandardScaler()
        z = finite(self.x_scaler.fit_transform(filled), 'scaled fitting predictors')
        self.target_scaler = StandardScaler()
        t = finite(self.target_scaler.fit_transform(y), 'scaled fitting responses')
        self.metric_sd = target_scales(y, self.protocol['q1']['target_sd_floor'])
        self.global_mean = y.mean(axis=0)
        self.style_means = {s: y[styles == s].mean(axis=0) for s in np.unique(styles)}
        name = self.spec['id']
        if name in ('Mean', 'StyleMean'):
            self.estimator = None
        elif name.startswith('Ridge_'):
            alpha = float(self.spec['alpha'])
            if not np.isfinite(alpha) or alpha <= 0:
                raise ValueError('Ridge alpha must be positive')
            # Center after StandardScaler to match an intercept-bearing Ridge.
            self.z_mean = z.mean(axis=0)
            self.t_mean = t.mean(axis=0)
            zc, tc = z-self.z_mean, t-self.t_mean
            if zc.shape[1] > len(zc):
                gram = dgemm(1., zc, zc, trans_b=True)
                gram.flat[::len(gram)+1] += alpha
                dual = solve(gram, tc, assume_a='pos', check_finite=True)
                self.coefficients = dgemm(1., zc, dual, trans_a=True)
            else:
                gram = dgemm(1., zc, zc, trans_a=True)
                gram.flat[::len(gram)+1] += alpha
                rhs = dgemm(1., zc, tc, trans_a=True)
                self.coefficients = solve(gram, rhs, assume_a='pos', check_finite=True)
            finite(self.coefficients, 'Ridge coefficients')
        elif name.startswith(('JointET_', 'IndividualET_')):
            params = dict(self.protocol['q1']['forest'])
            if params.get('n_jobs') != 1:
                raise ValueError('Frozen protocol requires single-threaded forests')
            params['min_samples_leaf'] = int(self.spec['leaf'])
            if name.startswith('JointET_'):
                self.estimator = ExtraTreesRegressor(**params).fit(z, t)
            else:
                self.estimator = [ExtraTreesRegressor(**params).fit(z, t[:, j])
                                  for j in range(y.shape[1])]
        else:
            raise ValueError('Unknown model: '+name)
        return self

    def predict(self, x, styles):
        with threadpool_limits(limits=1):
            p = _warn_call('predict', self.warning_log, self.context,
                           self._predict, x, styles)
        return finite(p, 'model predictions')

    def _predict(self, x, styles):
        x = _array_x(x)
        if x.shape[1] != self.n_features or len(styles) != len(x):
            raise ValueError('Prediction feature/style shape differs from fitted contract')
        name = self.spec['id']
        if name == 'Mean':
            return np.tile(self.global_mean, (len(x), 1))
        if name == 'StyleMean':
            return np.asarray([self.style_means.get(str(s), self.global_mean) for s in styles])
        z = finite(self.x_scaler.transform(self.imputer.transform(x)), 'scaled prediction X')
        if name.startswith('Ridge_'):
            p = dgemm(1., z-self.z_mean, self.coefficients)+self.t_mean
        elif isinstance(self.estimator, list):
            p = np.column_stack([model.predict(z) for model in self.estimator])
        else:
            p = np.asarray(self.estimator.predict(z)).reshape(len(z), self.n_targets)
        return self.target_scaler.inverse_transform(p)

    def audit(self):
        record = {'spec': self.spec, 'n_train': self.n_train,
                  'imputer_median': self.imputer.statistics_.tolist(),
                  'missing_indicator_indices': self.imputer.indicator_.features_.tolist(),
                  'x_mean': self.x_scaler.mean_.tolist(), 'x_scale': self.x_scaler.scale_.tolist(),
                  'target_mean': self.target_scaler.mean_.tolist(),
                  'target_scaler_scale': self.target_scaler.scale_.tolist(),
                  'metric_training_sd_floored': self.metric_sd.tolist(),
                  'global_mean': self.global_mean.tolist(),
                  'style_means': {key: value.tolist() for key, value in self.style_means.items()}}
        if self.spec['id'].startswith('Ridge_'):
            record['ridge_coefficients'] = self.coefficients.tolist()
        return record


def _sliced(data, indices):
    i = np.asarray(indices, dtype=int)
    x = data['x'].iloc[i] if hasattr(data['x'], 'iloc') else np.asarray(data['x'])[i]
    return x, np.asarray(data['y'])[i], np.asarray(data['styles'])[i]


def _role_rows(data, indices, **metadata):
    return [dict(metadata, row=int(i), beer=int(data['beer'][i])) for i in indices]


def inner_select(data, indices, protocol, context, fold, warning_log=None):
    """Only indices can reach fit/validation; held-out labels cannot affect selection."""
    indices = np.asarray(indices, dtype=int)
    roles = protocol['roles']
    seed = int(roles['outer_seed'] + roles['inner_seed_offset'] + fold +
               (100000 if context == 'proper' else 0))
    splitter = KFold(n_splits=int(roles['inner_folds']), shuffle=True, random_state=seed)
    specs = protocol['q1']['selection_candidates']
    if any(spec['id'] not in CANDIDATE_IDS for spec in specs):
        raise ValueError('Diagnostic/unknown model cannot enter selector')
    if len({spec['id'] for spec in specs}) != len(specs) or not specs:
        raise ValueError('Candidate identifiers must be nonempty and unique')
    tuning, role_rows = [], []
    scores = {spec['id']: [] for spec in specs}
    for inner_fold, (train_local, val_local) in enumerate(splitter.split(indices)):
        tr, va = indices[train_local], indices[val_local]
        meta = {'context': context, 'fold': int(fold), 'inner_fold': inner_fold, 'seed': seed}
        role_rows.extend(_role_rows(data, tr, role='inner_train', **meta))
        role_rows.extend(_role_rows(data, va, role='inner_validation', **meta))
        xtr, ytr, str_ = _sliced(data, tr)
        xva, yva, sva = _sliced(data, va)
        sd = target_scales(ytr, protocol['q1']['target_sd_floor'])
        for spec in specs:
            model = FoldModel(spec, protocol, warning_log, meta).fit(xtr, ytr, str_)
            prediction = model.predict(xva, sva)
            rmse = np.sqrt(np.mean(np.square(yva-prediction), axis=0))
            score = macro_nrmse(yva, prediction, ytr, protocol['q1']['target_sd_floor'])
            scores[spec['id']].append(score)
            for j, target in enumerate(data['targets']):
                tuning.append(dict(meta, model=spec['id'], target=str(target),
                                   n_train=len(tr), n_validation=len(va),
                                   training_sd=float(sd[j]), rmse=float(rmse[j]),
                                   nrmse=float(rmse[j]/sd[j]), inner_macro_nrmse=score))
    means = {name: float(np.mean(values)) for name, values in scores.items()}
    tolerance = float(protocol['q1']['tie_tolerance'])
    minimum = min(means.values())
    # Resolve against the GLOBAL minimum, avoiding chained pairwise near-ties.
    selected = next(spec['id'] for spec in specs if means[spec['id']] <= minimum+tolerance)
    return {'selected': selected, 'scores': means, 'tuning': tuning,
            'roles': role_rows, 'seed': seed}


def validate_roles(roles, n):
    """Check exhaustive outer OOF and proper/cal train partition before any fitting."""
    if len(roles) != 5 or len({int(r['fold']) for r in roles}) != 5:
        raise ValueError('Exactly five uniquely identified outer folds are required')
    universe = set(range(n))
    test_count = np.zeros(n, dtype=int)
    for r in roles:
        sets = {}
        for role in ('train', 'test', 'proper', 'cal'):
            a = np.asarray(r[role])
            if a.ndim != 1 or not np.issubdtype(a.dtype, np.integer):
                raise ValueError('Role indices must be integer vectors')
            sets[role] = set(a.tolist())
            if len(sets[role]) != len(a) or not sets[role] or not sets[role] <= universe:
                raise ValueError('Role contains duplicated, empty or invalid indices')
        if sets['train'] & sets['test'] or sets['train'] | sets['test'] != universe:
            raise ValueError('Outer train/test must be a disjoint complete partition')
        if sets['proper'] & sets['cal'] or sets['proper'] | sets['cal'] != sets['train']:
            raise ValueError('Proper/cal must be a disjoint complete outer-train partition')
        test_count[np.asarray(r['test'])] += 1
    if not np.all(test_count == 1):
        raise ValueError('Each row must occur exactly once in outer test')


def _prediction_rows(data, indices, prediction, training_sd=None, **metadata):
    truth = finite(np.asarray(data['y'])[indices], 'output truth')
    p = finite(prediction, 'output prediction')
    for k, i in enumerate(indices):
        for j, target in enumerate(data['targets']):
            record = dict(metadata, row=int(i), beer=int(data['beer'][i]),
                          style=str(data['styles'][i]), target=str(target),
                          observed=float(truth[k, j]), predicted=float(p[k, j]),
                          residual=float(truth[k, j]-p[k, j]))
            if training_sd is not None:
                record['training_sd'] = float(training_sd[j])
            yield record


def _metric_rows(data, indices, prediction, train_y, fold, name, floor):
    truth = finite(np.asarray(data['y'])[indices], 'metric truth')
    styles = np.asarray(data['styles'])[indices]
    sd = target_scales(train_y, floor)
    target_rows, style_rows = [], []
    for style in [None]+list(np.unique(styles)):
        mask = np.ones(len(indices), dtype=bool) if style is None else styles == style
        residual = truth[mask]-prediction[mask]
        rmse = np.sqrt(np.mean(np.square(residual), axis=0))
        mae = np.mean(np.abs(residual), axis=0)
        for j, target in enumerate(data['targets']):
            row = {'fold': int(fold), 'model': name, 'target': str(target),
                   'n': int(mask.sum()), 'rmse': float(rmse[j]), 'mae': float(mae[j]),
                   'training_sd': float(sd[j]), 'nrmse': float(rmse[j]/sd[j])}
            if style is None:
                target_rows.append(row)
            else:
                style_rows.append(dict(row, style=str(style)))
    macro = macro_nrmse(truth, prediction, train_y, floor)
    return {'fold': int(fold), 'model': name, 'n_test': len(indices),
            'n_train': len(train_y), 'macro_nrmse': macro}, target_rows, style_rows


def _promotion(fold_metrics, protocol):
    """Frozen internal engineering screen; not a statistical significance test."""
    base = {r['fold']: r['macro_nrmse'] for r in fold_metrics if r['model'] == 'JointET_leaf3'}
    sel = {r['fold']: r['macro_nrmse'] for r in fold_metrics if r['model'] == 'Selector'}
    if not base or set(base) != set(sel):
        raise ValueError('Same-run JointET_leaf3 baseline is required for promotion')
    folds = sorted(base)
    b, s = np.array([base[f] for f in folds]), np.array([sel[f] for f in folds])
    thresholds = protocol['q1']['promotion']
    improvement = float((b.mean()-s.mean())/b.mean()) if b.mean() > 0 else None
    degradation = [float((s0-b0)/b0) if b0 > 0 else (0. if s0 == 0 else None)
                   for b0, s0 in zip(b, s)]
    worst = max(degradation) if all(d is not None for d in degradation) else None
    better = int(np.sum(s < b-protocol['q1']['tie_tolerance']))
    checks = {
        'relative_primary_improvement': improvement is not None and improvement >= thresholds['relative_primary_improvement_vs_JointET_leaf3'],
        'minimum_better_folds': better >= thresholds['minimum_better_outer_folds'],
        'worst_fold_degradation': worst is not None and worst <= thresholds['max_worst_fold_relative_degradation']}
    return {'passed': all(checks.values()), 'checks': checks, 'thresholds': thresholds,
            'baseline': 'JointET_leaf3 fitted on this run/same outer folds',
            'relative_primary_improvement': improvement, 'better_outer_folds': better,
            'worst_fold_relative_degradation': worst,
            'interpretation': 'Frozen internal engineering screen only; not significance or external validation. No existing delivery is replaced.'}


def run(data, protocol, output_dir):
    """Fit Q1, write every audit/output into the isolated caller-selected directory."""
    output = check_output_dir(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    existing = tuple(output.iterdir())
    if any(path.is_symlink() for path in existing):
        raise ValueError('Output contains symlink; refusing writes that could escape the new directory')
    if existing:
        raise ValueError('Output directory is nonempty; refusing to overwrite an existing research run')
    n = len(data['x'])
    y = finite(data['y'], 'dataset responses')
    _array_x(data['x'])
    if y.ndim != 2 or len(y) != n or y.shape[1] != len(data['targets']):
        raise ValueError('Dataset target contract mismatch')
    for field in ('styles', 'beer'):
        if len(data[field]) != n:
            raise ValueError('Dataset '+field+' length mismatch')
    if len(set(np.asarray(data['beer']).tolist())) != n:
        raise ValueError('Beer identifiers must be unique')
    outer = build_outer_roles(data, protocol)
    validate_roles(outer, n)
    candidates = protocol['q1']['selection_candidates']
    spec_by_name = {s['id']: s for s in candidates}
    warnings_log, fitting_audit = [], []
    role_rows, inner_roles, tuning, selections = [], [], [], []
    fold_metrics, target_metrics, style_metrics = [], [], []
    oof, fit_predictions, intervals, interval_metrics = [], [], [], []
    floor = float(protocol['q1']['target_sd_floor'])
    alpha = float(protocol['q1']['interval']['alpha'])
    for role in outer:
        fold = int(role['fold'])
        train, test, proper, cal = [np.asarray(role[k], dtype=int)
                                    for k in ('train', 'test', 'proper', 'cal')]
        if len(cal) != int(protocol['roles']['calibration_size']):
            raise ValueError('Calibration size differs from frozen protocol')
        for key in ('train', 'test', 'proper', 'cal'):
            role_rows.extend(_role_rows(data, role[key], fold=fold, role=key))
        selection = inner_select(data, train, protocol, 'outer', fold, warnings_log)
        inner_roles.extend(selection['roles'])
        tuning.extend(selection['tuning'])
        selections.append({'context': 'outer', 'fold': fold, 'seed': selection['seed'],
                           'selected': selection['selected'], **selection['scores']})
        xtr, ytr, str_ = _sliced(data, train)
        xte, _, ste = _sliced(data, test)
        candidate_predictions = {}
        for spec in list(candidates)+[{'id': 'StyleMean'}]:
            name = spec['id']
            model = FoldModel(spec, protocol, warnings_log,
                              {'context': 'outer', 'fold': fold}).fit(xtr, ytr, str_)
            pred = model.predict(xte, ste)
            candidate_predictions[name] = pred
            fitting_audit.append({'context': 'outer', 'fold': fold, 'model': name,
                                  **model.audit()})
            fit_predictions.extend(_prediction_rows(data, train, model.predict(xtr, str_),
                                                     context='outer', fold=fold, model=name,
                                                     fit_role='train', in_sample=True))
        candidate_predictions['Selector'] = candidate_predictions[selection['selected']]
        for name, pred in candidate_predictions.items():
            fm, tm, sm = _metric_rows(data, test, pred, ytr, fold, name, floor)
            fold_metrics.append(fm)
            target_metrics.extend(tm)
            style_metrics.extend(sm)
            oof.extend(_prediction_rows(data, test, pred, fold=fold, model=name,
                                        training_sd=target_scales(ytr, floor),
                                        selected_model=selection['selected'] if name == 'Selector' else name))
        # A SECOND selection, using proper only. Neither cal nor test participates.
        ps = inner_select(data, proper, protocol, 'proper', fold, warnings_log)
        inner_roles.extend(ps['roles'])
        tuning.extend(ps['tuning'])
        selections.append({'context': 'proper', 'fold': fold, 'seed': ps['seed'],
                           'selected': ps['selected'], **ps['scores']})
        xp, yp, sp = _sliced(data, proper)
        xc, yc, sc = _sliced(data, cal)
        pm = FoldModel(spec_by_name[ps['selected']], protocol, warnings_log,
                       {'context': 'proper', 'fold': fold}).fit(xp, yp, sp)
        fitting_audit.append({'context': 'proper', 'fold': fold, 'model': ps['selected'],
                              **pm.audit()})
        center = pm.predict(xte, ste)
        cal_prediction = pm.predict(xc, sc)
        q = conformal_quantile(np.abs(yc-cal_prediction), alpha)
        lower, upper = center-q, center+q
        finite(lower, 'interval lower'); finite(upper, 'interval upper')
        for subset, indices, prediction in [('proper', proper, pm.predict(xp, sp)),
                                             ('cal', cal, cal_prediction)]:
            fit_predictions.extend(_prediction_rows(data, indices, prediction,
                                                     context='proper', fold=fold,
                                                     model=ps['selected'], fit_role=subset,
                                                     in_sample=subset == 'proper'))
        yt = y[test]
        for k, i in enumerate(test):
            for j, target in enumerate(data['targets']):
                intervals.append({'fold': fold, 'row': int(i), 'beer': int(data['beer'][i]),
                                  'style': str(data['styles'][i]), 'target': str(target),
                                  'proper_selected': ps['selected'], 'alpha': alpha,
                                  'n_proper': len(proper), 'n_cal': len(cal),
                                  'order_k': int(math.ceil((len(cal)+1)*(1-alpha))),
                                  'observed': float(yt[k, j]), 'center': float(center[k, j]),
                                  'q': float(q[j]), 'lower': float(lower[k, j]),
                                  'upper': float(upper[k, j]),
                                  'covered': bool(lower[k, j] <= yt[k, j] <= upper[k, j])})
        # Overall AND per-style interval diagnostics have no conditional guarantee.
        test_styles = np.asarray(data['styles'])[test]
        for style in [None]+list(np.unique(test_styles)):
            mask = np.ones(len(test), dtype=bool) if style is None else test_styles == style
            for j, target in enumerate(data['targets']):
                interval_metrics.append({'fold': fold, 'style': '__ALL__' if style is None else str(style),
                                         'target': str(target), 'n': int(mask.sum()),
                                         'coverage': float(np.mean((yt[mask, j] >= lower[mask, j]) &
                                                                   (yt[mask, j] <= upper[mask, j]))),
                                         'mean_width': float(2*q[j]),
                                         'proper_training_sd': float(pm.metric_sd[j]),
                                         'normalized_width': float(2*q[j]/pm.metric_sd[j]),
                                         'proper_selected': ps['selected']})
    all_rows = np.arange(n)
    deploy = inner_select(data, all_rows, protocol, 'deployment', 0, warnings_log)
    inner_roles.extend(deploy['roles'])
    tuning.extend(deploy['tuning'])
    selections.append({'context': 'deployment', 'fold': 0, 'seed': deploy['seed'],
                       'selected': deploy['selected'], **deploy['scores']})
    xd, yd, sd = _sliced(data, all_rows)
    dm = FoldModel(spec_by_name[deploy['selected']], protocol, warnings_log,
                   {'context': 'deployment', 'fold': 0}).fit(xd, yd, sd)
    fitting_audit.append({'context': 'deployment', 'fold': 0, 'model': deploy['selected'],
                          **dm.audit()})
    fit_predictions.extend(_prediction_rows(data, all_rows, dm.predict(xd, sd),
                                             context='deployment', fold=0, model=deploy['selected'],
                                             fit_role='all_rows', in_sample=True))
    promotion = _promotion(fold_metrics, protocol)
    primary = {name: float(np.mean([r['macro_nrmse'] for r in fold_metrics if r['model'] == name]))
               for name in [s['id'] for s in candidates]+['StyleMean', 'Selector']}
    summary = {
        'protocol_id': protocol['id'], 'n_rows': n, 'n_features': int(data['x'].shape[1]),
        'n_targets': len(data['targets']), 'outer_folds': len(outer),
        'features': list(data['features']), 'targets': list(data['targets']),
        'label_scale': data.get('label_scale', 'Processed continuous panel response; raw 0-6 not identified'),
        'raw_0_6_identified': False,
        'primary_metric': 'Equal-weight outer-fold mean of target-macro RMSE / outer-train population SD',
        'primary_macro_nrmse': primary, 'promotion': promotion,
        'external_validation': False, 'significance_claim': False,
        'historical_scientific_results_used': False, 'style_mean_selector_eligible': False,
        'deployment_selected': deploy['selected'],
        'deployment_inner_macro_nrmse': deploy['scores'],
        'deployment_description': 'All-row refit after fresh 3-fold inner selection. In-sample predictions are descriptive, not validation; no all-row calibrated interval is claimed.',
        'interval_description': 'Separate proper-only 3-fold selection, own proper prediction center; cal labels only determine per-target absolute-residual order statistic. Marginal target-wise intervals, no simultaneous/style-conditional guarantee.',
        'target_sd_floor': floor, 'constant_target_handling': 'Metric SD=max(population SD,floor); target StandardScaler uses scale=1 for constants.',
        'warnings_count': len(warnings_log), 'input_hashes': data.get('input_hashes', {}),
        'source_sha256': sha256(Path(__file__)),
        'deferred': list(protocol.get('deferred', [])) + ['No new grade/anchor or new OOD method is introduced.'],
        'limitations': ['Same already-explored sample; outer estimates are internal exploratory evidence.',
                        'Roles are random beer-level splits, not external, temporal, producer or new-style validation.',
                        'Training-SD flooring can yield large normalized errors for constant/nearly constant targets.',
                        'Conformal coverage relies on exchangeability; marginal 90% is not simultaneous 50-target coverage.',
                        'All-row deployment has no independent calibration reserve; no deployment interval is fitted.']}
    tables = {'roles.csv': role_rows, 'inner_roles.csv': inner_roles, 'tuning.csv': tuning,
              'selection.csv': selections, 'fold_metrics.csv': fold_metrics,
              'target_metrics.csv': target_metrics, 'style_metrics.csv': style_metrics,
              'oof.csv.gz': oof, 'intervals.csv.gz': intervals,
              'interval_metrics.csv': interval_metrics, 'fit_predictions.csv.gz': fit_predictions}
    for name, records in tables.items():
        frame = pd.DataFrame.from_records(records)
        finite(frame.select_dtypes(include=[np.number]).to_numpy(), name+' numeric output')
        save_csv(output/name, frame)
    save_json(output/'fit_parameters.json', fitting_audit)
    save_json(output/'warnings.json', warnings_log)
    save_json(output/'summary.json', summary)
    lines = ['# Q1 冻结协议内部重训', '',
             '本轮仅使用原始数据和冻结协议；未读历史科学结果。它是同一批已探索样本的内部探索性重训，不是显著性检验或外部验证。', '',
             '## 本轮同折基线比较', '', '| 模型 | 五外折宏 NRMSE 均值 |', '|---|---:|']
    lines.extend('| %s | %.10g |' % (name, value) for name, value in primary.items())
    lines += ['', 'StyleMean 仅诊断，未进入 selector。各候选与 Selector 均在本轮相同五外折测试。',
              '主指标先对目标取 RMSE/对应外训练集总体 SD 的宏均值，再等权平均五折；内层对应各 inner train SD，非验证集或全样本 SD。',
              '训练内 median+缺失指示器、X/target StandardScaler；常数/近常数指标 SD 以 %.3g 截底。' % floor,
              '', '## 冻结工程屏障', '',
              '通过：**%s**；本轮 Selector 相对本轮 JointET_leaf3 改善=%s，较好折数=%s，最差折相对退化=%s。' %
              (promotion['passed'], promotion['relative_primary_improvement'], promotion['better_outer_folds'], promotion['worst_fold_relative_degradation']),
              '仅为预先冻结的内部工程筛查，不表示显著，不替换现有交付。完整门槛和逐项判断见 summary.json。',
              '', '## 区间与部署', '',
              '每外折 proper 独立重新内选并拟合；cal 仅用于绝对残差的 ceil((n_cal+1)*(1-alpha)) 阶次统计量。区间中心来自该 proper 模型，而非全外训练 Selector。',
              '逐目标边际区间，不声称 50 目标同时覆盖或风格条件覆盖；coverage 与宽度均保存为逐折逐目标/风格诊断。',
              '全 %s 行部署描述另做内选，选择 %s；全样本拟合输出不是泛化估计，未构造全样本部署区间。' % (n, deploy['selected']),
              '部署学习参数审计与全样本拟合预测已保存；本里程碑不打包可加载模型，后续Q3接入另审。',
              '', '## 审计与限制', '',
              'roles/inner_roles 保存 beer ID、行索引及角色；tuning 保存每 inner fold/target 的训练 SD、RMSE、NRMSE 和宏分数；selection 保存种子及全部候选均分。',
              'oof、fold/target/style_metrics、intervals/interval_metrics、fit_predictions、fit_parameters、warnings 保存预测、训练内拟合输出和学习参数。',
              'fit/predict 警告按操作记录并重新发出，未全局吞掉；非有限输入响应、预测、分数和区间直接失败。本轮警告数：%s。' % len(warnings_log),
              'proper 内选种子=outer_seed+inner_seed_offset+fold+100000；其他内选=outer_seed+inner_seed_offset+fold（全样本描述 fold=0）。',
              '同批样本已被探索；随机酒样划分不等于跨生产商、时间或新风格验证；常数目标截底可能放大误差。',
              '', '## Deferred', '']
    lines.extend('- '+str(item) for item in summary['deferred'])
    (output/'report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=None)
    parser.add_argument('--output-dir', type=Path,
                        default=Path(__file__).resolve().parents[1]/'results'/'retrain_v2'/'q1')
    args = parser.parse_args(argv)
    result = run(load_dataset(args.data_dir), load_protocol(), args.output_dir)
    print('Q1 finished: rows=%d; deployment=%s; internal engineering screen=%s' %
          (result['n_rows'], result['deployment_selected'], result['promotion']['passed']))


if __name__ == '__main__':
    main()
