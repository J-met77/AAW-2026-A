"""Run with python3 -m unittest discover -s code -p test_q1_anchor.py."""
import unittest
import numpy as np
import pandas as pd
from q1_anchor import AnchorCalibrator, chemical_score, ecdf_score, grades, certified_oav


class AnchorTests(unittest.TestCase):
    def setUp(self):
        self.audit = pd.DataFrame([dict(feature='X4VG',storage_transform='log10',
            calibrated=True,threshold_mean=2.,unit='mg/L',calibration_disagreement_n=0)]).set_index('feature')
        self.mapping = pd.DataFrame(columns=['feature','origin','feature_type'])
        self.z = np.linspace(-2,2,40)
        self.raw = pd.DataFrame({'X4VG':np.log10(2*np.exp(.8*self.z+.3))})
        self.y = pd.DataFrame({'X4vg':self.z,'sweetness':self.z})
        self.a = AnchorCalibrator(self.audit,self.mapping).fit(self.raw,self.y,np.arange(40))

    def test_chemical_exact_anchor_endpoints(self):
        np.testing.assert_allclose(chemical_score(np.array([0,np.log(10),-np.log(10)/5]),0,1),[1,6,0],atol=1e-12)

    def test_fixed_round_half_up(self):
        np.testing.assert_equal(grades([0,.5,1.5,2.5,5.5,6]),[0,1,2,3,6,6])

    def test_monotone_and_bounded(self):
        z = np.linspace(-10,10,101)
        s = self.a.transform(np.column_stack([z,z]))
        self.assertTrue(np.all(np.diff(s,axis=0)>=-1e-14))
        self.assertGreaterEqual(s.min(),0); self.assertLessEqual(s.max(),6)

    def test_training_only_and_snapshot_independent_of_holdout(self):
        before = self.a.serializable()
        self.a.transform(np.array([[100,100],[-100,-100]]))
        self.assertEqual(self.a.serializable(),before)
        self.assertEqual(self.a.training_beer,list(range(40)))

    def test_interval_own_center_and_monotonic_images(self):
        c = np.column_stack([self.z,self.z])
        center,low,high = self.a.transform_intervals(c,c-1,c+1)
        np.testing.assert_allclose(center,self.a.transform(c))
        self.assertTrue((low<=center).all() and (center<=high).all())
        with self.assertRaises(ValueError): self.a.transform_intervals(c,c+1,c+2)

    def test_ecdf_ties_and_constant_reference(self):
        np.testing.assert_allclose(ecdf_score([-1,0,1],[0,0,0]),[0,3,6])
        np.testing.assert_allclose(ecdf_score([0,1],[0,0,1,1]),[1.5,4.5])

    def test_unknown_scale_cannot_gain_physical_inverse(self):
        audit=self.audit.copy(); audit.loc['X4VG','storage_transform']='unknown_native'
        oav,members=certified_oav(self.raw,['X4VG'],audit)
        self.assertIsNone(oav); self.assertEqual(members,[])
        a=AnchorCalibrator(audit,self.mapping).fit(self.raw,self.y,np.arange(40))
        self.assertEqual(a.parameters['X4vg']['kind'],'ecdf')

    def test_negative_link_broken(self):
        y=self.y.copy(); y['X4vg']=-self.z
        a=AnchorCalibrator(self.audit,self.mapping).fit(self.raw,y,np.arange(40))
        self.assertEqual(a.parameters['X4vg']['kind'],'ecdf')

    def test_ecdf_variant_disables_chemical(self):
        a=AnchorCalibrator(self.audit,self.mapping,'ecdf').fit(self.raw,self.y,np.arange(40))
        self.assertTrue(all(p['kind']=='ecdf' for p in a.parameters.values()))

    def test_native_conversion_uses_audit(self):
        oav,used=certified_oav(self.raw,['X4VG'],self.audit)
        np.testing.assert_allclose(oav,np.exp(.8*self.z+.3))
        self.assertEqual(used,['X4VG'])

    def test_failed_calibration_pair_is_not_silently_certified(self):
        audit=self.audit.copy(); audit.loc['X4VG','calibration_disagreement_n']=1
        self.assertIsNone(certified_oav(self.raw,['X4VG'],audit)[0])

    def test_no_nonfinite_inputs_silently_scored(self):
        self.assertTrue(np.isnan(self.a.transform([[np.nan,np.inf]])).all())

    def test_reload_fixed_mapping_without_refitting(self):
        import json
        payload=json.loads(json.dumps(self.a.serializable()))
        restored=AnchorCalibrator.from_serializable(payload)
        pred=np.column_stack([self.z,self.z])
        np.testing.assert_allclose(restored.transform(pred),self.a.transform(pred))

    def test_holdout_target_changes_cannot_enter_fit(self):
        allraw=pd.concat([self.raw,self.raw],ignore_index=True)
        ally=pd.concat([self.y,self.y],ignore_index=True)
        a=AnchorCalibrator(self.audit,self.mapping).fit(allraw.iloc[:40],ally.iloc[:40],np.arange(40))
        ally.iloc[40:]=1e8
        allraw.iloc[40:]=-1e8
        b=AnchorCalibrator(self.audit,self.mapping).fit(allraw.iloc[:40],ally.iloc[:40],np.arange(40))
        self.assertEqual(a.serializable(),b.serializable())

    def test_invalid_variant_stops(self):
        with self.assertRaises(ValueError): AnchorCalibrator(self.audit,self.mapping,'unknown')


if __name__=='__main__': unittest.main()
