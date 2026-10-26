#!/usr/bin/env python3
"""Read-only tests of frozen evidence and exported result completeness (no fit)."""
import copy
import json
import statistics
import unittest
from pathlib import Path

import q2_evidence as evidence


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = evidence.DEFAULT_BASELINE
        cls.q2 = cls.root / evidence.REL / 'q2'
        cls.q3 = cls.root / evidence.REL / 'q3'
        cls.top = evidence.rows(cls.q2 / 'top3_all_50_dimensions.csv')
        cls.mapping = evidence.rows(cls.q2 / 'feature_mapping.csv')
        cls.pairs = evidence.rows(cls.q2 / 'all_compound_target_evidence.csv')
        cls.splits = evidence.rows(cls.q3 / 'evaluation_splits.csv')
        cls.styles = evidence.rows(cls.q3 / 'evaluation_by_style.csv')

    def test_frozen_hashes(self):
        # Scientific completeness is a required-path contract, not a count of
        # unrelated renderer/package utilities in the development snapshot.
        manifest = evidence.frozen_assets(self.root)
        self.assertIsInstance(manifest['files'], list)
        self.assertRegex(manifest['source_git_revision'], r'^[0-9a-f]{40}$')
        items = {item['path']: item for item in manifest['files']}
        self.assertEqual(len(items), len(manifest['files']))
        required = {
            'q1/predictions.npz', 'q1/role_membership.csv',
            'q1/predictions_fitted_processed.csv', 'q1/run_summary.json',
            'q1/interval_per_target.csv',
            'q2/top3_all_50_dimensions.csv', 'q2/feature_mapping.csv',
            'q2/all_compound_target_evidence.csv',
            'q2/bootstrap_top3_selections.csv.gz',
            'q2/reference_group_membership.csv', 'q2/all_group_target_evidence.csv',
            'q2/top3_candidate_groups_all_50.csv', 'q2/chemical_source_ledger.json',
            'q2/chemical_prior_audit_and_counterexamples.csv',
            'q2/unverified_primary_top3_counterexamples.csv',
            'q2/group_matching_uncertainty.csv',
            'q2/all_marginal_adjusted_sign_reversals.csv',
            'q2/wide_candidate_sensitivity.csv',
            'q3/evaluation_splits.csv', 'q3/evaluation_by_style.csv',
            'q3/defect_units_thresholds.csv', 'q3/migration_selected.csv',
            'q3/migration_defects.csv.gz',
        }
        required = {(evidence.REL / name).as_posix() for name in required}
        self.assertFalse(required - set(items), 'Missing required scientific evidence paths')
        for item in manifest['files']:
            self.assertRegex(item['sha256'], r'^[0-9a-f]{64}$')
            self.assertIsInstance(item['bytes'], int)
            self.assertGreater(item['bytes'], 0)
            self.assertEqual((self.root / item['path']).stat().st_size, item['bytes'])
        # A whitelist-derived package keeps provenance to its parent snapshot.
        if manifest.get('scope') == 'package_required_evidence':
            self.assertIn('parent_manifest_sha', manifest)
        if 'parent_manifest_sha' in manifest:
            self.assertRegex(manifest['parent_manifest_sha'], r'^[0-9a-f]{64}$')

    def test_pure_molecule_full_answer(self):
        candidates, targets = evidence.validate_top3(self.top, self.mapping, self.pairs)
        self.assertEqual((len(candidates), len(targets)), (217, 50))
        self.assertAlmostEqual(statistics.mean(float(x['consensus_stratified_frequency']) for x in self.top), .3298666666666667)

    def test_reject_missing_answer(self):
        with self.assertRaises(ValueError):
            evidence.validate_top3(self.top[:-1], self.mapping, self.pairs)

    def test_reject_mixed_pool(self):
        bad = copy.deepcopy(self.top)
        bad[0]['feature_type'] = 'calculated_aggregate'
        with self.assertRaises(ValueError):
            evidence.validate_top3(bad, self.mapping, self.pairs)

    def test_saved_bootstrap_replay(self):
        self.assertGreater(evidence.replay_frequencies(self.q2/'bootstrap_top3_selections.csv.gz', self.top), 30000)

    def test_full_groups(self):
        candidates = {x['feature'] for x in self.mapping if x['feature_type'] == 'individual_compound'}
        result = evidence.validate_groups(evidence.rows(self.q2/'reference_group_membership.csv'), candidates)
        self.assertEqual(result['0.7'], {'n_groups': 182, 'multimember': 26})

    def test_all_ten_config_tables(self):
        result = evidence.validate_q3(self.splits, self.styles)
        self.assertEqual((result['primary_wins'], result['style_wins']), (0, 415))
        self.assertEqual(result['target_style_wins'], {'Tripel': 0, 'Kriek': 7, 'Lambic': 0})

    def test_reject_legacy_six_config_table(self):
        with self.assertRaises(ValueError):
            evidence.validate_q3(self.splits[:54], self.styles[:1188])

    def test_reject_primary_macro_corruption(self):
        bad = copy.deepcopy(self.splits)
        bad[0]['primary_matched_ED'] = '0'
        with self.assertRaises(ValueError):
            evidence.validate_q3(bad, self.styles)

    def test_small_sample_strata(self):
        strata = {(x['stratum'], x['value']): x for x in evidence.stratified_wins(self.styles)}
        self.assertEqual((strata['n_band', 'n<=6']['wins'], strata['n_band', 'n<=6']['cells']), (247, 450))
        self.assertEqual((strata['n_band', 'n>6']['wins'], strata['n_band', 'n>6']['cells']), (168, 1530))
        self.assertEqual(sum(strata['total_n', str(n)]['wins'] for n in (4, 5, 6)), 206)

    def test_export_integrity_and_redlines(self):
        output = evidence.BASE/'results'
        hashes = json.loads((output/'baseline_checks/hashes.json').read_text(encoding='utf-8'))
        self.assertEqual(len(hashes['official_inputs']), 8)
        for item in hashes['exports']:
            self.assertEqual(evidence.sha(output/item['path']), item['sha256'])
        redlines = json.loads((output/'baseline_checks/claim_redlines.json').read_text(encoding='utf-8'))
        self.assertAlmostEqual(redlines['marginal_coverage'], .89104)
        self.assertFalse(redlines['coverage_meets_nominal'])
        self.assertEqual(redlines['protected_chemical_endpoints'], 9)
        self.assertEqual(len(evidence.rows(output/'q2/top3.csv')), 150)
        chem = evidence.rows(output/'q2/chemical_evidence.csv')
        self.assertEqual(len(chem), 150)
        self.assertEqual(sum(x['exact_pair_source_found'] == 'False' for x in chem), 141)
        self.assertEqual(sum(x['external_descriptor_source_found'] == 'True' for x in chem), 7)
        self.assertEqual(len(evidence.rows(output/'q2/chemical_priors_and_counterexamples.csv')), 27)
        self.assertEqual(len(evidence.rows(output/'q2/all_group_target_evidence.csv')), 27050)


if __name__ == '__main__':
    unittest.main(verbosity=2)
