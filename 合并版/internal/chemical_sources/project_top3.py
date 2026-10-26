#!/usr/bin/env python3
"""Conservative literature-only sidecar projection; never rewrite scientific rows.

Only explicitly keyed molecule-target rules can be upgraded. No suffix/fuzzy
chemical matching, model score, bootstrap frequency or target outcome is used.
All writable paths must remain in this script's chemical_sources directory.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
LEDGER = ROOT / 'source_ledger.json'
REGISTRY = ROOT / 'compound_registry.csv'
SCHEMA = ROOT.parents[1] / 'code' / 'retrain_schema.json'
LEVEL_ORDER = {'unknown': 0, 'family_only': 1, 'exact_descriptor': 2}
CANONICAL = {
    'acetaldehyde': 'acetaldehyde', 'DMS': 'dimethyl sulfide',
    'X2.3.butanedione': 'diacetyl (2,3-butanedione)',
    'X4VG': '4-vinylguaiacol', 'X.E..2.nonenal': '(E)-2-nonenal',
    'ethyl_acetate': 'ethyl acetate', 'isopentyl_acetate': 'isoamyl acetate (isopentyl acetate)',
    'linalool': 'linalool', 'phenethyl_acetate': 'phenethyl acetate',
    'phenethyl_alcohol': '2-phenylethyl alcohol', 'geraniol': 'geraniol',
    'citronellol': 'citronellol', 'ethyl_hexanoate': 'ethyl hexanoate',
    'ethyl_octanoate': 'ethyl octanoate', 'ethyl_decanoate': 'ethyl decanoate',
    'lactic_acid.mg.L.': 'lactic acid', 'acetic_acid.g.L.': 'acetic acid',
    'eugenol': 'eugenol', 'isoamyl_alcohol': 'isoamyl alcohol',
    'isobutanol': 'isobutanol', 'X1.propanol': '1-propanol'
}
# Explicit subset of the frozen target vocabulary. Named-analyte attributes
# are labeled in the rule reason; matching is not sensory-mechanism validation.
RULES = {}

def add(feature, targets, claim_ids, level, reason):
    for target in targets:
        RULES[(feature, target)] = (tuple(claim_ids), level, reason)


def paired(stem):
    return ['A_' + stem, 'F_' + stem]


add('DMS', ['dms'], ['L07'], 'exact_descriptor', 'Explicit named DMS attribute; sweetcorn/cooked-vegetable literature, not current-sample validation.')
add('X2.3.butanedione', ['diacetyl'], ['L06'], 'exact_descriptor', 'Explicit named diacetyl attribute; source equates diacetyl with 2,3-butanedione.')
add('X4VG', ['X4vg', 'clove'], ['L08'], 'exact_descriptor', 'Explicit 4-VG identity or clove descriptor; other clove odorants remain possible.')
add('X.E..2.nonenal', ['t2n'], ['L09'], 'exact_descriptor', 'Explicit E/trans-2-nonenal analyte identity; not all staling or stale hops.')
add('ethyl_acetate', paired('esters_ethac') + paired('esters_fruity'), ['L01'], 'exact_descriptor', 'Explicit ethyl-acetate attribute or fruity descriptor; not proof of target response/modality.')
add('ethyl_acetate', paired('esters_all'), ['L01'], 'family_only', 'A named fruity ester supports only the broad esters family.')
add('ethyl_acetate', ['alcohol'], ['L01'], 'family_only', 'Alcoholic flavor wording is not equivalent to perceived ethanol strength or a causal effect.')
add('isopentyl_acetate', paired('esters_isoaa') + paired('esters_fruity'), ['L10'], 'exact_descriptor', 'Audited isoamyl/isopentyl synonym or explicit fruity descriptor; identity reference S05.')
add('isopentyl_acetate', paired('esters_all'), ['L10'], 'family_only', 'Specific acetate-ester descriptor supports only broad ester-family plausibility.')
for feature, claim in [('ethyl_hexanoate', 'L13'), ('ethyl_octanoate', 'L14')]:
    add(feature, paired('esters_fruity'), [claim], 'exact_descriptor', 'Explicit molecule-specific fruity descriptor, not measured intensity or causality.')
    add(feature, paired('esters_all'), [claim], 'family_only', 'Specific fruity ester supports only broad ester-family plausibility.')
add('phenethyl_acetate', paired('esters_flower'), ['L02', 'L12'], 'exact_descriptor', 'Explicit rose/floral descriptor; original paper warns that floral correlation is weak.')
add('phenethyl_acetate', paired('esters_fruity'), ['L12'], 'exact_descriptor', 'Explicit molecule-specific fruity descriptor; not ethyl phenylacetate.')
add('phenethyl_acetate', paired('esters_all'), ['L12'], 'family_only', 'Specific aromatic acetate ester supports only broad ester-family plausibility.')
add('linalool', paired('hops_citrus'), ['L11'], 'exact_descriptor', 'Explicit citrusy wording in hop-aroma context; not exclusive hop provenance.')
add('linalool', paired('hops_all'), ['L11'], 'family_only', 'Section-level hop-aroma context; broad hoppy is not a molecule-specific target measurement.')
add('linalool', paired('esters_flower'), ['L11'], 'family_only', 'Floral descriptor only: linalool is a terpenoid, NOT an ester.')
for feature in ['geraniol', 'citronellol']:
    add(feature, paired('hops_citrus'), ['L03'], 'exact_descriptor', 'Explicit citrus descriptor, with possible spice rather than hop origin.')
    add(feature, paired('hops_all') + paired('esters_flower'), ['L03'], 'family_only', 'Broad hop/floral family only; monoterpenoid is not an ester and source is not unique.')
add('phenethyl_alcohol', paired('esters_flower'), ['L16'], 'family_only', 'Rose-like aroma but an alcohol, not the floral-ester family itself.')
add('eugenol', ['clove'], ['L17'], 'exact_descriptor', 'Explicit clove descriptor in food-product context; beer-matrix effect remains unvalidated.')
add('eugenol', paired('esters_flower'), ['L17'], 'family_only', 'Floral wording only; eugenol is not an ester and the quoted context is food generally.')
add('acetic_acid.g.L.', ['acetic'], ['L18'], 'exact_descriptor', 'Explicit named acetic-acid attribute; sour/vinegary descriptor literature only.')
add('acetic_acid.g.L.', ['acidity'], ['L18'], 'family_only', 'Sour descriptor supports acidity-family plausibility, not total perceived acidity.')
add('lactic_acid.mg.L.', ['lactic'], ['L04'], 'exact_descriptor', 'Explicit named lactic-acid attribute; tart taste wording, not an individual intervention.')
add('lactic_acid.mg.L.', ['acidity'], ['L04'], 'family_only', 'Tart/sour-beer descriptor supports broad acidity family only.')
add('ethyl_decanoate', paired('esters_fruity') + paired('esters_all'), ['L19'], 'family_only', 'Original article uses tentative possibly language, not an exact causal descriptor validation.')
for feature in ['isoamyl_alcohol', 'isobutanol', 'X1.propanol']:
    add(feature, ['alcohol'], ['L20'], 'family_only', 'Reviewed higher-alcohol group statement, not exact molecule-specific strength attribution.')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked_output(path):
    path = Path(path)
    if path.is_symlink() or any(p.is_symlink() for p in path.absolute().parents):
        raise ValueError('Symlink output is not allowed')
    path = path.resolve()
    if ROOT != path.parent and ROOT not in path.parents:
        raise ValueError('All writes must remain under internal/chemical_sources')
    if path.exists():
        raise FileExistsError('Do not overwrite an existing evidence artifact: ' + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def read_ledger(path=LEDGER):
    ledger = json.loads(Path(path).read_text(encoding='utf-8'))
    sources = {row['id']: row for row in ledger['sources']}
    claims = {row['id']: row for row in ledger['claims']}
    if len(claims) != len(ledger['claims']):
        raise ValueError('Duplicate evidence IDs')
    for claim in claims.values():
        source = sources[claim['source_id']]
        if not source['access'].startswith('web_fetch_') or 'unavailable' in source['access']:
            raise ValueError('Claim cannot use unread source')
        if not claim['quote'] or not claim['section']:
            raise ValueError('Missing quote/locator')
    return ledger, sources, claims


def registry_records(schema, ledger):
    claims = ledger['claims']
    rows = []
    for index, feature in enumerate(schema['molecules']):
        support = [row for row in claims if feature in row['features']]
        descriptors = [row for row in support if row['descriptor_terms']]
        level = max((row['level'] for row in descriptors), key=LEVEL_ORDER.get, default='unknown')
        rows.append({'feature_index': index, 'feature': feature,
                     'canonical_name': CANONICAL.get(feature, 'unknown'),
                     'identity_status': 'static_schema_identity_not_measurement_reidentification',
                     'descriptor_level': level,
                     'descriptor_terms': '; '.join(sorted({term for row in descriptors for term in row['descriptor_terms']})),
                     'descriptor_claim_ids': ';'.join(row['id'] for row in descriptors),
                     'origin_context_claim_ids': ';'.join(row['id'] for row in support if row['reported_general_source'] != 'unknown'),
                     'sample_origin_verified': False, 'causal_evidence_for_current_pair': False,
                     'unknown_reason': 'no_fetched_molecule_descriptor_evidence' if not descriptors else 'not_applicable',
                     'accessed_on': ledger['accessed_on']})
    return rows


def project_records(top3, schema, ledger):
    source_by_id = {row['id']: row for row in ledger['sources']}
    claims = {row['id']: row for row in ledger['claims']}
    allowed_features, allowed_targets = set(schema['molecules']), set(schema['targets'])
    output = []
    for row_index, row in enumerate(top3):
        feature, target = row['feature'], row['target']
        if feature not in allowed_features or target not in allowed_targets:
            raise ValueError('Unknown static feature/target identity')
        ids, level, reason = RULES.get((feature, target), ((), 'unknown', 'No explicitly keyed fetched-text molecule-target descriptor rule; unknown retained.'))
        evidence = [claims[claim_id] for claim_id in ids]
        if any(feature not in claim['features'] for claim in evidence):
            raise ValueError('Evidence/feature mismatch')
        if level == 'exact_descriptor' and any(claim['level'] != 'exact_descriptor' for claim in evidence):
            raise ValueError('Family-only evidence cannot be upgraded')
        output.append({'top3_row': row_index, 'target': target, 'feature': feature,
                       'consensus_rank': row.get('consensus_rank', row.get('rank', 'unknown')),
                       'canonical_name': CANONICAL.get(feature, 'unknown'),
                       'literature_level': level,
                       'descriptor_terms': '; '.join(sorted({term for claim in evidence for term in claim['descriptor_terms']})),
                       'claim_ids': ';'.join(ids),
                       'source_urls': '; '.join(dict.fromkeys(source_by_id[claim['source_id']]['url'] for claim in evidence)),
                       'source_locators': ' | '.join(claim['section'] for claim in evidence),
                       'short_quotes': ' | '.join(claim['quote'] for claim in evidence),
                       'mapping_reason': reason,
                       'claim_boundaries': ' | '.join(claim['boundary'] for claim in evidence) or 'No supported descriptor claim for this pair.',
                       'original_scientific_source_status': row.get('source_status', 'unknown'),
                       'sample_origin_verified': False, 'causal_evidence_for_current_pair': False,
                       'modality_intensity_verified': False,
                       'accessed_on': ledger['accessed_on']})
    return output


def write_csv(path, rows):
    path = checked_output(path)
    if not rows:
        raise ValueError('Empty output not allowed')
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def build_registry(output):
    ledger, _, _ = read_ledger()
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    return write_csv(output, registry_records(schema, ledger))


def project(top3_path, output, expected_rows=150):
    top3_path = Path(top3_path).resolve()
    # Hash and inspect only the notified final Top3 table, never raw observations.
    before = sha(top3_path)
    ledger_sha, registry_sha = sha(LEDGER), sha(REGISTRY)
    rows = pd.read_csv(top3_path, encoding='utf-8-sig', float_precision='round_trip').to_dict('records')
    if len(rows) != expected_rows:
        raise ValueError('Expected exactly %d retained Top3 rows' % expected_rows)
    if len({(row['target'], row['feature']) for row in rows}) != len(rows):
        raise ValueError('Duplicate target-feature rows')
    ledger, _, _ = read_ledger()
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    projected = project_records(rows, schema, ledger)
    if before != sha(top3_path):
        raise ValueError('Scientific Top3 changed during read')
    if ledger_sha != sha(LEDGER) or registry_sha != sha(REGISTRY):
        raise ValueError('Annotation evidence changed during projection')
    # Reject scientific source path even if a caller points --output there.
    destination = checked_output(output)
    manifest = checked_output(destination.with_suffix('.manifest.json'))
    write_csv(destination, projected)
    counts = {level: sum(row['literature_level'] == level for row in projected) for level in LEVEL_ORDER}
    manifest.write_text(json.dumps({'top3_path': str(top3_path), 'top3_sha256': before,
                                    'ledger_sha256': ledger_sha, 'registry_sha256': registry_sha,
                                    'projector_sha256': sha(__file__),
                                    'input_parser': "pandas.read_csv(float_precision='round_trip')",
                                    'rows': len(rows), 'levels': counts,
                                    'scientific_file_unchanged': before == sha(top3_path),
                                    'scope': 'Literature annotation only; not a training input or a causal/physical/sensory validation.'},
                                   ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', action='store_true')
    parser.add_argument('--top3', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.registry == bool(args.top3):
        parser.error('Choose exactly --registry or --top3 INPUT')
    result = build_registry(args.output) if args.registry else project(args.top3, args.output)
    print(result)


if __name__ == '__main__':
    main()
