#!/usr/bin/env python3
"""Small deterministic tests. /usr/bin/python3 -B 合并版/code/test_q3_compare.py"""
import sys
sys.dont_write_bytecode = True
import importlib.util
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('q3_compare', Path(__file__).with_name('q3_compare.py'))
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)


class Q3Tests(unittest.TestCase):
    def setUp(self):
        self.audit = pd.DataFrame({'feature': ['raw', 'logged', 'constant'], 'storage_transform': ['identity', 'log10', 'identity']})
        self.x = pd.DataFrame({'raw': [0., 1., 1., 3., 4., 7., 8., 10.],
                               'logged': [-2., -1., -1., 0., .1, .2, .5, 1.],
                               'constant': np.repeat(4., 8)})
        self.labels = np.array(['S'] * 8)

    def test_average_ranks_ties_constants_and_unit_diagonal(self):
        z = q.norm_scores(self.x.to_numpy())
        self.assertEqual(z[1, 0], z[2, 0])
        np.testing.assert_array_equal(z[:, 2], 0.)
        active, corr = q.shrunk_correlation(self.x.to_numpy(), .85)
        np.testing.assert_array_equal(active, [True, True, False])
        np.testing.assert_allclose(np.diag(corr), 1., atol=0, rtol=0)
        self.assertGreater(np.linalg.eigvalsh(corr).min(), 0)
        # Permuting tied rows cannot create different latent ranks.
        p = [2, 1, 0, 7, 4, 5, 6, 3]
        np.testing.assert_allclose(q.norm_scores(self.x.iloc[p].to_numpy()), z[p])

    def test_monotone_inverse_and_roundtrip(self):
        t = q.WorkingTransform(self.audit).fit(self.x)
        np.testing.assert_allclose(t.inverse(t.transform(self.x)), self.x, atol=1e-12)
        for j in range(3):
            z = np.zeros((101, 3))
            z[:, j] = np.linspace(t.low[j], t.high[j], 101)
            self.assertTrue((np.diff(t.inverse(z).iloc[:, j]) >= -1e-12).all())

    def test_constants_and_final_state_gate(self):
        for config in q.NEW_CONFIGS:
            m = q.Generator(self.audit, config).fit(self.x, self.labels)
            final, _ = m.sample('S', 40, np.random.RandomState(3))
            np.testing.assert_allclose(final['constant'], 4., atol=0, rtol=0)
            self.assertTrue(m.last_quality['constant_columns_fixed'])
            self.assertEqual(m.last_quality['gate_evaluated_on'], 'final_native_after_all_repairs')
            # Mutate AFTER a previously valid calculation: gate must recompute, not cache.
            previous = q.quality_gate(m, 'S', final)
            broken = final.copy()
            broken.loc[0, 'constant'] = 400.
            changed = q.quality_gate(m, 'S', broken)
            self.assertFalse(changed['gate_pass'])
            self.assertFalse(changed['constant_columns_fixed'])
            self.assertGreater(changed['support_violation_fraction'], previous['support_violation_fraction'])
            broken.loc[0, 'raw'] = np.nan
            self.assertLess(q.quality_gate(m, 'S', broken)['finite_coordinate_fraction'], 1.)

    def test_singleton_is_insufficient_not_pass(self):
        x = self.x.copy()
        labels = np.array(['Faro'] + ['S'] * 7)
        m = q.Generator(self.audit).fit(x, labels)
        final, _ = m.sample('Faro', 40, np.random.RandomState(4))
        self.assertEqual(m.last_quality['gate_status'], 'insufficient_n_A')
        self.assertFalse(m.last_quality['gate_pass'])
        self.assertTrue(np.isnan(m.last_quality['nn_ratio_A']))
        self.assertEqual(m.last_quality['covariance_status'], 'insufficient_n_A')
        self.assertEqual(m.last_quality['attempts'], 1)
        mae, count = q.correlation_error(m.transform(x.iloc[:1]), m.transform(final))
        self.assertTrue(np.isnan(mae))
        self.assertEqual(count, 0)

    def test_roles_and_training_isolation(self):
        d = pd.concat([self.x] * 3, ignore_index=True)
        d.insert(0, 'tasting_category_fine', ['S'] * len(d))
        d.insert(0, 'meta', ['x'] * len(d))
        d.insert(0, 'beer', np.arange(len(d)))
        membership = pd.DataFrame({'split': 0, 'beer': d.beer, 'role': np.repeat(q.ROLES, 8)})
        a, b, c = q.get_roles(d, membership, 0)
        m1 = q.Generator(self.audit).fit(a[self.x.columns], a.tasting_category_fine)
        g1, _ = m1.sample('S', 40, np.random.RandomState(2))
        # Any B/C change leaves generator and its A gate unchanged.
        mutated = d.copy()
        mutated.loc[8:, self.x.columns] = 1e6
        aa, bb, cc = q.get_roles(mutated, membership, 0)
        m2 = q.Generator(self.audit).fit(aa[self.x.columns], aa.tasting_category_fine)
        g2, _ = m2.sample('S', 40, np.random.RandomState(2))
        np.testing.assert_array_equal(g1, g2)
        np.testing.assert_array_equal(m1.center, m2.center)
        self.assertEqual(m1.last_quality['gate_status'], m2.last_quality['gate_status'])
        # B scaling cannot depend on a C perturbation either.
        t1 = q.WorkingTransform(self.audit).fit(b[self.x.columns])
        d2 = d.copy()
        d2.loc[16:, self.x.columns] = -999
        _, b2, _ = q.get_roles(d2, membership, 0)
        t2 = q.WorkingTransform(self.audit).fit(b2[self.x.columns])
        np.testing.assert_array_equal(t1.center, t2.center)
        bad = membership.copy()
        bad.loc[1, 'beer'] = bad.loc[0, 'beer']
        with self.assertRaises(ValueError):
            q.get_roles(d, bad, 0)

    def test_zero_loo_and_all_missing_fail_explicitly(self):
        m = q.Generator(self.audit).fit(self.x, self.labels)
        m.ztrain[:] = m.ztrain[0]
        final = m.inverse(m.ztrain[:3])
        self.assertEqual(q.quality_gate(m, 'S', final)['gate_status'], 'insufficient_zero_LOO')
        bad = self.x.copy()
        bad['logged'] = np.nan
        with self.assertWarns(RuntimeWarning):
            with self.assertRaises(ValueError):
                q.WorkingTransform(self.audit).fit(bad)

    def test_stable_linear_matches_scalar_contraction(self):
        from types import SimpleNamespace
        rng = np.random.RandomState(11)
        x = rng.normal(size=(9, 13))
        coef = rng.normal(size=(4, 13))
        model = SimpleNamespace(coef_=coef, intercept_=rng.normal(size=4), classes_=np.array(['a', 'b', 'c', 'd']))
        expected = np.array([[sum(x[i, j] * coef[k, j] for j in range(13)) + model.intercept_[k]
                              for k in range(4)] for i in range(9)])
        np.testing.assert_allclose(q.stable_linear(model, x), expected, atol=1e-14)
        np.testing.assert_array_equal(q.stable_predict(model, x), model.classes_[np.argmax(expected, axis=1)])
        model.coef_[0, 0] = np.nan
        with self.assertRaises(FloatingPointError):
            q.stable_linear(model, x)

    def test_legacy_transform_and_energy_definition(self):
        t = q.WorkingTransform(self.audit).fit(self.x)
        baseline = q.BaselineGenerator(self.audit).fit(self.x, self.labels)
        np.testing.assert_array_equal(t.transform(self.x), baseline.transform(self.x))
        self.assertAlmostEqual(q.energy(t.transform(self.x), t.transform(self.x)), 0., places=12)
        self.assertEqual(q.lam_for(15), .5)
        self.assertEqual(q.lam_for(10), .7)
        self.assertEqual(q.lam_for(9), .85)


if __name__ == '__main__':
    unittest.main(verbosity=2)
