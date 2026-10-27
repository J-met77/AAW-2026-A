"""Synthetic-only tests for frozen unified-v3 Q1; never launch real training."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unified_q1 as q1


def protocol():
    return {'id': 'synthetic-unified-v3',
            'roles': {'outer_seed': 17, 'outer_folds': 5, 'inner_folds': 3,
                      'inner_seed_offset': 1000, 'calibration_size': 10},
            'q1': {'selection_candidates': [
                {'id': 'Mean', 'base_id': 'Mean', 'transform': 'identity'},
                {'id': 'JointET_leaf3', 'base_id': 'JointET_leaf3', 'leaf': 3, 'transform': 'identity'},
                {'id': 'AsinhRidge_a1000', 'base_id': 'Ridge_a1000', 'alpha': 1000., 'transform': 'asinh'}],
                'forest': {'n_estimators': 2, 'max_features': .7, 'random_state': 17, 'n_jobs': 1},
                'target_sd_floor': 1e-12, 'tie_tolerance': 1e-12,
                'interval': {'alpha': .1},
                'promotion': {'relative_primary_improvement_vs_JointET_leaf3': .01,
                              'minimum_better_outer_folds': 4,
                              'max_worst_fold_relative_degradation': .02},
                'grade': {'methods': ['ecdf_midrank', 'quantile_hypothesis'],
                          'unsupported_targets': ['A_missing', 'F_missing']}}}


def dataset(n=60):
    rng = np.random.default_rng(9)
    x = rng.normal(size=(n, 6))
    x[0, 2] = np.nan
    x[-1, 0] = 1000.
    y = np.column_stack([2*x[:, 1]+rng.normal(size=n)*.2, np.full(n, 4.),
                         x[:, 4]*80+rng.normal(size=n)])
    return {'x': pd.DataFrame(x, columns=list('abcdef')), 'y': y,
            'styles': np.array(['a', 'b', 'c']*(n//3)), 'beer': np.arange(n)+101,
            'features': list('abcdef'), 'targets': ['A_one', 'F_constant', 'T_large'],
            'molecules': list('abcdef'), 'input_hashes': {'synthetic': 'fixture'}}


def roles(data, protocol):
    from sklearn.model_selection import KFold
    return [{'fold': f, 'train': tr, 'test': te, 'proper': tr[:-10], 'cal': tr[-10:]}
            for f, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=17).split(data['x']))]


class UnifiedQ1Tests(unittest.TestCase):
    def test_predictor_all_eight_specs_and_target_scale(self):
        d = dataset()
        specs = [
            {'id': 'Mean'}, {'id': 'JointET_leaf3', 'leaf': 3},
            {'id': 'IndividualET_leaf3', 'leaf': 3},
            *[{'id': 'AsinhRidge_a%d' % a, 'alpha': a} for a in (10, 100, 1000)],
            {'id': 'WinsorRidge_a1000', 'alpha': 1000},
            {'id': 'AsinhJointET_leaf3', 'leaf': 3}]
        for spec in specs:
            model = q1.Predictor(spec, protocol()).fit(d['x'], d['y'], d['styles'])
            prediction = model.predict(d['x'], d['styles'])
            self.assertTrue(np.isfinite(prediction).all(), spec)
            np.testing.assert_allclose(prediction[:, 1], 4., atol=1e-12)
            self.assertIn('transform', model.audit())

    def test_transform_fits_only_inner_training_and_preserves_nan(self):
        d = dataset()
        observed = []
        real_fit = q1.RobustTransform.fit
        def spy(transform, x):
            observed.append(np.asarray(x).copy())
            return real_fit(transform, x)
        with patch.object(q1.RobustTransform, 'fit', spy):
            q1.fit_selected(d, np.arange(40), protocol(), {'context': 'proper', 'fold': 2})
        self.assertTrue(observed)
        self.assertTrue(all(np.nanmax(a[:, 0]) < 1000 for a in observed))
        self.assertTrue(all(len(a) <= 40 for a in observed))
        model = q1.Predictor({'id': 'AsinhRidge_a10', 'alpha': 10}, protocol())
        model.fit(d['x'].iloc[:40], d['y'][:40], d['styles'][:40])
        transformed = model.transform.transform(d['x'].iloc[:40])
        self.assertTrue(np.isnan(np.asarray(transformed)[0, 2]))

    def test_proper_fit_selected_does_not_use_outside_labels(self):
        d = dataset()
        changed = copy.deepcopy(d)
        changed['y'][40:] += 1e6
        a, sa = q1.fit_selected(d, np.arange(40), protocol(), {'context': 'proper', 'fold': 1})
        b, sb = q1.fit_selected(changed, np.arange(40), protocol(), {'context': 'proper', 'fold': 1})
        self.assertEqual(sa['selected'], sb['selected'])
        self.assertEqual(sa['seed'], 17+1000+1+100000)
        pd.testing.assert_frame_equal(pd.DataFrame(sa['tuning']), pd.DataFrame(sb['tuning']),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(a.predict(d['x'], d['styles']), b.predict(d['x'], d['styles']))
        self.assertTrue(all(row['row'] < 40 for row in sa['roles']))

    def test_inner_scores_use_inner_train_sd_and_global_tie_rule(self):
        d = dataset()
        _, info = q1.fit_selected(d, np.arange(40), protocol(), 'proper')
        tr = [row['row'] for row in info['roles']
              if row['inner_fold'] == 0 and row['role'] == 'inner_train']
        expected = np.maximum(np.std(d['y'][tr], axis=0), 1e-12)
        for record in info['tuning']:
            if record['inner_fold'] == 0:
                j = d['targets'].index(record['target'])
                self.assertAlmostEqual(record['training_sd'], expected[j])
                self.assertAlmostEqual(record['nrmse'], record['rmse']/expected[j])
        scores = [1., 1.-.75e-12, 1.-1.5e-12]*3
        with patch.object(q1, 'macro_nrmse', side_effect=scores):
            _, tied = q1.fit_selected(d, np.arange(40), protocol(), 'proper')
        self.assertEqual(tied['selected'], 'JointET_leaf3')

    def test_feature_order_and_invalid_selection_indices_fail(self):
        d = dataset()
        model = q1.Predictor({'id': 'AsinhRidge_a10'}, protocol()).fit(d['x'], d['y'], d['styles'])
        with self.assertRaises(ValueError):
            model.predict(d['x'].loc[:, list('fedcba')], d['styles'])
        with patch.object(q1.Predictor, 'fit', side_effect=AssertionError('must not fit')) as fit:
            for indices in [[0, 0, 1], [-1, 0, 1], [0, 1, 999], [0., 1., 2.]]:
                with self.assertRaises(ValueError):
                    q1.fit_selected(d, np.asarray(indices), protocol(), 'proper')
            fit.assert_not_called()

    def test_empty_accepted_population_is_explicit_null_not_a_gain(self):
        d = dataset()
        te = np.arange(10)
        rows = q1._selective_rows(d, te, d['y'][te], d['y'][10:],
                                  d['y'][te]-1, d['y'][te]+1, np.zeros(10, bool),
                                  0, 'ProperSelector', 1e-12)
        accepted = [r for r in rows if r['population'] == 'accepted']
        self.assertEqual(len(accepted), 3)
        self.assertTrue(all(r['n_evaluated'] == 0 and r['rmse'] is None and
                            r['coverage'] is None and r['acceptance_rate'] == 0 for r in accepted))
        self.assertTrue(all(r['n_evaluated'] == 10 for r in rows if r['population'] == 'all'))
        json.dumps(rows, allow_nan=False)

    def test_style_unseen_fallback_and_no_diagnostic_selection(self):
        d = dataset()
        model = q1.Predictor({'id': 'StyleMean'}, protocol()).fit(d['x'], d['y'], d['styles'])
        prediction = model.predict(d['x'].iloc[:1], np.array(['unseen']))
        np.testing.assert_allclose(prediction[0], d['y'].mean(axis=0))
        p = protocol()
        p['q1']['selection_candidates'].append({'id': 'StyleMean'})
        with self.assertRaises(ValueError):
            q1.fit_selected(d, np.arange(40), p, 'proper')

    def test_ecdf_and_quantile_hypotheses_are_monotone_and_bounded(self):
        train_y = np.column_stack([np.arange(11.), np.full(11, 5.)])
        low = np.array([[-1., 4.], [0., 5.], [3., 5.]])
        center = low+np.array([2., 0.])
        high = center+np.array([4., 1.])
        results = q1.construct_grades(train_y, low, center, high)
        self.assertEqual(set(results), {'ecdf_midrank', 'quantile_hypothesis'})
        for value in results.values():
            self.assertTrue(np.all(value['lower'] <= value['center']))
            self.assertTrue(np.all(value['center'] <= value['upper']))
            self.assertTrue(np.all(value['lower'] >= 0))
            self.assertTrue(np.all(value['upper'] <= 6))
            self.assertTrue(np.isfinite(value['center']).all())
            self.assertFalse(value['raw_0_6_recovered'])
        # A constant empirical distribution maps its tied value to the midpoint.
        self.assertEqual(results['ecdf_midrank']['center'][1, 1], 3.)
        self.assertEqual(results['quantile_hypothesis']['center'][1, 1], 3.)

    def test_nonempty_output_rejected_before_fit(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory).resolve()/'marker').write_text('preserve')
            with patch.object(q1.Predictor, 'fit', side_effect=AssertionError('must not fit')) as fit:
                with self.assertRaises((ValueError, FileExistsError)):
                    q1.run(dataset(), protocol(), Path(directory).resolve())
                fit.assert_not_called()
            self.assertEqual((Path(directory).resolve()/'marker').read_text(), 'preserve')

    def test_nonfinite_response_and_interval_fail(self):
        d = dataset()
        d['y'][0, 0] = np.nan
        with self.assertRaises(ValueError):
            q1.Predictor({'id': 'Mean'}, protocol()).fit(d['x'], d['y'], d['styles'])
        with self.assertRaises(ValueError):
            q1.construct_grades(np.zeros((10, 1)), np.array([[0.]]),
                                np.array([[np.inf]]), np.array([[1.]]))

    def test_run_complete_artifacts_and_ood_fit_role(self):
        d = dataset()
        seen = []
        real_fit = q1.OODGuard.fit
        def spy(guard, x):
            seen.append(np.asarray(x).copy())
            return real_fit(guard, x)
        with tempfile.TemporaryDirectory() as directory, patch.object(q1, 'build_outer_roles', roles):
            with patch.object(q1.OODGuard, 'fit', spy):
                result = q1.run(d, protocol(), Path(directory).resolve()/'new-run')
            self.assertEqual(len(seen), 5)
            for recorded, role in zip(seen, roles(d, protocol())):
                np.testing.assert_allclose(recorded, d['x'].iloc[role['proper']], equal_nan=True)
            out = Path(directory).resolve()/'new-run'
            self.assertFalse(result['external_validation'])
            self.assertFalse(result['raw_0_6_recovered'])
            for name in ['roles.csv', 'inner_roles.csv', 'tuning.csv', 'selection.csv',
                         'fold_metrics.csv', 'target_metrics.csv', 'style_metrics.csv',
                         'oof.csv.gz', 'intervals.csv.gz', 'fit_predictions.csv.gz',
                         'interval_metrics.csv', 'ood.csv', 'selective_metrics.csv',
                         'constructed_grades.csv.gz', 'grade_sensitivity.csv',
                         'unsupported_af_template.csv', 'fit_parameters.json',
                         'summary.json', 'warnings.json', 'report.md']:
                self.assertTrue((out/name).is_file(), name)
            ood = pd.read_csv(out/'ood.csv')
            self.assertEqual(len(ood), len(d['x']))
            metrics = pd.read_csv(out/'selective_metrics.csv')
            self.assertEqual(set(metrics['population']), {'all', 'accepted'})
            self.assertTrue((metrics.query('population == "all"')['acceptance_rate'] <= 1).all())
            grades = pd.read_csv(out/'constructed_grades.csv.gz')
            self.assertEqual(len(grades), len(d['x'])*len(d['targets'])*2)
            self.assertTrue((grades['support_role'] == 'proper').all())
            template = pd.read_csv(out/'unsupported_af_template.csv')
            self.assertEqual(set(template['target']), {'A_missing', 'F_missing'})
            self.assertTrue(template['constructed_grade'].isna().all())
            json.dumps(result, allow_nan=False)

    def test_cal_test_perturbation_changes_q_not_proper_centers_or_ood(self):
        d = dataset()
        first_role = roles(d, protocol())[0]
        changed = copy.deepcopy(d)
        changed['y'][np.r_[first_role['cal'], first_role['test']]] += 1000.
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            with patch.object(q1, 'build_outer_roles', roles):
                q1.run(d, protocol(), Path(a).resolve())
                q1.run(changed, protocol(), Path(b).resolve())
            ia = pd.read_csv(Path(a)/'intervals.csv.gz').query('fold == 0')
            ib = pd.read_csv(Path(b)/'intervals.csv.gz').query('fold == 0')
            np.testing.assert_allclose(ia['center'], ib['center'], rtol=1e-12, atol=1e-12)
            self.assertGreater(np.max(np.abs(ia['q']-ib['q'])), 100.)
            oa = pd.read_csv(Path(a)/'ood.csv').query('fold == 0')
            ob = pd.read_csv(Path(b)/'ood.csv').query('fold == 0')
            pd.testing.assert_frame_equal(oa, ob)


if __name__ == '__main__':
    unittest.main()
