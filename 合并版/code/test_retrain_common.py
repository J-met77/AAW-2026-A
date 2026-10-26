#!/usr/bin/env python3
"""Synthetic tests for the unified retraining data/role contract."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from retrain_common import (build_outer_roles, load_protocol, save_json,
                            validate_join, validate_role_plan, check_output_dir)


class DataContractTests(unittest.TestCase):
    def fixture(self):
        chem = pd.DataFrame({'beer': [3, 1, 2], 'beer_id': [9, 9, 8],
                             'tasting_category_fine': ['a', 'a', 'b'],
                             'compound': [1., np.nan, 3.]})
        panel = pd.DataFrame({'beer': [1, 2, 3], 'beer_id': [9, 8, 9],
                              'tasting_category_fine': ['a', 'b', 'a'],
                              'response': [10., 20., 30.]})
        schema = {'features': ['compound'], 'targets': ['response'],
                  'molecules': ['compound'], 'expected_samples': 3}
        return chem, panel, schema

    def test_join_unique_beer_not_lossy_beer_id_and_keep_chemical_order(self):
        chem, panel, schema = self.fixture()
        data = validate_join(chem, panel, schema)
        np.testing.assert_array_equal(data['beer'], [3, 1, 2])
        np.testing.assert_array_equal(data['y'][:, 0], [30., 10., 20.])
        self.assertTrue(np.isnan(data['x'].iloc[1, 0]))

    def test_duplicate_or_missing_key_rejected(self):
        chem, panel, schema = self.fixture()
        panel.loc[2, 'beer'] = 1
        with self.assertRaises(ValueError): validate_join(chem, panel, schema)

    def test_style_mismatch_and_nonfinite_response_rejected(self):
        chem, panel, schema = self.fixture()
        panel.loc[0, 'tasting_category_fine'] = 'wrong'
        with self.assertRaises(ValueError): validate_join(chem, panel, schema)
        chem, panel, schema = self.fixture()
        panel.loc[0, 'response'] = np.nan
        with self.assertRaises(ValueError): validate_join(chem, panel, schema)

    def test_features_must_match_schema_and_no_infinity(self):
        chem, panel, schema = self.fixture()
        chem['surprise'] = 0.
        with self.assertRaises(ValueError): validate_join(chem, panel, schema)
        chem, panel, schema = self.fixture()
        chem.loc[0, 'compound'] = np.inf
        with self.assertRaises(ValueError): validate_join(chem, panel, schema)

    def test_molecule_pool_is_unique_subset(self):
        chem, panel, schema = self.fixture()
        schema['molecules'] = ['not_a_feature']
        with self.assertRaises(ValueError): validate_join(chem, panel, schema)


class RoleContractTests(unittest.TestCase):
    def test_roles_reproducible_partition_and_labels_independent(self):
        protocol = load_protocol()
        data = {'beer': np.arange(250), 'y': np.zeros((250, 2))}
        plan = build_outer_roles(data, protocol)
        other = build_outer_roles(dict(data, y=np.full((250, 2), 9e8)), protocol)
        validate_role_plan(plan, 250)
        for a, b in zip(plan, other):
            for name in ('train', 'test', 'proper', 'cal'):
                np.testing.assert_array_equal(a[name], b[name])
            self.assertEqual((len(a['train']), len(a['test']), len(a['proper']), len(a['cal'])),
                             (200, 50, 160, 40))

    def test_overlap_or_duplicate_fold_rejected(self):
        plan = build_outer_roles({'beer': np.arange(250)}, load_protocol())
        plan[0]['proper'][0] = plan[0]['test'][0]
        with self.assertRaises(ValueError): validate_role_plan(plan, 250)
        plan = build_outer_roles({'beer': np.arange(250)}, load_protocol())
        plan[1]['fold'] = plan[0]['fold']
        with self.assertRaises(ValueError): validate_role_plan(plan, 250)

    def test_insufficient_proper_training_rejected(self):
        with self.assertRaises(ValueError):
            build_outer_roles({'beer': np.arange(20)}, load_protocol())

    def test_strict_json_rejects_nonfinite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'record.json'
            save_json(path, {'value': np.int64(2)})
            self.assertEqual(json.loads(path.read_text())['value'], 2)
            with self.assertRaises(ValueError): save_json(path, {'value': float('nan')})

    def test_output_cannot_touch_old_results_or_inputs(self):
        base = Path(__file__).resolve().parents[1]
        for relative in ('baseline/hzf/new', 'inputs/new', 'paper/new', '交付/new',
                         'results/q1/new', 'code/new', '.'):
            with self.assertRaises(ValueError): check_output_dir(base / relative)
        self.assertEqual(check_output_dir(base / 'results/retrain_v2/q1'),
                         (base / 'results/retrain_v2/q1').resolve())


if __name__ == '__main__':
    unittest.main()
