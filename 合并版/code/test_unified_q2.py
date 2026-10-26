"""Synthetic-only v3 Q2 tests; never load official data or historical results."""
import copy
import hashlib
from itertools import permutations
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

import unified_q2 as q2
from retrain_q2 import fit_ranking, joint_style_permutation, NumericStyleRidge


def synthetic(n=30, p=7, t=3):
    rng = np.random.default_rng(42)
    x = rng.normal(size=(n, p))
    x[1, 2] = np.nan
    x[:, -1] = 5.
    y = rng.normal(size=(n, t))
    y[:, 0] += np.arcsinh(x[:, 0]) * 3
    if t > 1:
        y[:, 1] = 2 * y[:, 0] + .1 * y[:, 1]
    styles = np.array(['a'] * (n // 2) + ['b'] * (n - n // 2 - 1) + ['single'])
    return x, y, styles


def protocol():
    return {'id': 'synthetic-v3', 'scope': 'synthetic-only',
            'q2': {'ridge_alpha': 25., 'complete_link_threshold': .7,
                   'transform': 'asinh',
                   'bootstrap': {'style_stratified': 3, 'ordinary_pairs': 2, 'seed': 12},
                   'null': {'permutations': 17, 'seed': 15, 'audit_n': 5, 'comparison_atol': 1e-12},
                   'descriptive_null': {'permutations': 3, 'seed': 18},
                   'priority_screen': {'stratified_frequency_min': .5, 'fdr_max': .05}}}


class UnifiedQ2Tests(unittest.TestCase):
    def test_stream_counts_plus_one_bh_and_digest_replay(self):
        x, y, styles = synthetic()
        result = q2.permutation_evidence(x, y, styles, B=13, seed=3, audit_n=13)
        audit = result['audit_statistics']
        observed = result['observed_absolute']
        np.testing.assert_array_equal(observed, np.abs(fit_ranking(x, y, styles)['adjusted']))
        counts = np.sum(audit >= observed[None] - result['comparison_atol'], axis=0)
        np.testing.assert_array_equal(result['counts'], counts)
        np.testing.assert_array_equal(result['p'], (1 + counts) / 14.)
        np.testing.assert_array_equal(result['q'], q2.bh_adjust(result['p']))
        digest = hashlib.sha256(np.asarray(audit, dtype='<f8').tobytes(order='C')).hexdigest()
        self.assertEqual(digest, result['digest'])
        again = q2.permutation_evidence(x, y, styles, B=13, seed=3, audit_n=2)
        self.assertEqual(again['digest'], result['digest'])
        np.testing.assert_array_equal(again['counts'], result['counts'])
        self.assertEqual(again['audit_statistics'].shape, (2, x.shape[1], y.shape[1]))
        self.assertGreaterEqual(result['p'].min(), 1 / 14.)

    def test_roundoff_tied_nulls_count_conservatively_and_digest_is_unchanged(self):
        x = np.array([[3.], [0.], [0.]])
        y = np.array([[0.], [0.], [3.]])
        styles = np.repeat('a', 3)
        tied = q2.permutation_evidence(x, y, styles, B=200, seed=17, audit_n=200)
        np.testing.assert_array_equal(tied['counts'], [[200]])
        np.testing.assert_array_equal(tied['p'], [[1.]])
        self.assertEqual(tied['comparison_atol'], 1e-12)
        self.assertEqual(tied['comparison_rule'], 'absolute >= observed_absolute - comparison_atol')
        strict = q2.permutation_evidence(x, y, styles, B=200, seed=17, audit_n=200, comparison_atol=0.)
        self.assertEqual(tied['digest'], strict['digest'])
        np.testing.assert_array_equal(tied['audit_statistics'], strict['audit_statistics'])
        self.assertGreaterEqual(int(tied['counts'][0, 0]), int(strict['counts'][0, 0]))
        for bad in (-1e-12, float('nan'), float('inf'), True):
            with self.assertRaises(ValueError):
                q2.permutation_evidence(x, y, styles, B=2, seed=17, comparison_atol=bad)

    def test_short_budget_counts_match_exact_integer_rank_ties(self):
        x = np.array([1, 4, 0, 4, 3, 4, 2])
        y = np.array([1, 3, 0, 1, 1, 3, 1])
        def integer_centered_twice_rank(values):
            ranks2 = np.array([2 * np.sum(values < value) + np.sum(values == value) + 1
                               for value in values], dtype=np.int64)
            return len(values) * ranks2 - np.sum(ranks2)
        xr, yr = integer_centered_twice_rank(x), integer_centered_twice_rank(y)
        observed = abs(int(np.sum(xr * yr)))
        # Norms are permutation invariant, so integer cross products compare
        # exactly without any floating ranks/correlation or tie tolerance.
        rng = np.random.default_rng(20262027)
        B, exact_count = 2000, 0
        for _ in range(B):
            indices = rng.permutation(np.arange(len(y)))
            exact_count += abs(int(np.sum(xr * yr[indices]))) >= observed
        result = q2.permutation_evidence(x[:, None], y[:, None], np.repeat('a', 7),
                                         B=B, seed=20262027, audit_n=2)
        np.testing.assert_array_equal(result['counts'], [[exact_count]])
        np.testing.assert_array_equal(result['p'], [[(1 + exact_count) / (B + 1)]])
        self.assertEqual(result['audit_statistics'].shape, (2, 1, 1))
        exhaustive_count = sum(abs(int(np.sum(xr * yr[list(indices)]))) >= observed
                               for indices in permutations(range(7)))
        self.assertEqual(exhaustive_count, 288)
        self.assertAlmostEqual(exhaustive_count / 5040., .05714285714285714, places=15)

    def test_cached_rank_residual_permutation_equals_full_refit(self):
        x, y, styles = synthetic()
        # Ties, missing predictors, dependent targets, constants and singleton.
        y[:5, 0] = 1
        y[:, -1] = 4
        result = q2.permutation_evidence(x, y, styles, B=9, seed=2, audit_n=9)
        rng = np.random.default_rng(2)
        for i in range(9):
            permuted, indices = joint_style_permutation(y, styles, rng)
            np.testing.assert_array_equal(result['audit_indices'][i], indices)
            self.assertEqual(indices[-1], len(styles) - 1)
            np.testing.assert_array_equal(permuted, y[indices])
            refit = fit_ranking(x, permuted, styles)
            np.testing.assert_allclose(result['audit_statistics'][i], np.abs(refit['adjusted']), atol=1e-14, rtol=1e-12)
        np.testing.assert_array_equal(result['p'][-1], 1.)
        np.testing.assert_array_equal(result['p'][:, -1], 1.)

    def test_ties_constants_singletons_and_invalid_budget(self):
        result = q2.permutation_evidence(np.ones((5, 4)), np.ones((5, 2)),
                                         np.array(['a', 'a', 'b', 'b', 'single']), B=7, seed=1)
        np.testing.assert_array_equal(result['counts'], 7)
        np.testing.assert_array_equal(result['p'], 1.)
        np.testing.assert_array_equal(result['q'], 1.)
        for invalid in (0, -1, 1.5, True):
            with self.assertRaises(ValueError):
                q2.permutation_evidence(np.ones((5, 4)), np.ones((5, 2)), np.repeat('a', 5), B=invalid, seed=1)
        np.testing.assert_allclose(q2.bh_adjust(np.array([[.01, .04], [.03, 1.]])),
                                   [[.04, .05333333333333334], [.05333333333333334, 1.]])

    def test_robust_numeric_training_only_and_unknown_global_fallback(self):
        x, y, styles = synthetic()
        model = q2.RobustStyleRidge(25.).fit(x[:20], y[:20], styles[:20])
        test = x[20:].copy()
        ss = styles[20:]
        np.testing.assert_allclose(model.predict(test[:1], ss[:1]), model.predict(test, ss)[:1])
        transformed = model.robust_.transform(test)
        expected = NumericStyleRidge(25.).fit(model.robust_.transform(x[:20]), y[:20], styles[:20])
        np.testing.assert_allclose(model.predict(test, ss), expected.predict(transformed, ss))
        np.testing.assert_allclose(model.robust_.transform(test[:1]), model.robust_.transform(test)[:1])
        self.assertTrue(np.isnan(model.robust_.transform(x[:3]))[1, 2])
        zero = q2.RobustStyleRidge(25.).fit(x[:20, :0], y[:20], styles[:20])
        np.testing.assert_allclose(zero.predict(test[-1:, :0], np.array(['unknown'])), y[:20].mean(0)[None])

    def test_outer_selection_groups_and_prediction_ignore_heldout_y(self):
        x, y, styles = synthetic()
        role = {'fold': 1, 'train': np.arange(20), 'test': np.arange(20, 30)}
        first = q2.fit_outer_fold(x, y, styles, role)
        changed = y.copy()
        changed[20:] = 1e5
        second = q2.fit_outer_fold(x, changed, styles, role)
        np.testing.assert_array_equal(first['tops'], second['tops'])
        np.testing.assert_array_equal(first['labels'], second['labels'])
        for name in q2.MODELS:
            np.testing.assert_array_equal(first['predictions'][name], second['predictions'][name])
            self.assertTrue(np.isfinite(first['predictions'][name]).all())
        mutated_x = x.copy()
        mutated_x[20:] = 1e6
        third = q2.fit_outer_fold(mutated_x, y, styles, role)
        np.testing.assert_array_equal(first['tops'], third['tops'])
        np.testing.assert_array_equal(first['labels'], third['labels'])

    def test_small_complete_run_retains_all_evidence_and_values(self):
        x, y, styles = synthetic()
        names = ['m%d' % i for i in range(x.shape[1])]
        data = {'x': pd.DataFrame(x, columns=names), 'y': y, 'styles': styles,
                'beer': np.arange(len(x)), 'molecules': names, 'features': names,
                'targets': ['t%d' % i for i in range(y.shape[1])], 'input_hashes': {'synthetic': 'only'}}
        roles = [{'fold': k + 1, 'train': np.setdiff1d(np.arange(len(x)), test), 'test': test}
                 for k, test in enumerate(np.array_split(np.arange(len(x)), 3))]
        spec = protocol()
        before = copy.deepcopy(spec)
        with tempfile.TemporaryDirectory() as folder, patch.object(q2, 'build_outer_roles', return_value=roles):
            # macOS /var is a symlink; common deliberately rejects ancestor links.
            folder = str(Path(folder).resolve())
            summary = q2.run(data, spec, folder)
            self.assertEqual(before, spec)
            self.assertEqual(summary['all_pair_count'], 21)
            self.assertEqual(summary['top3_count'], 9)
            self.assertEqual(summary['null_permutations'], 17)
            self.assertEqual(summary['descriptive_null_permutations'], 3)
            self.assertEqual(summary['permutable_sample_count'], 29)
            self.assertEqual(summary['numeric_transform'], 'asinh')
            json.dumps(summary, allow_nan=False)
            saved = json.loads((Path(folder) / 'summary.json').read_text())
            self.assertEqual(saved['null_stream_sha256'], summary['null_stream_sha256'])
            metadata = json.loads((Path(folder) / 'permutation_metadata.json').read_text())
            self.assertEqual(metadata['comparison_atol'], 1e-12)
            self.assertEqual(metadata['comparison_rule'], 'absolute >= observed_absolute - comparison_atol')
            self.assertEqual(saved['null_comparison_atol'], 1e-12)
            pairs = pd.read_csv(Path(folder) / 'all_pairs.csv')
            tops = pd.read_csv(Path(folder) / 'top3.csv')
            self.assertEqual(len(pairs), 21)
            self.assertEqual(len(tops), 9)
            self.assertEqual(set(pairs.source_status), {'unknown'})
            np.testing.assert_array_equal(tops.consensus_rank, np.tile([1, 2, 3], 3))
            self.assertEqual(len(pd.read_csv(Path(folder) / 'bootstrap_draws.csv.gz')), 5 * len(x))
            self.assertEqual(len(pd.read_csv(Path(folder) / 'bootstrap_groups.csv.gz')), 5 * x.shape[1])
            oof = pd.read_csv(Path(folder) / 'oof_predictions.csv.gz')
            self.assertEqual(len(oof), len(x) * y.shape[1] * 5)
            errors = pd.read_csv(Path(folder) / 'fold_target_errors.csv')
            for (fold, target, model), rows in oof.groupby(['fold', 'target', 'model']):
                normalized = np.sqrt(np.mean((rows.predicted_processed_y - rows.observed_processed_y) ** 2)) / rows.train_population_sd.iloc[0]
                expected = errors[(errors.fold == fold) & (errors.target == target) & (errors.model == model)].nrmse.iloc[0]
                self.assertAlmostEqual(normalized, expected, places=12)
            audit = np.load(Path(folder) / 'null_audit.npz')
            self.assertEqual(audit['absolute_correlation'].shape, (5, 7, 3))
            full = np.load(Path(folder) / 'permutation_evidence.npz')
            np.testing.assert_array_equal(full['p'], (1 + full['counts']) / 18.)
            self.assertIn('249999', (Path(folder) / 'report.md').read_text())
            for path in list(Path(folder).glob('*.csv')) + list(Path(folder).glob('*.csv.gz')):
                numeric = pd.read_csv(path).select_dtypes(include=[np.number])
                self.assertTrue(np.isfinite(numeric.to_numpy()).all(), path.name)

    def test_training_groups_are_not_groups_of_full_x(self):
        rng = np.random.default_rng(8)
        x = rng.normal(size=(40, 4))
        x[:20, 1] = x[:20, 0]
        x[20:, 1] = -x[20:, 0]
        y, styles = rng.normal(size=(40, 2)), np.repeat('a', 40)
        result = q2.fit_outer_fold(x, y, styles,
                                   {'fold': 1, 'train': np.arange(20), 'test': np.arange(20, 40)})
        full_labels, _ = q2.complete_groups(fit_ranking(x, y, styles)['correlation'], .7)
        self.assertEqual(result['labels'][0], result['labels'][1])
        self.assertNotEqual(full_labels[0], full_labels[1])
        tied = fit_ranking(np.ones((20, 5)), np.ones((20, 2)), np.repeat('a', 20))
        np.testing.assert_array_equal(tied['tops']['consensus'][:, 0], [0, 1, 2])

    def test_synthetic_shape_stream_benchmark_has_no_ridge_fits(self):
        x, y, _ = synthetic(n=250, p=217, t=50)
        styles = np.array(['s%02d' % (i % 21) for i in range(249)] + ['singleton'])
        with patch.object(q2, 'fit_ranking', side_effect=AssertionError('Ridge/full ranking in high-budget null')):
            result = q2.permutation_evidence(x, y, styles, B=1000, seed=21, audit_n=2)
        self.assertEqual(result['stream_bytes'], 1000 * 217 * 50 * 8)
        self.assertTrue(np.isfinite(result['p']).all())
        self.assertEqual(result['audit_statistics'].shape, (2, 217, 50))
        print('\nSynthetic 250x217x50, 22 styles, B=1000: %.3fs; naive B=249999 projection %.1fs (not real-data timing)' %
              (result['elapsed_seconds'], result['elapsed_seconds'] * 249.999))

    def test_output_refuses_nonempty_and_symlink_without_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            occupied = root / 'occupied'
            occupied.mkdir()
            (occupied / 'marker').write_text('preserve')
            with self.assertRaises((FileExistsError, ValueError)):
                q2.run({}, {}, occupied)
            self.assertEqual([p.name for p in occupied.iterdir()], ['marker'])
            self.assertEqual((occupied / 'marker').read_text(), 'preserve')
            target = root / 'target'
            target.mkdir()
            link = root / 'link'
            link.symlink_to(target, target_is_directory=True)
            with self.assertRaises((FileExistsError, ValueError)):
                q2.run({}, {}, link)
            self.assertEqual(list(target.iterdir()), [])


if __name__ == '__main__':
    with threadpool_limits(limits=1):
        unittest.main()
