#!/usr/bin/env python3
"""Synthetic tests for post-run replication audit; no real training/input reads."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from audit_retrain_replay import compare
from retrain_common import BASE, save_json, sha256, load_protocol


class ReplayAuditTests(unittest.TestCase):
    def prepare(self, root, delta=0.):
        root.mkdir()
        pd.DataFrame({'id':['a','b'],'metric':[1.+delta,2.]}).to_csv(root/'metric.csv',index=False)
        np.savez_compressed(root/'arrays.npz',values=np.array([1.+delta,2.]))
        (root/'scientific.txt').write_text('same')
        (root/'synthetic_tests.txt').write_text(str(root))
        hashes={p.name:sha256(p) for p in root.iterdir()}
        save_json(root/'run_manifest.json',{'status':'completed','modules':['q1','q2'],
                  'source_sha256':{},'input_sha256':{},'artifacts_sha256':hashes,'seconds':1.})

    def test_container_precision_and_metadata_exclusion(self):
        # Roots must be relative to BASE for the real audit receipt. Create only
        # temporary children, cleaned automatically; no training directories.
        with tempfile.TemporaryDirectory(prefix='audit-test-',dir=BASE) as tmp:
            a,b=Path(tmp)/'a',Path(tmp)/'b'
            self.prepare(a)
            self.prepare(b,delta=1e-11)
            with patch('audit_retrain_replay.source_hashes',return_value={}), \
                 patch('audit_retrain_replay.input_hashes',return_value={}):
                receipt=compare(a,b)
            self.assertEqual(receipt['status'],'pass')
            self.assertEqual(set(receipt['numerically_equivalent_artifacts']),{'metric.csv','arrays.npz'})
            self.assertEqual(receipt['excluded_registered_execution_metadata'],['synthetic_tests.txt'])

    def test_genuine_prediction_change_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix='audit-test-',dir=BASE) as tmp:
            a,b=Path(tmp)/'a',Path(tmp)/'b'
            self.prepare(a)
            self.prepare(b,delta=.01)
            with patch('audit_retrain_replay.source_hashes',return_value={}), \
                 patch('audit_retrain_replay.input_hashes',return_value={}):
                with self.assertRaises(AssertionError):compare(a,b)

    def test_same_or_nested_directory_is_not_replication(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):compare(Path(tmp),Path(tmp))
            with self.assertRaises(ValueError):compare(Path(tmp),Path(tmp)/'nested')


if __name__=='__main__':unittest.main()
