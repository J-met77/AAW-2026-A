#!/usr/bin/env python3
"""Independent saved-output and contract checks; no estimator fitting."""
import hashlib
import json
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
from project_sensory import validate_generation_block
from q1_anchor import AnchorCalibrator, grades

BASE=Path(__file__).resolve().parents[1]


class GenerationContractTests(unittest.TestCase):
    def sample(self):
        ids=pd.DataFrame([{'config':'x','style':s,'sample_id':s+str(i)}
                          for s in ['Tripel','Kriek','Lambic'] for i in range(2)])
        return np.zeros((6,2)),ids

    def test_valid_contract(self):
        a,ids=self.sample();validate_generation_block(a,ids,['a','b'],['x'],2)

    def test_reject_duplicate_id(self):
        a,ids=self.sample();ids.loc[1,'sample_id']=ids.loc[0,'sample_id']
        with self.assertRaises(ValueError):validate_generation_block(a,ids,['a','b'],['x'],2)

    def test_reject_incomplete_style(self):
        a,ids=self.sample()
        with self.assertRaises(ValueError):validate_generation_block(a[:-1],ids[:-1],['a','b'],['x'],2)

    def test_reject_nonfinite_generation(self):
        a,ids=self.sample();a[0,0]=np.nan
        with self.assertRaises(ValueError):validate_generation_block(a,ids,['a','b'],['x'],2)


class SavedProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=BASE/'results/sensory'
        cls.choices=pd.read_csv(cls.out/'migration_proxy_screen_choices.csv')

    def test_complete_generated_projection(self):
        p=pd.read_csv(self.out/'generated_sensory_processed.csv')
        g=pd.read_csv(self.out/'generated_sensory_proxy_grades.csv')
        self.assertEqual(p.shape,(2400,53));self.assertTrue(p.sample_id.is_unique)
        self.assertTrue((p.groupby(['config','style']).size()==200).all())
        self.assertEqual(set(g.iloc[:,3:].to_numpy().ravel())-set(range(7)),set())

    def test_projection_mapping_replays(self):
        a=AnchorCalibrator.from_serializable(json.loads((BASE/'results/q1/full_anchor.json').read_text()))
        p=pd.read_csv(self.out/'generated_sensory_processed.csv')
        s=pd.read_csv(self.out/'generated_sensory_proxy_scores.csv')
        g=pd.read_csv(self.out/'generated_sensory_proxy_grades.csv')
        expected=a.transform(p[a.targets].to_numpy())
        np.testing.assert_allclose(expected,s[a.targets],rtol=1e-12,atol=1e-12)
        np.testing.assert_array_equal(grades(expected),g[a.targets])

    def test_screening_and_unknowns(self):
        self.assertEqual(len(self.choices),11)
        self.assertEqual(int(self.choices.fallback.sum()),6)
        checks=pd.read_csv(self.out/'migration_proxy_screen_all_checks.csv')
        self.assertEqual(len(checks),3520)
        selected=checks.merge(self.choices[['source_beer','candidate_index']],on=['source_beer','candidate_index'])
        self.assertEqual(len(selected),55)
        self.assertTrue((selected.delta<=1e-10).all())
        chem=pd.read_csv(self.out/'migration_screened_chemical_certificates.csv')
        self.assertEqual(len(chem),99)
        self.assertEqual(int(chem.source_observed.sum()),97)
        self.assertTrue(chem.loc[chem.source_observed,'observed_nonincrease'].all())
        self.assertEqual(set(chem.loc[~chem.source_observed,'source_beer']),{119,28})

    def test_exact_fallback_preserves_raw_nan(self):
        d=pd.read_csv(BASE/'inputs/1.csv').set_index('beer')
        final=pd.read_csv(self.out/'migration_proxy_screen_native.csv').set_index('source_beer')
        for beer in self.choices.loc[self.choices.fallback,'source_beer']:
            np.testing.assert_allclose(final.loc[beer].to_numpy(float),d.loc[beer].iloc[2:].to_numpy(float),
                                       rtol=1e-12,atol=1e-12,equal_nan=True)

    def test_projection_receipt_hashes(self):
        receipt=json.loads((self.out/'manifest.json').read_text())
        self.assertTrue(receipt['inputs_unchanged'])
        for name,digest in receipt['outputs'].items():
            self.assertEqual(hashlib.sha256((self.out/name).read_bytes()).hexdigest(),digest)
        for name,digest in receipt['source_sha256'].items():
            self.assertEqual(hashlib.sha256((BASE/'code'/name).read_bytes()).hexdigest(),digest)


if __name__=='__main__':unittest.main(verbosity=2)
