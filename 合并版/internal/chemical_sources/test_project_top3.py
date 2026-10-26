"""Synthetic annotation tests. No actual Top3 table or observation is read."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import project_top3 as project


class ConservativeProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger, cls.sources, cls.claims = project.read_ledger()
        cls.schema = json.loads(project.SCHEMA.read_text(encoding='utf-8'))

    def test_all_static_identities_preserve_order_and_unknowns(self):
        rows = project.registry_records(self.schema, self.ledger)
        self.assertEqual(len(rows), 217)
        self.assertEqual([row['feature'] for row in rows], self.schema['molecules'])
        self.assertFalse(any(row['sample_origin_verified'] for row in rows))
        self.assertFalse(any(row['causal_evidence_for_current_pair'] for row in rows))
        by_feature = {row['feature']: row for row in rows}
        self.assertEqual(by_feature['ethyl.phenylacetate']['descriptor_level'], 'unknown')
        self.assertNotEqual(by_feature['geraniol']['canonical_name'], by_feature['citronellol']['canonical_name'])
        self.assertEqual(by_feature['isopentyl_acetate']['descriptor_level'], 'exact_descriptor')
        self.assertEqual(by_feature['isoamyl_alcohol']['descriptor_level'], 'family_only')
        self.assertEqual(by_feature['glycerol']['descriptor_level'], 'unknown')

    def test_pair_support_is_not_molecule_support_or_fuzzy_identity(self):
        rows = [{'feature': 'DMS', 'target': 'dms', 'source_status': 'unknown'},
                {'feature': 'DMS', 'target': 'overall', 'source_status': 'unknown'},
                {'feature': 'linalool', 'target': 'A_esters_flower'},
                {'feature': 'X4VG', 'target': 'clove'},
                {'feature': 'ethyl.phenylacetate', 'target': 'A_esters_flower'},
                {'feature': 'X.E..2.nonenal', 'target': 'stale_hops'},
                {'feature': 'acetaldehyde', 'target': 'orange'}]
        result = project.project_records(rows, self.schema, self.ledger)
        self.assertEqual([row['literature_level'] for row in result],
                         ['exact_descriptor', 'unknown', 'family_only', 'exact_descriptor', 'unknown', 'unknown', 'unknown'])
        self.assertTrue(all(row['original_scientific_source_status'] == 'unknown' for row in result))
        self.assertTrue(all(not row['modality_intensity_verified'] for row in result))
        self.assertIn('NOT an ester', result[2]['mapping_reason'])

    def test_each_explicit_rule_has_read_quote_and_matching_feature(self):
        for (feature, target), (ids, level, _) in project.RULES.items():
            self.assertIn(feature, self.schema['molecules'])
            self.assertIn(target, self.schema['targets'])
            for claim_id in ids:
                claim = self.claims[claim_id]
                self.assertIn(feature, claim['features'])
                self.assertTrue(claim['quote'] and claim['section'])
                self.assertNotEqual(claim['source_id'], 'S04')
                if level == 'exact_descriptor':
                    self.assertEqual(claim['level'], 'exact_descriptor')

    def test_synthetic_150_sidecar_is_complete_ordered_and_read_only(self):
        with tempfile.TemporaryDirectory(dir=project.ROOT, prefix='synthetic_annotation_') as folder:
            folder = Path(folder).resolve()
            self.assertIn(project.ROOT, folder.parents)
            source = folder / 'synthetic_top3.csv'
            rows = [{'target': target, 'feature': feature, 'consensus_rank': rank,
                     'source_status': 'unknown'}
                    for target in self.schema['targets']
                    for rank, feature in enumerate(self.schema['molecules'][:3], 1)]
            with source.open('w', newline='', encoding='utf-8') as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            before = project.sha(source)
            output = project.project(source, folder / 'sidecar.csv')
            self.assertEqual(project.sha(source), before)
            with output.open(newline='', encoding='utf-8') as handle:
                result = list(csv.DictReader(handle))
            self.assertEqual(len(result), 150)
            self.assertEqual([(row['target'], row['feature']) for row in result],
                             [(row['target'], row['feature']) for row in rows])
            manifest = json.loads(output.with_suffix('.manifest.json').read_text())
            self.assertTrue(manifest['scientific_file_unchanged'])
            self.assertEqual(manifest['registry_sha256'], project.sha(project.REGISTRY))
            self.assertEqual(manifest['ledger_sha256'], project.sha(project.LEDGER))
            self.assertIn("float_precision='round_trip'", manifest['input_parser'])
            self.assertEqual(sum(manifest['levels'].values()), 150)
            with self.assertRaises(FileExistsError):
                project.project(source, output)
            with self.assertRaises(ValueError):
                project.project(source, project.ROOT.parents[1] / 'results' / 'forbidden.csv')

    def test_quote_budget_and_unavailable_supplement_not_promoted(self):
        counts = {}
        for row in self.ledger['claims'] + self.ledger['identity_notes'] + self.ledger['general_boundaries']:
            counts[row['source_id']] = counts.get(row['source_id'], 0) + len(row['quote'].split())
        for source, words in counts.items():
            self.assertLessEqual(words, 200, (source, words))
        self.assertIn('unavailable', self.sources['S04']['access'])
        self.assertTrue(all(claim['source_id'] not in ('S02', 'S04') for claim in self.ledger['claims']))


if __name__ == '__main__':
    unittest.main()
