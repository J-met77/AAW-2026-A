#!/usr/bin/env python3
"""Synthetic integration and independent-verifier regression tests."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parent))
from retrain_common import load_protocol, source_hashes, sha256
from run_retrain import artifact_hashes, validate_artifact_bytes, run
from retrain_verify import _rank_residual


class IntegrationTests(unittest.TestCase):
    def test_source_fingerprint_includes_protocol_schema_and_all_new_science(self):
        hashes=source_hashes()
        for name in ('retrain_protocol.json','retrain_schema.json','retrain_common.py',
                     'retrain_q1.py','retrain_q2.py','retrain_verify.py','run_retrain.py',
                     'test_retrain_runner.py'):
            self.assertIn('code/'+name,hashes)
        self.assertFalse(any('baseline/' in name for name in hashes))

    def test_manifest_rejects_changed_missing_or_extra_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/'metric.csv'
            path.write_text('a,b\n1,2\n')
            manifest={'artifacts_sha256':artifact_hashes(root)}
            validate_artifact_bytes(root,manifest)
            path.write_text('a,b\n1,999\n')
            with self.assertRaises(ValueError): validate_artifact_bytes(root,manifest)
            path.write_text('a,b\n1,2\n')
            (root/'extra.txt').write_text('unregistered')
            with self.assertRaises(ValueError): validate_artifact_bytes(root,manifest)

    def test_old_or_existing_run_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError): run(Path(tmp))

    def test_source_change_inside_verifier_cannot_mark_run_completed(self):
        from types import SimpleNamespace
        protocol=load_protocol()
        data={'beer':np.arange(250),'input_hashes':{'official':'fixed'},'observed_missing_cells':0}
        fingerprints=[{'source':'before'},{'source':'before'},
                      {'source':'changed'},{'source':'changed'}]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'new-run'
            with patch('run_retrain.load_dataset',return_value=data), \
                 patch('run_retrain.load_protocol',return_value=protocol), \
                 patch('run_retrain.source_hashes',side_effect=fingerprints), \
                 patch('run_retrain.input_hashes',return_value=data['input_hashes']), \
                 patch('run_retrain.environment',return_value={}), \
                 patch('run_retrain.importlib.import_module',return_value=SimpleNamespace(run=lambda *a:{})), \
                 patch('run_retrain.verify_outputs',return_value={}):
                with self.assertRaisesRegex(RuntimeError,'during independent verification'):
                    run(root,modules=('q1',),run_tests=False)
            receipt=json.loads((root/'run_manifest.json').read_text())
            self.assertEqual(receipt['status'],'failed')
            self.assertFalse(receipt['all_sources_and_official_inputs_unchanged'])

    def test_manifest_files_do_not_recurse_into_own_artifact_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'run_manifest.json').write_text('{}')
            (root/'verification.json').write_text('{}')
            (root/'result.csv').write_text('x\n1\n')
            self.assertEqual(set(artifact_hashes(root)),{'result.csv'})

    def test_independent_verifier_reconstructs_synthetic_training_outputs(self):
        import retrain_q1, retrain_q2
        from retrain_verify import verify_outputs
        rng=np.random.RandomState(77)
        x=rng.normal(size=(250,6))
        styles=np.array(['a','b']*125)
        y=np.column_stack([x[:,0]+rng.normal(scale=.2,size=250),x[:,1]-x[:,2]])
        data={'x':pd.DataFrame(x,columns=['c'+str(i) for i in range(6)]),
              'y':y,'styles':styles,'beer':np.arange(1,251),
              'features':['c'+str(i) for i in range(6)],
              'molecules':['c'+str(i) for i in range(6)],
              'targets':['y0','y1'],'input_hashes':{}}
        protocol=copy.deepcopy(load_protocol())
        protocol['q1']['selection_candidates']=[{'id':'Mean'},{'id':'JointET_leaf3','leaf':3}]
        protocol['q1']['forest']['n_estimators']=2
        protocol['q2']['bootstrap']['style_stratified']=2
        protocol['q2']['bootstrap']['ordinary_pairs']=2
        protocol['q2']['null']['permutations']=3
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            retrain_q1.run(data,protocol,root/'q1')
            retrain_q2.run(data,protocol,root/'q2')
            checks=verify_outputs(root,data,protocol,['q1','q2'])
            self.assertTrue(checks['q1']['passed'] and checks['q2']['passed'])
            self.assertEqual(checks['q1']['oof_cells'],250*2*4)
            from retrain_common import save_csv
            calpath=root/'q1/fit_predictions.csv.gz'
            original=pd.read_csv(calpath)
            tampered=original.copy()
            mask=(tampered.context=='proper') & (tampered.fit_role=='cal')
            # Moving both labels and predictions leaves residual quantiles unchanged:
            # only an independent binding to official Y can catch this corruption.
            tampered.loc[mask,['observed','predicted']]+=11.
            save_csv(calpath,tampered)
            with self.assertRaises(ValueError):verify_outputs(root,data,protocol,['q1'])
            save_csv(calpath,original)
            toppath=root/'q2/top3.csv'
            toporiginal=pd.read_csv(toppath)
            topchanged=toporiginal.copy()
            topchanged.loc[0,'rank_ridge_coefficient']+=123.
            save_csv(toppath,topchanged)
            with self.assertRaises(ValueError):verify_outputs(root,data,protocol,['q2'])
            save_csv(toppath,toporiginal)
            path=root/'q1/oof.csv.gz'
            frame=pd.read_csv(path)
            frame.loc[0,'observed']+=1.
            save_csv(path,frame)
            with self.assertRaises(ValueError):verify_outputs(root,data,protocol,['q1'])

    def test_joint_within_style_permutation_commutes_with_rank_residuals(self):
        y=np.array([[0.,2.],[1.,2.],[3.,4.],[4.,5.],[9.,0.]])
        styles=np.array(['a','a','b','b','single'])
        perm=np.array([1,0,3,2,4])
        np.testing.assert_allclose(_rank_residual(y,styles)[perm],
                                   _rank_residual(y[perm],styles),atol=1e-12)
        self.assertTrue(np.all(_rank_residual(y,styles)[-1]==0.))


if __name__=='__main__':
    unittest.main()
