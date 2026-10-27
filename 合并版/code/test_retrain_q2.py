"""Synthetic-only contract and leakage tests for Q2 v2. No official data read."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import retrain_q2 as q2


def synthetic():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(24, 6))
    x[1, 2] = np.nan
    x[:, 5] = 1
    y = np.column_stack((2 * x[:, 0] + rng.normal(size=24) * .1,
                         -x[:, 1] + rng.normal(size=24) * .1))
    return x, y, np.array(['a'] * 10 + ['b'] * 10 + ['c'] * 3 + ['singleton'])


class Q2SyntheticTests(unittest.TestCase):
    def test_ties_constants_and_finite_ranking(self):
        x, y, styles = synthetic()
        fit = q2.fit_ranking(np.ones_like(x), np.ones_like(y), styles)
        np.testing.assert_array_equal(fit['tops']['consensus'][:, 0], [0, 1, 2])
        for key in ('adjusted', 'beta', 'correlation', 'meanrank'):
            self.assertTrue(np.isfinite(fit[key]).all())
        np.testing.assert_array_equal(fit['adjusted'], 0)
        np.testing.assert_array_equal(q2.ordinal_desc(np.array([[1., 0], [1., 0], [0., 0]])),
                                      [[1, 1], [2, 2], [3, 3]])

    def test_local_missing_medians_constants_and_invalid_infinity(self):
        x = np.array([[np.nan, 2., 7.], [np.nan, 4., 7.], [np.nan, np.nan, 7.]])
        filled, med = q2.median_fill(x)
        np.testing.assert_array_equal(med, [0., 3., 7.])
        np.testing.assert_array_equal(filled[:, 0], 0.)
        self.assertTrue(np.isfinite(q2.rankz(x)).all())
        with self.assertRaises(ValueError):
            q2.median_fill(np.array([[np.inf]]))

    def test_joint_permutation_singleton_and_target_dependence(self):
        styles = np.array(['a', 'a', 'a', 'b'])
        y = np.column_stack((np.arange(4), np.arange(4) * 10 + 2))
        permuted, indices = q2.joint_style_permutation(y, styles, np.random.default_rng(1))
        np.testing.assert_array_equal(permuted[:, 1], permuted[:, 0] * 10 + 2)
        np.testing.assert_array_equal(permuted[-1], y[-1])
        self.assertEqual(indices[-1], 3)
        self.assertEqual(set(indices[:3]), {0, 1, 2})

    def test_p_plus_one_and_global_bh(self):
        obs = np.array([[.5, .8], [.2, .1]])
        null = np.array([[[.5, .7], [.3, 0]], [[.4, .9], [0, .1]], [[.6, .1], [.2, 0]]])
        p, counts = q2.permutation_pvalues(obs, null)
        np.testing.assert_array_equal(counts, [[2, 1], [2, 1]])
        np.testing.assert_allclose(p, [[.75, .5], [.75, .5]])
        np.testing.assert_allclose(q2.bh_adjust(np.array([[.01, .04], [.03, 1.]])),
                                   [[.04, .05333333333333334], [.05333333333333334, 1.]])

    def test_numeric_out_of_sample_training_only(self):
        x, y, styles = synthetic()
        model = q2.NumericStyleRidge(25).fit(x[:20], y[:20], styles[:20])
        test = np.array([[np.nan, 100., -3, 5, 6, 1], [2, -4, 8, 1, 3, 1.]])
        ss = np.array(['a', 'unknown'])
        transformed = model.transform(test, ss)
        expected = (np.where(np.isnan(test), model.median_, test) - model.mean_) / model.scale_
        expected[0] -= model.style_x_['a']
        expected[1] -= model.global_x_
        np.testing.assert_allclose(transformed, expected)
        first = model.predict(test[:1], ss[:1])
        np.testing.assert_allclose(first, model.predict(test, ss)[:1])
        empty = q2.NumericStyleRidge(25).fit(x[:20, :0], y[:20], styles[:20])
        np.testing.assert_allclose(empty.predict(x[20:, :0], styles[20:]),
                                   np.repeat(y[:20].mean(0)[None], 4, axis=0))
        self.assertTrue(np.isfinite(model.predict(test, ss)).all())

    def test_outer_groups_and_selection_do_not_read_test_xy(self):
        x, y, styles = synthetic()
        train, test = np.arange(20), np.arange(20, 24)
        role = {'fold': 1, 'train': train, 'test': test, 'proper': train[:16], 'cal': train[16:]}
        original = q2.fit_outer_fold(x, y, styles, role)
        changed_x, changed_y = x.copy(), y.copy()
        changed_x[test] = 123456
        changed_y[test] = -99999
        changed = q2.fit_outer_fold(changed_x, changed_y, styles, role)
        np.testing.assert_array_equal(original['tops'], changed['tops'])
        np.testing.assert_array_equal(original['labels'], changed['labels'])
        changed_y_only = q2.fit_outer_fold(x, changed_y, styles, role)
        for name in original['predictions']:
            np.testing.assert_allclose(original['predictions'][name], changed_y_only['predictions'][name])
        train_fit = q2.fit_ranking(x[train], y[train], styles[train])
        expected, _ = q2.complete_groups(train_fit['correlation'], .7)
        np.testing.assert_array_equal(original['labels'], expected)
        self.assertEqual(set(original['predictions']),
                         {'StyleMean', 'SelectedTop3', 'Top3GroupUnion', 'Full217', 'Full217MinusGroups'})
        for pred in original['predictions'].values():
            self.assertEqual(pred.shape, (4, 2))
            self.assertTrue(np.isfinite(pred).all())

    def test_fold_groups_are_rebuilt_not_full_x(self):
        rng = np.random.default_rng(8)
        x = rng.normal(size=(40, 4))
        x[:20, 1] = x[:20, 0]
        x[20:, 1] = -x[20:, 0]
        y = rng.normal(size=(40, 2))
        styles = np.repeat('a', 40)
        role = {'fold': 1, 'train': np.arange(20), 'test': np.arange(20, 40)}
        fold = q2.fit_outer_fold(x, y, styles, role)
        full = q2.fit_ranking(x, y, styles)
        full_labels, _ = q2.complete_groups(full['correlation'], .7)
        self.assertEqual(fold['labels'][0], fold['labels'][1])
        self.assertNotEqual(full_labels[0], full_labels[1])

    def test_output_rejects_nonempty_or_symlink_without_any_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            occupied = root / 'occupied'
            occupied.mkdir()
            marker = occupied / 'existing.txt'
            marker.write_text('preserve exactly', encoding='utf-8')
            with self.assertRaises(FileExistsError):
                q2.run({}, {}, occupied)
            self.assertEqual(marker.read_text(encoding='utf-8'), 'preserve exactly')
            self.assertEqual(list(occupied.iterdir()), [marker])

            empty = root / 'empty'
            empty.mkdir()
            linked_output = root / 'linked_output'
            linked_output.symlink_to(empty, target_is_directory=True)
            with self.assertRaises(ValueError):
                q2.run({}, {}, linked_output)
            self.assertEqual(list(empty.iterdir()), [])

            internal_link = root / 'internal_link'
            internal_link.mkdir()
            (internal_link / 'protocol_used.json').symlink_to(marker)
            with self.assertRaises(FileExistsError):
                q2.run({}, {}, internal_link)
            self.assertEqual(marker.read_text(encoding='utf-8'), 'preserve exactly')

            broken_output = root / 'broken_output'
            broken_output.symlink_to(root / 'does_not_exist', target_is_directory=True)
            with self.assertRaises(ValueError):
                q2.run({}, {}, broken_output)
            self.assertFalse((root / 'does_not_exist').exists())

    def test_small_run_keeps_all_pairs_nulls_and_strict_json(self):
        x, y, styles = synthetic()
        names = ['m%d' % i for i in range(x.shape[1])]
        data = {'x': pd.DataFrame(x, columns=names), 'y': y, 'styles': styles,
                'beer': np.arange(24), 'features': names, 'molecules': names,
                'targets': ['t0', 't1'], 'input_hashes': {'synthetic': 'only'}}
        protocol = {'id': 'synthetic-only', 'q2': {'ridge_alpha': 25., 'complete_link_threshold': .7,
                    'bootstrap': {'style_stratified': 3, 'ordinary_pairs': 2, 'seed': 1},
                    'null': {'permutations': 3, 'seed': 2},
                    'priority_screen': {'stratified_frequency_min': .5, 'fdr_max': .05}},
                    'q1': {'target_sd_floor': 1e-12}}
        roles = [{'fold': k + 1, 'train': np.setdiff1d(np.arange(24), z), 'test': z}
                 for k, z in enumerate(np.array_split(np.arange(24), 3))]
        with tempfile.TemporaryDirectory() as folder, patch.object(q2, 'build_outer_roles', return_value=roles):
            summary = q2.run(data, protocol, folder)
            pairs = pd.read_csv(Path(folder) / 'all_pairs.csv')
            top = pd.read_csv(Path(folder) / 'top3.csv')
            self.assertEqual(len(pairs), 12)
            self.assertEqual(len(top), 6)
            self.assertEqual(len(pd.read_csv(Path(folder) / 'bootstrap_selections.csv.gz')), 5 * 3 * 6)
            self.assertEqual(len(pd.read_csv(Path(folder) / 'oof_predictions.csv.gz')), 24 * 2 * 5)
            saved = json.loads((Path(folder) / 'summary.json').read_text())
            self.assertEqual(saved['permutable_sample_count'], 23)
            self.assertEqual(summary['all_pair_count'], 12)
            self.assertTrue((Path(folder) / 'report.md').is_file())
            fit = q2.fit_ranking(x, y, styles)
            for target_index, target_name in enumerate(data['targets']):
                actual = top.loc[top.target == target_name]
                np.testing.assert_array_equal(actual.feature_index.to_numpy(), fit['tops']['consensus'][:, target_index])
                np.testing.assert_array_equal(actual.consensus_rank.to_numpy(), [1, 2, 3])
            expected_screen = ((top.style_stratified_consensus_frequency >= .5)
                               & (top.bh_q <= .05)
                               & (top.selected_top3_mean_outer_nrmse < top.style_mean_outer_nrmse))
            np.testing.assert_array_equal(top.priority_screen, expected_screen)
            self.assertEqual(summary['priority_screen_count'], int(expected_screen.sum()))
            self.assertEqual(np.load(Path(folder) / 'null_statistics.npz')['absolute_correlation'].shape, (3, 6, 2))
            groups = pd.read_csv(Path(folder) / 'bootstrap_groups.csv.gz')
            self.assertEqual(len(groups), 5 * 6)
            # Exact OOF values suffice to independently recover every fold metric.
            predictions = pd.read_csv(Path(folder) / 'oof_predictions.csv.gz')
            metrics = pd.read_csv(Path(folder) / 'fold_target_errors.csv')
            for row in metrics.itertuples():
                subset = predictions[(predictions.fold == row.fold) & (predictions.target == row.target)
                                     & (predictions.model == row.model)]
                errors = subset.predicted_processed_y - subset.observed_processed_y
                self.assertAlmostEqual(np.sqrt(np.mean(errors ** 2)) / row.train_population_sd, row.nrmse)
            # mtime=0 gzip is byte-stable on exact synthetic replay.
            with tempfile.TemporaryDirectory() as replay:
                q2.run(data, protocol, replay)
                for filename in ('bootstrap_selections.csv.gz', 'bootstrap_draws.csv.gz',
                                 'null_selections.csv.gz', 'oof_predictions.csv.gz',
                                 'fold_target_style_errors.csv.gz', 'bootstrap_groups.csv.gz'):
                    self.assertEqual((Path(folder) / filename).read_bytes(), (Path(replay) / filename).read_bytes())
            for path in Path(folder).glob('*.csv*'):
                frame = pd.read_csv(path)
                numeric = frame.select_dtypes(include=[np.number])
                self.assertTrue(np.isfinite(numeric.to_numpy()).all(), path.name)


if __name__ == '__main__':
    unittest.main()
