import unittest
import numpy as np
from audit_ks_statistic import empirical_ks


class IndependentKSTests(unittest.TestCase):
    def test_identical_and_disjoint_samples(self):
        self.assertEqual(empirical_ks([0,1],[0,1]),0.)
        self.assertEqual(empirical_ks([0,0],[1,1]),1.)

    def test_discrete_ties_use_right_continuous_cdf(self):
        self.assertAlmostEqual(empirical_ks([0,0,1],[0,1,1]),1./3.)
        self.assertEqual(empirical_ks([1],[1]),0.)

    def test_missing_nonfinite_or_empty_is_unknown_not_zero(self):
        for a,b in [([],[0]),([np.nan],[0]),([np.inf],[0])]:
            with self.assertRaises(ValueError):empirical_ks(a,b)


if __name__=='__main__':unittest.main()
