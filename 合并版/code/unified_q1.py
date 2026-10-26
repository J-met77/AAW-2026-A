#!/usr/bin/env python3
"""Unified v3 Q1: role-local robustness, conformal/OOD diagnostics and grades.

Historical scientific results are never model inputs. Constructed 0--6 values
are explicit distributional hypotheses, not recovered raw sensory scores.
"""
import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

from retrain_q1 import (FoldModel, finite, target_scales, macro_nrmse,
                        conformal_quantile, validate_roles, _sliced, _role_rows,
                        _prediction_rows, _metric_rows, _promotion, _warn_call)
from unified_common import (load_protocol, load_dataset, build_outer_roles,
                            save_json, save_csv, prepare_output, RobustTransform,
                            OODGuard)


SPECS = {
    'Mean': {'base_id': 'Mean', 'transform': 'identity'},
    'JointET_leaf3': {'base_id': 'JointET_leaf3', 'transform': 'identity', 'leaf': 3},
    'IndividualET_leaf3': {'base_id': 'IndividualET_leaf3', 'transform': 'identity', 'leaf': 3},
    'AsinhRidge_a10': {'base_id': 'Ridge_a10', 'transform': 'asinh', 'alpha': 10.},
    'AsinhRidge_a100': {'base_id': 'Ridge_a100', 'transform': 'asinh', 'alpha': 100.},
    'AsinhRidge_a1000': {'base_id': 'Ridge_a1000', 'transform': 'asinh', 'alpha': 1000.},
    'WinsorRidge_a1000': {'base_id': 'Ridge_a1000', 'transform': 'winsor', 'alpha': 1000.},
    'AsinhJointET_leaf3': {'base_id': 'JointET_leaf3', 'transform': 'asinh', 'leaf': 3},
    'StyleMean': {'base_id': 'StyleMean', 'transform': 'identity'},
}


def _spec(spec):
    name = spec['id']
    if name not in SPECS:
        raise ValueError('Unknown unified candidate: '+str(name))
    expected = SPECS[name]
    if any(key in spec and spec[key] != value for key, value in expected.items()):
        raise ValueError('Candidate declarations conflict with frozen identity: '+name)
    return dict(spec, **expected)


class Predictor:
    """Migration API: every fit refits its robust transform before the v2 model."""
    def __init__(self, spec, protocol, warning_log=None, context=None):
        self.spec = _spec(spec)
        self.protocol = protocol
        self.warning_log = [] if warning_log is None else warning_log
        self.context = dict(context or {}, candidate=self.spec['id'])

    def fit(self, x, y, styles):
        finite(y, 'predictor training Y')
        self.feature_names = list(x.columns) if hasattr(x, 'columns') else None
        clipping = self.protocol.get('transforms', {}).get('winsor', {})
        self.transform = RobustTransform(kind=self.spec['transform'],
                                         lower=float(clipping.get('lower', .005)),
                                         upper=float(clipping.get('upper', .995)))
        _warn_call('robust_transform_fit', self.warning_log, self.context,
                   self.transform.fit, x)
        tx = _warn_call('robust_transform_train', self.warning_log, self.context,
                        self.transform.transform, x)
        # Robust transforms must not impute: retain missingness for training-only
        # median/indicators in the old, unchanged, already-tested estimator.
        if not np.array_equal(np.isnan(np.asarray(x, float)), np.isnan(np.asarray(tx, float))):
            raise ValueError('RobustTransform must preserve the NaN pattern')
        base = dict(self.spec, id=self.spec['base_id'])
        self.base = FoldModel(base, self.protocol, self.warning_log, self.context)
        self.base.fit(tx, y, styles)
        return self

    def predict(self, x, styles):
        if self.feature_names is not None and hasattr(x, 'columns') and list(x.columns) != self.feature_names:
            raise ValueError('Predictor feature identity/order differs from fitted columns')
        tx = _warn_call('robust_transform_predict', self.warning_log, self.context,
                        self.transform.transform, x)
        return finite(self.base.predict(tx, styles), 'unified prediction')

    def audit(self):
        return {'spec': dict(self.spec), 'feature_names': self.feature_names,
                'transform': self.transform.audit(),
                'base_model': self.base.audit(), 'n_train': self.base.n_train}


def _context(context):
    if isinstance(context, str):
        return context, 0
    if isinstance(context, dict):
        return str(context.get('context', 'migration')), int(context.get('fold', 0))
    raise ValueError('context must be a string or dict with context/fold')


def fit_selected(data, indices, protocol, context, warning_log=None):
    """Three-fold selection AND final fit, strictly within supplied row indices.

    context may be a name or {context: name, fold: integer}. Proper contexts use
    the frozen +100000 seed offset. No outside target enters fitting/selection.
    """
    warning_log = [] if warning_log is None else warning_log
    warning_start = len(warning_log)
    indices = np.asarray(indices)
    if (indices.ndim != 1 or not np.issubdtype(indices.dtype, np.integer) or
            len(indices) != len(set(indices.tolist())) or len(indices) < 3 or
            np.any(indices < 0) or np.any(indices >= len(data['x']))):
        raise ValueError('Selection requires unique, valid integer row indices')
    name, fold = _context(context)
    candidates = [_spec(s) for s in protocol['q1']['selection_candidates']]
    if not candidates or any(s['id'] == 'StyleMean' for s in candidates):
        raise ValueError('StyleMean is diagnostic only, not selector eligible')
    if len({s['id'] for s in candidates}) != len(candidates):
        raise ValueError('Candidate identities must be unique')
    role_spec = protocol['roles']
    seed = int(role_spec['outer_seed']+role_spec['inner_seed_offset']+fold+
               (100000 if name == 'proper' or name.startswith('proper_') else 0))
    splitter = KFold(n_splits=int(role_spec['inner_folds']), shuffle=True, random_state=seed)
    tuning, inner_roles, audit = [], [], []
    scores = {s['id']: [] for s in candidates}
    floor = protocol['q1']['target_sd_floor']
    for inner_fold, (a, b) in enumerate(splitter.split(indices)):
        tr, va = indices[a], indices[b]
        meta = {'context': name, 'fold': fold, 'inner_fold': inner_fold, 'seed': seed}
        inner_roles.extend(_role_rows(data, tr, role='inner_train', **meta))
        inner_roles.extend(_role_rows(data, va, role='inner_validation', **meta))
        xt, yt, st = _sliced(data, tr)
        xv, yv, sv = _sliced(data, va)
        sd = target_scales(yt, floor)
        for spec in candidates:
            model = Predictor(spec, protocol, warning_log, meta).fit(xt, yt, st)
            pred = model.predict(xv, sv)
            rmse = finite(np.sqrt(np.mean((yv-pred)**2, axis=0)), 'inner RMSE')
            score = macro_nrmse(yv, pred, yt, floor)
            scores[spec['id']].append(score)
            audit.append(dict(meta, model=spec['id'], n_train=len(tr),
                              transform=model.transform.audit()))
            for j, target in enumerate(data['targets']):
                tuning.append(dict(meta, model=spec['id'], target=str(target), n_train=len(tr),
                                   n_validation=len(va), training_sd=float(sd[j]),
                                   rmse=float(rmse[j]), nrmse=float(rmse[j]/sd[j]),
                                   inner_macro_nrmse=score))
    means = {key: float(np.mean(value)) for key, value in scores.items()}
    minimum = min(means.values())
    selected = next(s for s in candidates if means[s['id']] <= minimum+protocol['q1']['tie_tolerance'])
    info = {'context': name, 'fold': fold, 'selected': selected['id'], 'scores': means,
            'seed': seed, 'tuning': tuning, 'roles': inner_roles, 'fit_audit': audit}
    x, y, styles = _sliced(data, indices)
    model = Predictor(selected, protocol, warning_log, {'context': name, 'fold': fold}).fit(x, y, styles)
    info['warnings'] = list(warning_log[warning_start:])
    return model, info


def construct_grades(proper_y, lower, center, upper):
    """Two proper-only monotone 0--6 constructions, never a raw-scale recovery.

    ECDF uses midpoint ranks for ties. Quantile knots (.05,.5,.95) are assigned
    (0,3,6), with clipping beyond endpoints. Repeated knots use the mean of their
    assigned levels: this resolves nonidentifiability without inventing spread.
    """
    train = finite(proper_y, 'proper grade supervision')
    low, mid, high = [finite(value, 'grade interval') for value in (lower, center, upper)]
    if (train.ndim != 2 or len(train) < 2 or low.ndim != 2 or
            low.shape != mid.shape or low.shape != high.shape or
            low.shape[1] != train.shape[1] or np.any(low > mid) or np.any(mid > high)):
        raise ValueError('Invalid grade supervision or unordered interval endpoints')
    quantiles = np.quantile(train, [.05, .5, .95], axis=0)
    result = {}
    for method in ('ecdf_midrank', 'quantile_hypothesis'):
        transformed = {}
        for part, value in [('lower', low), ('center', mid), ('upper', high)]:
            mapped = np.empty_like(value)
            for j in range(train.shape[1]):
                if method == 'ecdf_midrank':
                    ordered = np.sort(train[:, j])
                    mapped[:, j] = (np.searchsorted(ordered, value[:, j], side='left')+
                                     np.searchsorted(ordered, value[:, j], side='right'))*3./len(train)
                else:
                    knots = quantiles[:, j]
                    unique = np.unique(knots)
                    levels = np.array([np.mean(np.array([0., 3., 6.])[knots == k]) for k in unique])
                    mapped[:, j] = np.interp(value[:, j], unique, levels, left=0., right=6.)
            transformed[part] = finite(mapped, 'constructed grades')
        result[method] = dict(transformed, support_source='proper_Y_'+method,
                              raw_0_6_recovered=False,
                              quantile_knots=quantiles.tolist() if method != 'ecdf_midrank' else None)
    return result


def _grade_integer(a):
    return np.clip(np.floor(a+.5), 0, 6).astype(int)


def _add_selection(info, tables):
    tables['inner_roles.csv'].extend(info['roles'])
    tables['tuning.csv'].extend(info['tuning'])
    tables['selection.csv'].append({'context': info['context'], 'fold': info['fold'],
                                    'seed': info['seed'], 'selected': info['selected'],
                                    **info['scores']})


def _selective_rows(data, test, prediction, train_y, lower, upper, accepted, fold, name, floor):
    """Report all and accepted together; acceptance is not overall improvement."""
    truth = np.asarray(data['y'])[test]
    sd = target_scales(train_y, floor)
    rows = []
    for population, mask in [('all', np.ones(len(test), bool)), ('accepted', accepted)]:
        count = int(mask.sum())
        for j, target in enumerate(data['targets']):
            rows.append({'fold': fold, 'model': name, 'population': population,
                         'interval_center_model': 'ProperSelector',
                         'error_sd_role': 'proper' if name == 'ProperSelector' else 'outer_train',
                         'target': str(target), 'n_total': len(test), 'n_evaluated': count,
                         'n_accepted': int(accepted.sum()), 'acceptance_rate': float(np.mean(accepted)),
                         'rmse': float(np.sqrt(np.mean((truth[mask, j]-prediction[mask, j])**2))) if count else None,
                         'nrmse': float(np.sqrt(np.mean((truth[mask, j]-prediction[mask, j])**2))/sd[j]) if count else None,
                         'coverage': float(np.mean((truth[mask, j] >= lower[mask, j]) &
                                                   (truth[mask, j] <= upper[mask, j]))) if count else None,
                         'mean_width': float(np.mean(upper[mask, j]-lower[mask, j])) if count else None,
                         'training_sd': float(sd[j]), 'empty_population': not bool(count)})
    return rows


def _save_table(path, records):
    # Empty accepted populations are explicit null metrics, NOT numeric failures.
    # All actually present numbers must be finite; None remains blank in CSV.
    for record in records:
        for value in record.values():
            if isinstance(value, (float, np.floating)) and not np.isfinite(value):
                raise ValueError('Non-finite table value in '+str(path))
    save_csv(path, pd.DataFrame.from_records(records))


def run(data, protocol, out):
    """Execute only frozen declarations; never choose candidates from outer scores."""
    output = Path(prepare_output(out))
    n = len(data['x'])
    y = finite(data['y'], 'unified dataset Y')
    if y.ndim != 2 or len(y) != n or y.shape[1] != len(data['targets']):
        raise ValueError('Invalid dataset response shape')
    if len(data['styles']) != n or len(data['beer']) != n or len(set(data['beer'])) != n:
        raise ValueError('Invalid styles or unique beer identifiers')
    grade_protocol = protocol['q1'].get('grade', {})
    for key, expected in [('methods', ['ecdf_midrank', 'quantile_hypothesis']),
                          ('quantiles', [.05, .5, .95]), ('levels', [0, 3, 6])]:
        if key in grade_protocol and grade_protocol[key] != expected:
            raise ValueError('Unsupported grade declaration: '+key)
    unsupported = grade_protocol.get('unsupported_targets', [])
    if set(unsupported) & set(data['targets']):
        raise ValueError('A named unsupported target conflicts with supervised targets')
    outer = build_outer_roles(data, protocol)
    validate_roles(outer, n)
    names = ['roles.csv', 'inner_roles.csv', 'tuning.csv', 'selection.csv',
             'fold_metrics.csv', 'target_metrics.csv', 'style_metrics.csv',
             'oof.csv.gz', 'intervals.csv.gz', 'interval_metrics.csv',
             'fit_predictions.csv.gz', 'ood.csv', 'selective_metrics.csv',
             'constructed_grades.csv.gz', 'grade_sensitivity.csv']
    tables = {name: [] for name in names}
    log, audits, guard_audits, grade_support = [], [], [], []
    specs = [_spec(s) for s in protocol['q1']['selection_candidates']]
    floor = float(protocol['q1']['target_sd_floor'])
    alpha = float(protocol['q1']['interval']['alpha'])
    for role in outer:
        fold = int(role['fold'])
        train, test, proper, cal = [np.asarray(role[key], int) for key in ('train', 'test', 'proper', 'cal')]
        if len(cal) != int(protocol['roles']['calibration_size']):
            raise ValueError('Calibration size differs from frozen protocol')
        for key in ('train', 'test', 'proper', 'cal'):
            tables['roles.csv'].extend(_role_rows(data, role[key], fold=fold, role=key))
        selected, info = fit_selected(data, train, protocol, {'context': 'outer', 'fold': fold}, log)
        _add_selection(info, tables)
        audits.extend(info['fit_audit'])
        xt, yt, st = _sliced(data, train)
        xv, yv, sv = _sliced(data, test)
        predictions = {}
        for spec in specs+[_spec({'id': 'StyleMean'})]:
            name = spec['id']
            model = selected if name == info['selected'] else Predictor(
                spec, protocol, log, {'context': 'outer', 'fold': fold}).fit(xt, yt, st)
            pred = model.predict(xv, sv)
            predictions[name] = pred
            audits.append({'context': 'outer', 'fold': fold, 'model': name, **model.audit()})
            tables['fit_predictions.csv.gz'].extend(_prediction_rows(
                data, train, model.predict(xt, st), context='outer', fold=fold,
                model=name, fit_role='train', in_sample=True))
        predictions['Selector'] = predictions[info['selected']]
        for name, pred in predictions.items():
            fm, tm, sm = _metric_rows(data, test, pred, yt, fold, name, floor)
            tables['fold_metrics.csv'].append(fm)
            tables['target_metrics.csv'].extend(tm)
            tables['style_metrics.csv'].extend(sm)
            tables['oof.csv.gz'].extend(_prediction_rows(data, test, pred,
                training_sd=target_scales(yt, floor), fold=fold, model=name,
                selected_model=info['selected'] if name == 'Selector' else name))
        # Independent proper-only selection, robust transform, model, Y anchors
        # and unsupervised X guard. Cal labels determine q and nothing else.
        pm, ps = fit_selected(data, proper, protocol, {'context': 'proper', 'fold': fold}, log)
        _add_selection(ps, tables)
        audits.extend(ps['fit_audit'])
        audits.append({'context': 'proper', 'fold': fold, 'model': ps['selected'], **pm.audit()})
        xp, yp, sp = _sliced(data, proper)
        xc, yc, sc = _sliced(data, cal)
        center, cal_prediction = pm.predict(xv, sv), pm.predict(xc, sc)
        q = conformal_quantile(np.abs(yc-cal_prediction), alpha)
        lower, upper = finite(center-q, 'lower interval'), finite(center+q, 'upper interval')
        guard = OODGuard(quantile=float(protocol['q1'].get('ood', {}).get('training_quantile', .99)))
        _warn_call('ood_fit', log, {'context': 'proper', 'fold': fold}, guard.fit, xp)
        score = finite(_warn_call('ood_score', log, {'context': 'test', 'fold': fold},
                                 guard.score, xv), 'OOD scores').reshape(-1)
        threshold = float(finite(guard.threshold, 'OOD threshold'))
        is_ood = np.asarray(guard.is_ood(xv), dtype=bool).reshape(-1)
        if len(score) != len(test) or len(is_ood) != len(test):
            raise ValueError('OOD guard returned wrong shape')
        accepted = ~is_ood
        guard_audits.append({'fold': fold, 'fit_role': 'proper', 'n_fit': len(proper),
                             'fit_rows': proper.tolist(), 'threshold': threshold, **guard.audit()})
        for k, i in enumerate(test):
            tables['ood.csv'].append({'fold': fold, 'row': int(i), 'beer': int(data['beer'][i]),
                                      'style': str(data['styles'][i]), 'score': float(score[k]),
                                      'threshold': threshold, 'is_ood': bool(is_ood[k]),
                                      'accepted': bool(accepted[k]), 'fit_role': 'proper',
                                      'n_fit': len(proper)})
        for subset, rows, pred in [('proper', proper, pm.predict(xp, sp)), ('cal', cal, cal_prediction)]:
            tables['fit_predictions.csv.gz'].extend(_prediction_rows(data, rows, pred,
                context='proper', fold=fold, model=ps['selected'], fit_role=subset,
                in_sample=subset == 'proper'))
        for k, i in enumerate(test):
            for j, target in enumerate(data['targets']):
                tables['intervals.csv.gz'].append({'fold': fold, 'row': int(i),
                    'beer': int(data['beer'][i]), 'style': str(data['styles'][i]), 'target': str(target),
                    'proper_selected': ps['selected'], 'alpha': alpha, 'n_proper': len(proper),
                    'n_cal': len(cal), 'order_k': int(math.ceil((len(cal)+1)*(1-alpha))),
                    'observed': float(yv[k, j]), 'center': float(center[k, j]), 'q': float(q[j]),
                    'lower': float(lower[k, j]), 'upper': float(upper[k, j]),
                    'covered': bool(lower[k, j] <= yv[k, j] <= upper[k, j]),
                    'accepted': bool(accepted[k]), 'label_scale': 'processed_continuous'})
        # Track both selectors: full-train OOF predictor and proper interval model.
        for name, prediction, train_y in [('Selector', predictions['Selector'], yt),
                                           ('ProperSelector', center, yp)]:
            tables['selective_metrics.csv'].extend(_selective_rows(
                data, test, prediction, train_y, lower, upper, accepted, fold, name, floor))
        for style in [None]+list(np.unique(sv)):
            mask = np.ones(len(test), bool) if style is None else sv == style
            for j, target in enumerate(data['targets']):
                tables['interval_metrics.csv'].append({'fold': fold,
                    'style': '__ALL__' if style is None else str(style), 'target': str(target),
                    'n': int(mask.sum()), 'coverage': float(np.mean((yv[mask, j] >= lower[mask, j]) &
                                                                 (yv[mask, j] <= upper[mask, j]))),
                    'mean_width': float(2*q[j]), 'proper_training_sd': float(pm.base.metric_sd[j]),
                    'normalized_width': float(2*q[j]/pm.base.metric_sd[j]),
                    'proper_selected': ps['selected'], 'acceptance_rate': float(np.mean(accepted[mask]))})
        grades = construct_grades(yp, lower, center, upper)
        grade_support.append({'fold': fold, 'fit_role': 'proper', 'n_fit': len(proper),
            'targets': list(data['targets']), 'quantile_probabilities': [.05, .5, .95],
            'quantile_values': np.quantile(yp, [.05, .5, .95], axis=0).tolist(),
            'hypothesized_levels': [0., 3., 6.],
            'ecdf_tie_rule': 'midpoint empirical CDF',
            'quantile_tie_rule': 'mean assigned level for duplicate knots; tails clipped',
            'chemical_anchor_identity_validated': False, 'raw_0_6_recovered': False})
        for method, mapped in grades.items():
            il, im, iu = [_grade_integer(mapped[key]) for key in ('lower', 'center', 'upper')]
            for k, i in enumerate(test):
                for j, target in enumerate(data['targets']):
                    tables['constructed_grades.csv.gz'].append({'fold': fold, 'row': int(i),
                        'beer': int(data['beer'][i]), 'style': str(data['styles'][i]),
                        'target': str(target), 'construction': method,
                        'center': float(mapped['center'][k, j]), 'lower': float(mapped['lower'][k, j]),
                        'upper': float(mapped['upper'][k, j]),
                        'endpoint_width': float(mapped['upper'][k, j]-mapped['lower'][k, j]),
                        'center_grade': int(im[k, j]), 'lower_grade': int(il[k, j]),
                        'upper_grade': int(iu[k, j]), 'integer_span': int(iu[k, j]-il[k, j]),
                        'accepted': bool(accepted[k]),
                        'delivery_grade': int(im[k, j]) if accepted[k] else None,
                        'delivery_status': 'constructed_hypothesis' if accepted[k] else 'withheld_ood',
                        'support_role': 'proper', 'support_source': mapped['support_source'],
                        'raw_0_6_recovered': False, 'chemical_anchor_validated': False})
        a, b = grades['ecdf_midrank'], grades['quantile_hypothesis']
        ga, gb = _grade_integer(a['center']), _grade_integer(b['center'])
        for population, mask in [('all', np.ones(len(test), bool)), ('accepted', accepted)]:
            for j, target in enumerate(data['targets']):
                count = int(mask.sum())
                tables['grade_sensitivity.csv'].append({'fold': fold, 'population': population,
                    'target': str(target), 'n': count, 'n_total': len(test),
                    'mean_absolute_center_difference': float(np.mean(np.abs(a['center'][mask, j]-b['center'][mask, j]))) if count else None,
                    'mean_signed_center_difference': float(np.mean(a['center'][mask, j]-b['center'][mask, j])) if count else None,
                    'grade_switch_rate': float(np.mean(ga[mask, j] != gb[mask, j])) if count else None,
                    'two_or_more_grade_jump_rate': float(np.mean(np.abs(ga[mask, j]-gb[mask, j]) >= 2)) if count else None,
                    'ecdf_mean_endpoint_width': float(np.mean(a['upper'][mask, j]-a['lower'][mask, j])) if count else None,
                    'quantile_mean_endpoint_width': float(np.mean(b['upper'][mask, j]-b['lower'][mask, j])) if count else None})
    deployment, ds = fit_selected(data, np.arange(n), protocol, 'deployment', log)
    _add_selection(ds, tables)
    audits.extend(ds['fit_audit'])
    audits.append({'context': 'deployment', 'fold': 0, 'model': ds['selected'], **deployment.audit()})
    xall, _, sall = _sliced(data, np.arange(n))
    tables['fit_predictions.csv.gz'].extend(_prediction_rows(data, np.arange(n),
        deployment.predict(xall, sall), context='deployment', fold=0,
        model=ds['selected'], fit_role='all_rows', in_sample=True))
    primary = {name: float(np.mean([r['macro_nrmse'] for r in tables['fold_metrics.csv'] if r['model'] == name]))
               for name in [s['id'] for s in specs]+['StyleMean', 'Selector']}
    promotion = _promotion(tables['fold_metrics.csv'], protocol)
    template = [{'target': str(target),
                 'family': str(target).rsplit('_', 1)[-1] if str(target).rsplit('_', 1)[-1] in ('A', 'F') else str(target).split('_')[0],
                 'constructed_grade': None, 'lower': None, 'upper': None,
                 'support_source': 'NA_no_supervised_response',
                 'status': 'unidentifiable_without_supervision_or_new_validated_template'}
                for target in unsupported]
    if not template:
        template = [{'target': None, 'family': family, 'constructed_grade': None,
                     'lower': None, 'upper': None, 'support_source': 'NA_missing_template_identity',
                     'status': 'No named unsupervised A/F identity list supplied; not a new observed target'}
                    for family in ('A', 'F')]
    tables['unsupported_af_template.csv'] = template
    summary = {'protocol_id': protocol['id'], 'n_rows': n, 'n_features': len(data['features']),
        'n_targets': len(data['targets']), 'features': list(data['features']), 'targets': list(data['targets']),
        'primary_metric': 'Equal outer-fold mean of target-macro RMSE / outer-train population SD',
        'primary_macro_nrmse': primary, 'promotion': promotion,
        'external_validation': False, 'significance_claim': False,
        'historical_scientific_results_used': False, 'raw_0_6_recovered': False,
        'chemical_anchor_identity_validated': False,
        'label_scale': 'Processed continuous responses; original raw 0-6 is not identified',
        'constructs': ['proper_Y_midrank_ECDF_times_6', 'proper_Y_quantile_.05_.5_.95_to_0_3_6_hypothesis'],
        'unsupported_targets': list(unsupported), 'unsupported_identity_list_supplied': bool(unsupported),
        'complete_unsupervised_card_template_available': False,
        'card_template_missing_statement': 'Only frozen named missing-supervision entries are listed; no complete official >50-dimensional card identity/anchor template is supplied here. Every other unsupervised A/F dimension remains NA, not silently generated.',
        'ood_fit_role': 'proper_X_only',
        'ood_overall_acceptance_rate': float(np.mean([r['accepted'] for r in tables['ood.csv']])),
        'ood_interpretation': 'Unsupervised training-support screen, not validated OOD accuracy. All-sample error retained; accepted metrics are selective, never overall gains.',
        'deployment_selected': ds['selected'], 'deployment_inner_macro_nrmse': ds['scores'],
        'deployment_description': 'Fresh all-row 3-fold selection/refit; in-sample description only, no deployment calibration or grade guarantee.',
        'delivery_tiers': {'tier1': 'Supervised processed prediction and marginal interval',
                           'tier2': 'Two explicitly assumed constructed 0-6 scales; OOD delivery withheld',
                           'tier3': 'Unsupervised A/F remains NA; template/identity missing statement'},
        'warnings_count': len(log), 'input_hashes': data.get('input_hashes', {}),
        'limitations': ['Same already-explored 250-beer source; no new external evidence.',
            'Outer folds never select the deployment candidate; fixed inner macro NRMSE only.',
            'Target-wise conformal intervals are neither simultaneous nor style-conditional.',
            'Quantile anchor locations/levels are assumptions, not new validation of 14 physical anchors.',
            'ECDF/quantile mappings depend on fitting sample and can disagree by multiple grades.',
            'No supervised response means NA, not imputed pseudo-labels; accepted subset can be easier.'],
        'deferred': list(protocol.get('deferred', []))}
    for filename, records in tables.items():
        _save_table(output/filename, records)
    save_json(output/'fit_parameters.json', audits)
    save_json(output/'ood_fit_parameters.json', guard_audits)
    save_json(output/'grade_support.json', grade_support)
    save_json(output/'card_template_status.json', {
        'supervised_targets': list(data['targets']), 'named_unsupported_targets': list(unsupported),
        'complete_unsupervised_card_template_available': False,
        'unlisted_unsupervised_AF': 'NA: identities and validated templates not supplied; not new pseudo-labels',
        'raw_0_6_recovered': False, 'new_physical_anchor_identity_validation': False})
    save_json(output/'warnings.json', log)
    save_json(output/'summary.json', summary)
    lines = ['# 统一 v3 Q1：内部稳健预测与分层构造', '',
        '不是新数据、外部验证或显著性结论；不读取历史科学结果作为输入。外测分数不选择模型。',
        '', '## 冻结候选，同折主指标', '', '| 模型 | 宏 NRMSE |', '|---|---:|']
    lines += ['| %s | %.10g |' % pair for pair in primary.items()]
    lines += ['', '每 inner train/outer train/proper 均独立重拟合稳健变换，再训练内median+indicator及X/Y StandardScaler。StyleMean仅诊断。',
        '主指标使用各层训练角色总体SD，先逐目标RMSE/SD再宏平均；五外折等权平均。原尺度JointET_leaf3为本轮同折基线。',
        '冻结内部工程屏障通过：%s；不得称统计显著或替换已有科学验证。' % promotion['passed'],
        '', '## proper / cal 与 OOD',
        'proper独立三折内选及拟合，区间中心来自它自身；cal仅用绝对残差精确阶次统计量定q。逐目标边际区间不保证同时/风格条件覆盖。',
        'OODGuard仅拟合proper X。全测试逐行保留score/threshold/is_ood；all与accepted误差、coverage、acceptance_rate并列，不能因拒绝难样本宣称总体改善。',
        '总体acceptance_rate=%.6g。无监督支持筛查不是经新外部OOD样本验证的检测准确率。' % summary['ood_overall_acceptance_rate'],
        '', '## 等级是显式构造假设，不是原分恢复',
        '监督层：processed连续预测/区间。构造层：仅用proper Y拟合midrank ECDF乘6，及训练quantile(.05,.5,.95)对应(0,3,6)的单调分段线性/尾部clip。重复knots合并并平均假设等级。',
        '整数等级按floor(g+0.5)截到0–6。保存两构造的中心/端点/宽度/整数跨度、等级差和跳变率；OOD样本保留诊断构造，但delivery_grade为NA。',
        '没有恢复原始0–6；未验证化学锚身份；旧14物理锚仅历史，不伪作本轮新验证。未监督A/F仍NA，单独模板说明缺失身份/监督，绝不补造标签。',
        '', '## 审计与限制',
        'roles/inner_roles/tuning/selection/fit_parameters完整记录角色、种子、训练内变换和学习参数；所有fit/predict警告局部审计并重发，非有限结果直接失败。',
        'oof/intervals/fit_predictions保留原processed尺度与角色；构造等级表单独标明假设来源，不混入预测误差主表。',
        '全样本部署内选只作描述，不建立无独立校准保留集的区间或新等级保证。',
        '数据量/同源探索限制仍在；低支持/常数目标与选择性拒绝不可包装成新科学有效性。']
    (output/'report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path)
    parser.add_argument('--output-dir', type=Path,
        default=Path(__file__).resolve().parents[1]/'results'/'unified_v3'/'q1')
    args = parser.parse_args(argv)
    result = run(load_dataset(args.data_dir), load_protocol(), args.output_dir)
    print('Unified Q1: deployment=%s; engineering screen=%s' %
          (result['deployment_selected'], result['promotion']['passed']))


if __name__ == '__main__':
    main()
