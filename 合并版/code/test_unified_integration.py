#!/usr/bin/env python3
"""Synthetic full-chain training plus independent evidence reconstruction."""
import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from unified_common import BASE,load_protocol,save_csv
from unified_verify import verify_outputs


class CompleteIntegrationTests(unittest.TestCase):
    def test_csv_reader_preserves_exact_threshold_ties(self):
        from unified_verify import read_csv
        value=1.0000000000000107
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            path=Path(tmp)/'threshold.csv'
            save_csv(path,pd.DataFrame({'geometry':[value],'threshold':[value]}))
            frame=read_csv(path)
            self.assertEqual(float(frame.geometry.iloc[0]),value)
            self.assertTrue((frame.geometry<=frame.threshold).all())

    def test_synthetic_four_stage_chain_and_corruption_rejected(self):
        import unified_q1,unified_q2,unified_q3,unified_migration
        p=copy.deepcopy(load_protocol())
        p['roles']['calibration_size']=12
        p['q1']['selection_candidates']=[p['q1']['selection_candidates'][0],p['q1']['selection_candidates'][1]]
        p['q1']['forest']['n_estimators']=2
        p['q2']['bootstrap'].update(style_stratified=2,ordinary_pairs=2)
        p['q2']['null'].update(permutations=5,audit_n=3)
        p['q2']['descriptive_null']['permutations']=2
        p['q3']['splits']=1;p['migration']['splits']=1
        features=p['migration']['protected_chemical_fields']
        targets=p['migration']['protected_sensory']
        rng=np.random.RandomState(67)
        n=90
        x=rng.normal(size=(n,len(features)))
        y=x[:,:len(targets)]+rng.normal(scale=.1,size=(n,len(targets)))
        data={'x':pd.DataFrame(x,columns=features),'y':y,
              'styles':np.array(['Tripel']*30+['Pils/Lager']*30+['Other']*30),
              'beer':np.arange(1,n+1),'features':features,'targets':targets,
              'molecules':features,'input_hashes':{},'observed_missing_cells':0}
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            root=Path(tmp).resolve()
            for name,module in [('q1',unified_q1),('q2',unified_q2),('q3',unified_q3),('migration',unified_migration)]:
                module.run(data,p,root/name)
            receipt=verify_outputs(root,data,p)
            self.assertTrue(all(check['passed'] for check in receipt.values()))
            self.assertGreater(receipt['q3']['geometric_cases_replayed'],0)
            self.assertGreater(receipt['q3']['matched_energy_distances_recomputed'],0)
            self.assertEqual(receipt['q2']['full_null_statistics_recomputed'],5*len(features)*len(targets))
            path=root/'q1/constructed_grades.csv.gz'
            original=pd.read_csv(path)
            tampered=original.copy();tampered.loc[0,'center']+=.1
            save_csv(path,tampered)
            with self.assertRaises(AssertionError):verify_outputs(root,data,p)
            save_csv(path,original)
            path=root/'q3/gate_test_scores.csv'
            tampered=pd.read_csv(path)
            valid=tampered[tampered.decision!='unknown'].index
            self.assertTrue(len(valid)>0)
            tampered.loc[valid[0],'decision']='unknown'
            save_csv(path,tampered)
            with self.assertRaises(ValueError):verify_outputs(root,data,p)


if __name__=='__main__':unittest.main()
