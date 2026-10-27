"""Synthetic-only regression tests: never load competition data or old results."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import unified_q3 as q3


class SyntheticQ3Tests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(20261027)
        self.x = self.rng.normal(size=(60, 7))
        self.styles = np.repeat(['Tripel', 'Kriek', 'Lambic'], 20)
        self.protocol = {'seed': 20261027}

    def fit_gate(self):
        fit = np.r_[0:12, 20:32, 40:52]
        cal = np.r_[12:16, 32:36, 52:56]
        return q3.fit_gate(self.x[fit], self.styles[fit], self.x[cal],
                           self.styles[cal], self.protocol), fit, cal

    def test_fixed_configs_and_reproducibility(self):
        self.assertEqual(len(q3.CONFIGS), 3)
        for config in q3.CONFIGS:
            gen = q3.Generator(config, self.protocol).fit(self.x, self.styles)
            a = gen.sample('Tripel', 8, np.random.default_rng(101))
            b = gen.sample('Tripel', 8, np.random.default_rng(101))
            np.testing.assert_array_equal(a, b)
            self.assertEqual(a.shape, (8, 7))
            self.assertTrue(np.isfinite(a).all())
            self.assertEqual(gen.audit()['fit_rows'], 60)

    def test_gate_exact_copy_nonfinite_and_unknown_style(self):
        gate, fit, _ = self.fit_gate()
        self.assertEqual(gate.decide(self.x[fit[:1]], ['Tripel'])[0], 'reject')
        bad = self.x[[17]].copy()
        bad[0, 0] = np.nan
        self.assertEqual(gate.decide(bad, ['Tripel'])[0], 'unknown')
        bad[0, 0] = np.inf
        self.assertEqual(gate.decide(bad, ['Tripel'])[0], 'unknown')
        self.assertEqual(gate.decide(self.x[[17]], ['absent'])[0], 'unknown')
        self.assertTrue(gate.score(self.x[fit[:1]], ['Tripel'])['exact_copy'][0])

    def test_insufficient_calibration_not_pass(self):
        gate = q3.fit_gate(self.x[:4], ['Tripel'] * 4, self.x[4:5],
                           ['Tripel'], self.protocol)
        self.assertEqual(gate.decide(self.x[5:6], ['Tripel'])[0], 'unknown')
        self.assertFalse(gate.audit()['styles']['Tripel']['calibrated'])

    def test_calibration_grid_ties_choose_first_and_roles_isolated(self):
        gate, fit, cal = self.fit_gate()
        audit = gate.audit()
        self.assertEqual(audit['quantile_grid'], [0.8, 0.9, 0.95, 1.0])
        self.assertEqual(audit['fit_rows'], len(fit))
        self.assertEqual(audit['calibration_rows'], len(cal))
        for style in audit['styles'].values():
            rows = style['threshold_grid']
            best = max(r['balanced_accuracy'] for r in rows)
            first = next(r for r in rows if r['balanced_accuracy'] == best)
            self.assertEqual(style['selected_quantile'], first['quantile'])
        # External values cannot be observed by this API; scoring is read-only.
        before = gate.audit()
        gate.decide(np.full((4, 7), 1e12), ['Tripel'] * 4)
        self.assertEqual(before, gate.audit())
        changed = self.x[cal] * 50
        other = q3.fit_gate(self.x[fit], self.styles[fit], changed,
                            self.styles[cal], self.protocol)
        np.testing.assert_array_equal(gate.transform.center_, other.transform.center_)
        np.testing.assert_array_equal(gate.transform.scale_, other.transform.scale_)

    def test_threshold_grid_optimizes_actual_joint_gate_not_geometry_only(self):
        gate, _, _ = self.fit_gate()
        for style, audit in gate.audit()['styles'].items():
            cases = [r for r in gate.calibration_cases if r['style'] == style and r['finite']]
            positive = [r for r in cases if r['label'] == 'positive']
            negative = [r for r in cases if r['label'] != 'positive']
            for grid in audit['threshold_grid']:
                def passed(case):
                    return case['geometry'] <= grid['threshold'] and not case['exact_copy']
                tpr = np.mean([passed(r) for r in positive])
                tnr = np.mean([not passed(r) for r in negative])
                self.assertAlmostEqual(grid['positive_acceptance'], tpr)
                self.assertAlmostEqual(grid['negative_rejection'], tnr)
                self.assertAlmostEqual(grid['balanced_accuracy'], .5 * (tpr + tnr))
                self.assertGreaterEqual(tnr, grid['geometry_only_negative_rejection'])
            self.assertTrue(any(r['negative_rejection'] > r['geometry_only_negative_rejection']
                                for r in audit['threshold_grid']))
            for key in ('reference', 'mean', 'basis', 'coordinate_sd'):
                self.assertIn(key, audit)

    def test_common_roles_stratified_reproducible_and_sparse_visible(self):
        from unified_common import build_generation_roles
        styles = np.array(['large'] * 20 + ['tiny'] * 3)
        protocol = {'q3': {'seed': 20261027, 'splits': 9, 'cal_fraction': .2,
                           'recognizer_fraction': .2, 'holdout_fraction': .2}}
        roles = build_generation_roles({'styles': styles}, protocol)
        q3.validate_roles(roles, len(styles))
        replay = build_generation_roles({'styles': styles}, protocol)
        for a, b in zip(roles, replay):
            for key in q3.ROLE_NAMES:
                np.testing.assert_array_equal(a[key], b[key])
            self.assertEqual(sum(styles[a['afit']] == 'large'), 8)
            for key in ('acal', 'b', 'c'):
                self.assertEqual(sum(styles[a[key]] == 'large'), 4)
            self.assertEqual(sum(styles[a['c']] == 'tiny'), 0)

    def test_missing_scale_is_finite_only_and_unknown_is_not_imputed_pass(self):
        from unified_common import RobustTransform
        missing = self.x.copy()
        missing[:40, 0] = np.nan
        local = q3.LocalScale().fit(missing)
        direct = RobustTransform('asinh').fit(missing)
        np.testing.assert_allclose(local.transform_.median, direct.median)
        np.testing.assert_allclose(local.transform_.scale, direct.scale)
        absent = self.x.copy(); absent[:, 0] = np.nan
        gate = q3.fit_gate(absent[:40], self.styles[:40], absent[40:], self.styles[40:], {})
        self.assertTrue(all(v == 'unknown' for v in gate.decide(self.x[:3], ['Tripel'] * 3)))
        tiny = q3.Generator(q3.CONFIGS[0], {}).fit(self.x[:1], ['tiny'])
        self.assertFalse(tiny.audit()['supported'])
        self.assertTrue(np.isnan(tiny.sample('tiny', 2, self.rng)).all())
        for invalid in ({'q3': {'attempts': 2}}, {'q3': {'rank': 9}}):
            with self.assertRaises(ValueError):
                q3.Generator(q3.CONFIGS[0], invalid)

    def test_memory_controls_native_units_and_single_budget(self):
        gen = q3.Generator(q3.CONFIGS[0], self.protocol).fit(self.x, self.styles)
        controls = q3.make_controls(gen, 'Tripel', 13, np.random.default_rng(7))
        self.assertEqual(set(controls), {'copy_memory', 'near_copy_memory',
                                       'column_independent', 'mean_diagonal_noise'})
        self.assertTrue(all(x.shape == (13, 7) for x in controls.values()))
        dist = np.linalg.norm(controls['near_copy_memory'][:, None] -
                              self.x[self.styles == 'Tripel'][None], axis=2)
        self.assertLess(float(dist.min(axis=1).max()), .02)
        self.assertEqual(q3.Generator('per_style_copula_shrink', {}).fit(
            self.x[:3], ['tiny'] * 3).audit()['styles']['tiny']['fallback'], 'global')

    def test_metrics_match_sample_counts_and_undefined_correlations(self):
        x = self.x[:5]
        same = q3.distribution_metrics(x, x)
        self.assertAlmostEqual(same['energy_distance'], 0., places=12)
        self.assertEqual(same['n_candidate'], 5)
        self.assertEqual(same['n_reference'], 5)
        mismatch = q3.distribution_metrics(x, self.x[:4])
        self.assertIsNone(mismatch['energy_distance'])
        self.assertEqual(mismatch['status'], 'sample_count_mismatch')
        self.assertIsNone(q3.distribution_metrics(x[:2], x[:2])['spearman_mae'])
        missing = x.copy(); missing[0, 0] = np.nan
        self.assertIsNone(q3.distribution_metrics(missing, x)['energy_distance'])

    def test_reference_never_tops_up_and_roles_disjoint(self):
        chosen, meta = q3.sample_reference(np.array([5, 6]), 5, self.rng)
        self.assertEqual(set(chosen), {5, 6})
        self.assertEqual(meta['available'], 2)
        self.assertEqual(meta['drawn'], 2)
        self.assertFalse(meta['sample_count_matched'])
        q3.validate_roles([{'split': 0, 'afit': [0], 'acal': [1], 'b': [2], 'c': [3]}], 4)
        with self.assertRaises(ValueError):
            q3.validate_roles([{'split': 0, 'afit': [0], 'acal': [0], 'b': [2], 'c': [3]}], 4)

    def test_recognizer_no_target_style_is_unknown(self):
        recognizer = q3.StyleRecognizer().fit(self.x[:20], self.styles[:20])
        result = recognizer.evaluate(self.x[20:23], 'Kriek')
        self.assertIsNone(result['accuracy'])
        self.assertEqual(result['status'], 'target_style_absent_in_B')

    def test_run_sparse_style_without_C_has_explicit_unknown_rows(self):
        import tempfile
        from pathlib import Path
        data = {'x': pd.DataFrame(self.x[:3]), 'styles': np.array(['tiny'] * 3),
                'beer': np.arange(3) + 1, 'features': [f'f{i}' for i in range(7)]}
        protocol = {'q3': {'seed': 20261027, 'splits': 9, 'cal_fraction': .2,
                           'recognizer_fraction': .2, 'holdout_fraction': .2}}
        with tempfile.TemporaryDirectory() as tmp:
            result = q3.run(data, protocol, Path(tmp).resolve())
            self.assertEqual(len(result['style_split_support']), 9)
            for support in result['style_split_support']:
                self.assertEqual(support['C_status'], 'no_C_rows_unknown')
                self.assertFalse(support['gate_calibrated'])
            rates = pd.read_csv(Path(tmp) / 'style_split_rates.csv')
            self.assertTrue((rates['n'] == 0).all())
            self.assertTrue(rates['coverage'].isna().all())
            self.assertEqual(len(pd.read_csv(Path(tmp) / 'gate_threshold_grid.csv')), 0)
            self.assertEqual(len(pd.read_csv(Path(tmp) / 'gate_test_scores.csv')), 0)
            np.testing.assert_array_equal(np.load(Path(tmp) / 'samples_native.npz')['x'].shape, (1845, 7))

    def test_run_never_reads_y_and_outputs_full_native_samples(self):
        import tempfile
        from pathlib import Path
        class SyntheticData:
            x = pd.DataFrame(self.x)
            styles = self.styles
            beer = np.arange(60) + 1
            features = [f'f{i}' for i in range(7)]
            @property
            def y(self):
                raise AssertionError('Q3 must not read Y')
        role = {'split': 0, 'afit': np.r_[0:12, 20:32, 40:52],
                'acal': np.r_[12:16, 32:36, 52:56], 'b': np.r_[16:18, 36:38, 56:58],
                'c': np.r_[18:20, 38:40, 58:60]}
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(q3, '_build_roles', return_value=[role]):
                result = q3.run(SyntheticData(), self.protocol, Path(tmp).resolve())
            self.assertEqual(result['seed'], 20261027)
            self.assertFalse(result['uses_y'])
            archive = np.load(Path(tmp) / 'samples_native.npz')
            self.assertEqual(archive['x'].shape[1], 7)
            self.assertEqual(len(pd.read_csv(Path(tmp) / 'sample_index.csv')), len(archive['x']))
            self.assertTrue((Path(tmp) / 'gate_threshold_grid.csv').exists())
            self.assertTrue((Path(tmp) / 'gate_test_scores.csv').exists())
            with self.assertRaises(FileExistsError):
                q3.run(SyntheticData(), self.protocol, Path(tmp).resolve())


if __name__ == '__main__':
    unittest.main()
