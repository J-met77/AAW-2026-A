#!/usr/bin/env python3
"""Read-only package checks: headers/dictionary/links/status and mathematical tests.

The transient planner test below is SYNTHETIC NONDATA, never a pilot or rating.
No observations, source code, collection files or external services are changed.
"""
import csv
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    protocol = json.loads((ROOT/'protocol.json').read_text(encoding='utf-8'))
    schema = json.loads((ROOT/'template_schema.json').read_text(encoding='utf-8'))
    require(protocol['status'] == schema['status'] == 'protocol_ready_data_not_collected', 'Status must not imply completed data collection')
    require(protocol['observations_collected'] == schema['observations_collected'] == 0, 'No claimed observation')
    require(protocol['execution_authorized'] is False and protocol['external_contact_made'] is False, 'No authorization/contact claimed')
    require(protocol['confirmatory_sample_size'] is None and protocol['pilot_variances'] is None and protocol['claimed_power'] is None, 'Do not invent variance/N/power')
    require(len(protocol['defect_endpoints']) == 5 and protocol['primary_endpoint_count'] == 6, 'Five defects plus one improvement')
    require(protocol['family_one_sided_alpha'] == .025, 'Frozen primary family alpha')
    with (ROOT/'data_dictionary.csv').open(encoding='utf-8', newline='') as handle:
        dictionary = list(csv.DictReader(handle))
    actual_paths = {p.relative_to(ROOT).as_posix() for p in (ROOT/'templates').glob('*.csv')}
    require(actual_paths == {t['path'] for t in schema['tables']}, 'Template files/schema mismatch')
    dictionary_keys = [(r['table'], r['field']) for r in dictionary]
    require(len(dictionary_keys) == len(set(dictionary_keys)), 'Duplicated dictionary field')
    expected_keys = []
    column_count = 0
    for table in schema['tables']:
        columns = [c['name'] for c in table['columns']]
        with (ROOT/table['path']).open(encoding='utf-8', newline='') as handle:
            rows = list(csv.reader(handle))
        require(rows == [columns], 'Templates must be header-only and match schema: '+table['path'])
        require(len(columns) == len(set(columns)), 'Duplicate CSV column')
        if table['name'] == 'blinded_assignments':
            require('condition' not in columns and 'recipe_hash' not in columns, 'Blinded serving table leaks condition')
        for field in table['columns']:
            key = (table['name'], field['name'])
            expected_keys.append(key)
            entry = next((r for r in dictionary if (r['table'], r['field']) == key), None)
            require(entry is not None, 'Missing dictionary field')
            require(entry['type'] == field['type'] and entry['description'] == field['description'], 'Field semantics mismatch')
            require(entry['allowed_values'] == '|'.join(field['allowed_values']), 'Enum mismatch')
            require(bool(field['description']), 'Missing field description')
        column_count += len(columns)
    require(set(expected_keys) == set(dictionary_keys), 'Unused/missing dictionary fields')
    require(set(protocol['role_labels']) == set(next(c for t in schema['tables'] for c in t['columns'] if c['name'] == 'role_label')['allowed_values']), 'Role labels mismatch')
    links = 0
    for markdown in ROOT.rglob('*.md'):
        text = markdown.read_text(encoding='utf-8')
        for match in re.finditer(r'\]\((?:<([^>]+)>|([^\s)]+))\)', text):
            target = match.group(1) or match.group(2)
            if re.match(r'^[a-z]+://', target) or target.startswith('#'):
                continue
            path = (markdown.parent/target.split('#')[0]).resolve()
            require(ROOT == path or ROOT in path.parents, 'Link escapes package: '+target)
            require(path.is_file(), 'Broken local link: '+str(markdown.relative_to(ROOT))+' -> '+target)
            links += 1
    planner = runpy.run_path(str(ROOT/'tools'/'plan_sample_size.py'), run_name='external_planner_selfcheck')
    plan = planner['plan']
    empty = plan([], protocol, None, None)
    require(empty['status'] == 'not_estimable_no_pilot_data' and empty['confirmatory_sample_size'] is None, 'Empty input must not estimate N')
    # Pure mathematical fixtures, SYNTHETIC NONDATA, not observed variance/effect.
    fake = []
    for endpoint in protocol['defect_endpoints']+[protocol['target_endpoint']]:
        improvement = endpoint == protocol['target_endpoint']
        fake.append({'attribute_id': endpoint, 'endpoint_type': 'improvement' if improvement else 'noninferiority',
                     'sigma_upper': '1', 'boundary': '0' if improvement else '1',
                     'anticipated_delta': '1' if improvement else '0',
                     'one_sided_alpha': str(.025/6), 'independent_source_pairs': 'true',
                     'pilot_lock_id': 'SYNTHETIC_NONDATA_NOT_PILOT',
                     'margin_signoff_id': 'SYNTHETIC_NONDATA_NOT_SIGNOFF',
                     'assumptions_reference': 'mathematical software check only'})
    planned = plan(fake, protocol, .8, .1)
    require(planned['claimed_achieved_power'] is None, 'Design target must not become power claim')
    require(planned['normal_approx_pairs_to_enroll'] >= planned['normal_approx_evaluable_independent_source_pairs'], 'Attrition inflation reversed')
    for bad in [fake[:-1], [dict(row, sigma_upper='') for row in fake],
                [dict(row, sigma_upper='nan') for row in fake],
                [dict(row, independent_source_pairs='false') for row in fake]]:
        try:
            plan(bad, protocol, .8, .1)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid planning inputs accepted')
    print(json.dumps({'status': protocol['status'], 'header_only_templates': len(schema['tables']),
        'dictionary_fields': column_count, 'observation_rows': 0, 'local_links_checked': links,
        'planner_mathematical_nondata_tests': 'passed', 'actual_pilot_or_power_claim': False},
        ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
