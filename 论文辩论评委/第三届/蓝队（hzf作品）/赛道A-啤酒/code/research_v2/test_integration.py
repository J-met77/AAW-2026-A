"""Small regression tests for the v2 replay gate; no official inputs are needed."""
import unittest
import numpy as np
import pandas as pd
from run_all import compare_snapshots


class ReplayGateTests(unittest.TestCase):
    def csv(self, value=1.0):
        return {'q1/test.csv': ('csv', pd.DataFrame({'beer': [1, 2], 'value': [value, np.nan]}), str(value))}

    def test_small_float_roundoff_is_accepted(self):
        self.assertEqual(compare_snapshots(self.csv(), self.csv(1.0 + 1e-12))['compared'], 1)

    def test_changed_scientific_value_is_rejected(self):
        with self.assertRaises(AssertionError):
            compare_snapshots(self.csv(), self.csv(2.0))

    def test_changed_csv_schema_is_rejected(self):
        newer = self.csv()
        newer['q1/test.csv'][1].columns = ['beer', 'different_target']
        with self.assertRaises(AssertionError):
            compare_snapshots(self.csv(), newer)

    def test_missing_output_is_rejected(self):
        with self.assertRaises(AssertionError):
            compare_snapshots(self.csv(), {})

    def test_first_run_is_not_misreported_as_reproduced(self):
        self.assertEqual(compare_snapshots({}, self.csv())['status'], 'not_tested_first_run')

    def test_npz_numeric_nan_and_string_replay(self):
        old = {'q3/test.npz': ('npz', {'x': np.array([1.0, np.nan]), 's': np.array(['a', 'b'])}, 'old')}
        self.assertEqual(compare_snapshots(old, old)['status'], 'pass')

    def test_npz_changed_labels_are_rejected(self):
        old = {'q3/test.npz': ('npz', {'s': np.array(['a', 'b'])}, 'old')}
        new = {'q3/test.npz': ('npz', {'s': np.array(['a', 'c'])}, 'new')}
        with self.assertRaises(AssertionError):
            compare_snapshots(old, new)

    def test_npz_changed_shape_is_rejected(self):
        old = {'q3/test.npz': ('npz', {'x': np.ones((2, 3))}, 'old')}
        new = {'q3/test.npz': ('npz', {'x': np.ones((3, 2))}, 'new')}
        with self.assertRaises(AssertionError):
            compare_snapshots(old, new)


if __name__ == '__main__':
    unittest.main()
