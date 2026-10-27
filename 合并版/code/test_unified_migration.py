#!/usr/bin/env python3
import unittest
import numpy as np
from unified_migration import assess_candidate,repair_nonincrease


class MigrationTests(unittest.TestCase):
    def base(self,**changes):
        inputs=dict(source=np.array([2.,3.,4.]),candidate=np.array([1.,2.,4.]),
                    source_prediction=np.array([1.,1.]),prediction=np.array([.5,.5]),q=np.array([.1,.1]),
                    chemical_indices=[0,1],sensory_indices=[0,1],gate_decision='accept',
                    ood=False,change=.1,target_improvement=.2,fallback=False)
        inputs.update(changes)
        return assess_candidate(**inputs)

    def test_safe_proxy_and_chemical_conjunction(self):
        result=self.base()
        self.assertTrue(result['feasible_nonzero'])
        self.assertFalse(result['real_sensory_verified'])
        for changes in ({'gate_decision':'unknown'},{'gate_decision':'reject'},{'ood':True},
                        {'change':.6},{'target_improvement':0.},{'prediction':np.array([1.,1.])}):
            self.assertFalse(self.base(**changes)['feasible_nonzero'])

    def test_unknown_source_never_certified(self):
        result=self.base(source=np.array([np.nan,3.,4.]),candidate=np.array([1.,2.,4.]))
        self.assertFalse(result['feasible_nonzero'])
        self.assertEqual(result['chemical_status'],'unknown')
        self.assertEqual(result['unknown_chemical_endpoints'],1)

    def test_fallback_preserves_missingness_and_is_not_success(self):
        source=np.array([np.nan,3.,4.])
        result=self.base(source=source,candidate=source.copy(),fallback=True)
        self.assertTrue(result['exact_source_preserved'])
        self.assertFalse(result['feasible_nonzero'])
        with self.assertRaises(ValueError):self.base(fallback=True)

    def test_repair_respects_observed_endpoint_order_and_unknown(self):
        source=np.array([2.,np.nan,4.])
        repaired=repair_nonincrease(source,[5.,2.,0.],[0,1])
        np.testing.assert_allclose(repaired,[2.,np.nan,0.],equal_nan=True)

    def test_large_calibration_uncertainty_rejects_improvement(self):
        self.assertFalse(self.base(q=np.array([5.,5.]))['feasible_nonzero'])
        self.assertFalse(self.base(candidate=np.array([3.,2.,4.]))['feasible_nonzero'])


if __name__=='__main__':unittest.main()
