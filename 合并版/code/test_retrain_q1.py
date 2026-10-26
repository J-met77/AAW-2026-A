"""Q1 synthetic-only tests. Run this file, never the production retraining."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import warnings
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retrain_q1 as q1


def protocol():
    return {
        'id': 'synthetic-only',
        'roles': {'outer_seed': 17, 'outer_folds': 5, 'inner_folds': 3,
                  'inner_seed_offset': 1000, 'calibration_size': 10},
        'q1': {
            'selection_candidates': [{'id': 'Mean'}, {'id': 'Ridge_a1', 'alpha': 1.},
                                     {'id': 'JointET_leaf3', 'leaf': 3}],
            'forest': {'n_estimators': 3, 'max_features': .7, 'random_state': 17, 'n_jobs': 1},
            'target_sd_floor': 1e-12, 'tie_tolerance': 1e-12,
            'interval': {'alpha': .1},
            'promotion': {'relative_primary_improvement_vs_JointET_leaf3': .01,
                          'minimum_better_outer_folds': 4,
                          'max_worst_fold_relative_degradation': .02}},
        'deferred': ['new OOD', 'new grades']}


def dataset(n=60):
    rng = np.random.default_rng(71)
    x = rng.normal(size=(n, 5))
    x[0, 1] = np.nan
    y = np.column_stack([2*x[:, 0] + rng.normal(size=n)*.1,
                         np.full(n, 9.), 100*x[:, 2]])
    return {'x': pd.DataFrame(x, columns=list('abcde')), 'y': y,
            'styles': np.asarray(['a', 'b', 'c']*(n//3)), 'beer': np.arange(n)+101,
            'features': list('abcde'), 'targets': ['t1', 'constant', 'large'],
            'molecules': list('abcde'), 'input_hashes': {'synthetic': 'not-real-data'}}


def roles(data, protocol):
    from sklearn.model_selection import KFold
    out = []
    for f, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=17).split(data['x'])):
        out.append({'fold': f, 'train': tr, 'test': te, 'proper': tr[:-10], 'cal': tr[-10:]})
    return out


class Q1Tests(unittest.TestCase):
    def test_inner_metric_uses_inner_training_sd_and_macro_rmse(self):
        train = np.array([[0., 0.], [2., 20.]])
        truth = np.array([[2., 20.], [0., 0.]])
        pred = np.array([[1., 0.], [1., 0.]])
        expected = (1 + np.sqrt(200)/10)/2
        self.assertAlmostEqual(q1.macro_nrmse(truth, pred, train), expected)
        self.assertNotAlmostEqual(q1.macro_nrmse(truth, pred, train*10), expected)

    def test_style_unseen_uses_training_global_mean(self):
        model = q1.FoldModel({'id': 'StyleMean'}, protocol())
        model.fit(np.array([[0.], [1.], [2.]]), np.array([[1.], [3.], [8.]]),
                  np.array(['a', 'a', 'b']))
        result = model.predict(np.zeros((2, 1)), np.array(['a', 'unseen']))
        np.testing.assert_allclose(result[:, 0], [2., 4.])

    def test_conformal_order_statistic_and_too_small_calibration(self):
        residual = np.arange(1., 11.)[:, None]
        np.testing.assert_array_equal(q1.conformal_quantile(residual, .2), [9.])
        with self.assertRaises(ValueError):
            q1.conformal_quantile(np.ones((2, 1)), .1)

    def test_target_scaling_and_constant_are_inverted(self):
        d = dataset()
        for spec in [{'id': 'Ridge_a1', 'alpha': 1.}, {'id': 'JointET_leaf3', 'leaf': 3},
                     {'id': 'IndividualET_leaf3', 'leaf': 3}]:
            model = q1.FoldModel(spec, protocol()).fit(d['x'], d['y'], d['styles'])
            p = model.predict(d['x'], d['styles'])
            self.assertTrue(np.isfinite(p).all())
            np.testing.assert_allclose(p[:, 1], 9., atol=1e-12)
            np.testing.assert_allclose(model.target_scaler.mean_, d['y'].mean(axis=0))
            self.assertEqual(model.target_scaler.scale_[1], 1.)
            self.assertGreater(np.std(p[:, 2]), 10.)

    def test_test_labels_cannot_influence_selection(self):
        d = dataset()
        tr = np.arange(40)
        a = q1.inner_select(d, tr, protocol(), 'outer', 0)
        changed = copy.deepcopy(d)
        changed['y'][40:] = 1e12
        b = q1.inner_select(changed, tr, protocol(), 'outer', 0)
        self.assertEqual(a['selected'], b['selected'])
        pd.testing.assert_frame_equal(pd.DataFrame(a['tuning']), pd.DataFrame(b['tuning']),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
        for row in a['roles']:
            self.assertLess(row['row'], 40)

    def test_proper_selection_ignores_cal_and_test_labels(self):
        d = dataset()
        r = roles(d, protocol())[0]
        a = q1.inner_select(d, r['proper'], protocol(), 'proper', 0)
        changed = copy.deepcopy(d)
        changed['y'][np.r_[r['cal'], r['test']]] += 1e8
        b = q1.inner_select(changed, r['proper'], protocol(), 'proper', 0)
        pd.testing.assert_frame_equal(pd.DataFrame(a['tuning']), pd.DataFrame(b['tuning']),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
        self.assertEqual(a['seed'], 17 + 1000 + 100000)
        q1.validate_roles(roles(d, protocol()), len(d['x']))
        bad = copy.deepcopy(roles(d, protocol()))
        bad[0]['cal'][0] = bad[0]['test'][0]
        with self.assertRaises(ValueError):
            q1.validate_roles(bad, len(d['x']))

    def test_nonfinite_predictions_or_responses_fail(self):
        d = dataset()
        d['y'][0, 0] = np.nan
        with self.assertRaises(ValueError):
            q1.FoldModel({'id': 'Mean'}, protocol()).fit(d['x'], d['y'], d['styles'])
        with self.assertRaises(ValueError):
            q1.macro_nrmse(np.ones((2, 1)), np.full((2, 1), np.inf), np.ones((3, 1)))

    def test_ridge_primal_and_dual_match_augmented_least_squares(self):
        from scipy.linalg import lstsq
        rng = np.random.default_rng(19)
        alpha = 10.
        for n, p in [(20, 4), (8, 12)]:
            x = rng.normal(size=(n, p))
            y = rng.normal(size=(n, 3))*np.array([1., 40., .1])+np.array([2., -3., 9.])
            model = q1.FoldModel({'id': 'Ridge_a10', 'alpha': alpha}, protocol()).fit(
                x, y, np.repeat('a', n))
            z = model.x_scaler.transform(model.imputer.transform(x))
            t = model.target_scaler.transform(y)
            zm, tm = z.mean(axis=0), t.mean(axis=0)
            coef = lstsq(np.vstack([z-zm, np.sqrt(alpha)*np.eye(p)]),
                         np.vstack([t-tm, np.zeros((p, 3))]))[0]
            expected = model.target_scaler.inverse_transform(
                np.einsum('ij,jk->ik', z-zm, coef)+tm)
            np.testing.assert_allclose(model.predict(x, np.repeat('a', n)), expected,
                                       rtol=1e-11, atol=1e-11)

    def test_missing_imputation_and_target_scales_are_training_only(self):
        x = np.array([[1., np.nan], [3., np.nan], [np.nan, np.nan]])
        y = np.array([[0., 5.], [2., 5.], [4., 5.]])
        model = q1.FoldModel({'id': 'Ridge_a1', 'alpha': 1.}, protocol()).fit(
            x, y, np.array(['a', 'a', 'b']))
        np.testing.assert_allclose(model.imputer.statistics_, [2., 0.])
        np.testing.assert_array_equal(model.imputer.indicator_.features_, [0, 1])
        self.assertTrue(np.isfinite(model.predict(np.array([[1e4, 9.]]), ['unseen'])).all())
        np.testing.assert_allclose(model.target_scaler.mean_, [2., 5.])
        np.testing.assert_allclose(model.metric_sd, [np.sqrt(8/3), 1e-12])
        np.testing.assert_allclose(model.imputer.statistics_, [2., 0.])

    def test_tie_order_and_style_mean_exclusion(self):
        d = dataset()
        d['y'][:] = 7.
        p = protocol()
        result = q1.inner_select(d, np.arange(40), p, 'outer', 0)
        self.assertEqual(result['selected'], 'Mean')
        p['q1']['selection_candidates'].append({'id': 'StyleMean'})
        with self.assertRaises(ValueError):
            q1.inner_select(d, np.arange(40), p, 'outer', 0)

    def test_tie_tolerance_is_relative_to_global_minimum(self):
        d = dataset()
        scores = [1., 1.-.75e-12, 1.-1.5e-12]*3
        with patch.object(q1, 'macro_nrmse', side_effect=scores):
            result = q1.inner_select(d, np.arange(40), protocol(), 'outer', 0)
        self.assertEqual(result['selected'], 'Ridge_a1')

    def test_fit_warning_is_logged_and_reemitted(self):
        log = []
        def warning_operation():
            warnings.warn('synthetic fit warning', RuntimeWarning)
            return 1.
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            value = q1._warn_call('fit', log, {'context': 'synthetic'}, warning_operation)
        self.assertEqual(value, 1.)
        self.assertEqual(len(caught), 1)
        self.assertEqual(log[0]['operation'], 'fit')
        self.assertEqual(log[0]['category'], 'RuntimeWarning')

    def test_full_interval_center_ignores_calibration_and_test_labels(self):
        d = dataset()
        r = roles(d, protocol())[0]
        changed = copy.deepcopy(d)
        changed['y'][np.r_[r['cal'], r['test']]] += 1e3
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            with patch.object(q1, 'build_outer_roles', roles):
                q1.run(d, protocol(), first)
                q1.run(changed, protocol(), second)
            a = pd.read_csv(Path(first)/'intervals.csv.gz').query('fold == 0')
            b = pd.read_csv(Path(second)/'intervals.csv.gz').query('fold == 0')
            self.assertEqual(a['proper_selected'].tolist(), b['proper_selected'].tolist())
            np.testing.assert_allclose(a['center'], b['center'], rtol=1e-12, atol=1e-12)
            self.assertGreater(np.max(np.abs(a['q']-b['q'])), 100.)
            oof = pd.read_csv(Path(first)/'oof.csv.gz')
            selector = oof.query('fold == 0 and model == "Selector"')
            self.assertGreater(np.max(np.abs(a['center'].to_numpy()-selector['predicted'].to_numpy())), 1e-5)

    def test_protected_output_directory_is_rejected_before_fit(self):
        with self.assertRaises(ValueError):
            q1.run(dataset(), protocol(), Path(q1.__file__).parent)

    def test_nonempty_output_is_rejected_before_any_fitting(self):
        with tempfile.TemporaryDirectory() as directory:
            sentinel = Path(directory)/'prior-run-marker.txt'
            sentinel.write_text('must remain unchanged', encoding='utf-8')
            with patch.object(q1, 'build_outer_roles', roles), patch.object(
                    q1.FoldModel, 'fit', side_effect=AssertionError('fit must not start')) as fit:
                with self.assertRaisesRegex(ValueError, 'nonempty'):
                    q1.run(dataset(), protocol(), directory)
                fit.assert_not_called()
            self.assertEqual(sentinel.read_text(encoding='utf-8'), 'must remain unchanged')
            self.assertEqual(list(Path(directory).iterdir()), [sentinel])

    def test_output_symlink_protection_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/'output'
            output.mkdir()
            (output/'escape').symlink_to(Path(directory)/'elsewhere')
            with patch.object(q1.FoldModel, 'fit', side_effect=AssertionError('fit must not start')) as fit:
                with self.assertRaisesRegex(ValueError, 'symlink'):
                    q1.run(dataset(), protocol(), output)
                fit.assert_not_called()

    def test_run_writes_complete_finite_artifacts_using_synthetic_only(self):
        d = dataset()
        with tempfile.TemporaryDirectory() as directory, patch.object(q1, 'build_outer_roles', roles):
            output = Path(directory)/'new-run'
            self.assertFalse(output.exists())
            result = q1.run(d, protocol(), output)
            self.assertFalse(result['external_validation'])
            self.assertIn('promotion', result)
            for name in ['roles.csv', 'inner_roles.csv', 'tuning.csv', 'selection.csv',
                         'fold_metrics.csv', 'target_metrics.csv', 'style_metrics.csv',
                         'oof.csv.gz', 'intervals.csv.gz', 'interval_metrics.csv', 'fit_predictions.csv.gz',
                         'fit_parameters.json', 'warnings.json', 'summary.json', 'report.md']:
                self.assertTrue((output/name).is_file(), name)
            oof = pd.read_csv(output/'oof.csv.gz')
            self.assertEqual(len(oof[oof['model'] == 'Selector']), len(d['x'])*3)
            macro_by_fold = []
            for fold in range(5):
                part = oof.query('model == "Selector" and fold == @fold')
                per_target = []
                for _, target in part.groupby('target'):
                    per_target.append(np.sqrt(np.mean(target['residual']**2))/target['training_sd'].iloc[0])
                macro_by_fold.append(np.mean(per_target))
            self.assertAlmostEqual(np.mean(macro_by_fold), result['primary_macro_nrmse']['Selector'])
            audit = json.loads((output/'fit_parameters.json').read_text())
            deployment = [row for row in audit if row['context'] == 'deployment']
            self.assertEqual(len(deployment), 1)
            self.assertEqual(deployment[0]['n_train'], len(d['x']))
            self.assertFalse((output/'deployment_model.joblib').exists())
            intervals = pd.read_csv(output/'intervals.csv.gz')
            self.assertTrue(np.all(intervals['lower'] <= intervals['center']))
            self.assertTrue(np.all(intervals['upper'] >= intervals['center']))
            json.loads((output/'summary.json').read_text())


if __name__ == '__main__':
    unittest.main()
