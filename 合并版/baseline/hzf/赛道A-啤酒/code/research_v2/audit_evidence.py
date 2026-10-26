#!/usr/bin/python3
"""Independent frozen-input and source-evidence recomputation, no author validators."""
import json
import re
import numpy as np
import pandas as pd
from openpyxl import load_workbook
from lxml import html
from audit_common import ROOT, TRACK, CODE, DATA, OUT, EXPECTED_PROTOCOL, sha, inputs


def integrity(c):
    manifest = json.loads((OUT / 'baseline_manifest.json').read_text(encoding='utf-8'))
    c.check('protocol_hash_matches_external_freeze', sha(CODE / 'protocol.json') == EXPECTED_PROTOCOL == manifest['protocol_sha256'])
    records = []
    for relative, expected in manifest['files'].items():
        path = ROOT / relative
        records.append(dict(path=relative, exists=path.is_file(), matches=path.is_file() and sha(path) == expected))
    c.check('baseline_exact_198_plus_8_count', len(records) == 206 and manifest['legacy_file_count'] == 198 and len(manifest['official_inputs']) == 8)
    c.check('baseline_all_206_sha256', all(r['matches'] for r in records), [r for r in records if not r['matches']])
    c.check('official_input_set', set(manifest['official_inputs']) == {'题目/初赛赛题/赛道A/附件/' + n for n in ['1.csv','2.csv','3.xlsx','4.csv','5.csv','6.csv','7.csv','8.xlsx']})
    for name, expected in manifest['stage_one_gate_hashes'].items():
        c.check('frozen_evidence_gate/' + name, sha(OUT / 'evidence' / name) == expected)
    c.numbers.update(baseline_files=len(records), protocol_sha256=EXPECTED_PROTOCOL, baseline_manifest_sha256=sha(OUT / 'baseline_manifest.json'))


def evidence(c):
    x, y, features, targets = inputs()
    base = OUT / 'evidence'
    forum = pd.read_csv(DATA / '7.csv').set_index('beer').loc[x.beer].reset_index()
    c.check('sample_schema', len(x) == len(y) == len(forum) == 250 and len(features) == 231 and len(targets) == 50)
    c.check('unique_beer_style_alignment', x.beer.is_unique and y.beer.is_unique and forum.beer.is_unique and x.tasting_category_fine.equals(y.tasting_category_fine) and x.tasting_category_fine.equals(forum.tasting_category_fine))
    dictionary = pd.read_csv(base / 'chemical_dictionary_231.csv')
    c.equal('dictionary_exact_feature_order', dictionary.field.to_numpy(), np.asarray(features))
    c.equal('dictionary_missing_counts', dictionary.missing_count, x[features].isna().sum().to_numpy())
    public = base / 'public/Supplemental Files and Figure source files.xlsx'
    public_errors = {}
    for label, frame in [(1,x),(4,y),(7,forum)]:
        original = pd.read_excel(public, sheet_name='Supplementary File S%d' % label).set_index('beer').loc[frame.beer]
        cols = list(frame.columns[3:])
        c.equal('public_same_feature_values_%d' % label, frame[cols].to_numpy(), original[cols].to_numpy(), atol=5e-8)
        c.equal('public_same_missing_mask_%d' % label, frame[cols].isna(), original[cols].isna())
        c.equal('public_same_style_%d' % label, frame.tasting_category_fine.to_numpy(), original.tasting_category_fine.to_numpy())
        public_errors[str(label)] = float(np.nanmax(np.abs(frame[cols].to_numpy() - original[cols].to_numpy())))
    download = json.loads((base / 'public/download_manifest.json').read_text())
    bad = []
    import hashlib
    for row in download:
        path = TRACK / row['local_file']
        content = path.read_bytes()
        if sha(path) != row['sha256'] or len(content) != row['bytes'] or hashlib.md5(content).hexdigest() != row['md5']:
            bad.append(row['local_file'])
        if row.get('zenodo_md5_expected') and row['zenodo_md5_expected'].replace('md5:','') != hashlib.md5(content).hexdigest():
            bad.append(row['local_file'] + '/publisher_md5')
    c.check('public_download_byte_hash_checks', not bad, bad)
    extra = json.loads((base / 'additional_search/download_manifest.json').read_text())
    source_receipts = []
    for row in extra:
        path = ROOT / row['file'] if row.get('file') else None
        exists = path is not None and path.is_file()
        required = exists or row.get('success', False)
        ok = exists
        if exists:
            content = path.read_bytes()
            actual_sha = hashlib.sha256(content).hexdigest()
            actual_md5 = hashlib.md5(content).hexdigest()
            ok = actual_sha == row.get('sha256') and actual_md5 == row.get('md5') and len(content) == row.get('bytes')
            if row.get('expected_md5'):
                ok = ok and actual_md5 == row['expected_md5'].replace('md5:', '')
        if required:
            c.check('additional_source_byte_hash/' + str(row.get('file')), ok, dict(exists=exists, url=row['url']))
        source_receipts.append(dict(url=row['url'], file=row.get('file'), exists=exists, checked=required, matches=bool(ok)))
    c.numbers['additional_source_files_byte_checked'] = sum(r['checked'] for r in source_receipts)
    c.numbers['public_source_files_byte_checked'] = len(download)
    calibrated = pd.read_excel(DATA / '8.xlsx', sheet_name='Calibrated chemical dataset').set_index('beer').loc[x.beer]
    metadata = pd.read_excel(DATA / '8.xlsx', sheet_name='Sensory thresholds').set_index('field_name_R')
    log_errors = []
    for feature in features[:37]:
        a, b = x[feature].to_numpy(), calibrated[feature].to_numpy()
        valid = np.isfinite(a) & np.isfinite(b) & (b > 0)
        log_errors.append(np.max(np.abs(a[valid] - np.log10(b[valid]))))
    c.check('all37_log10_positive_pair_gate', max(log_errors) < 5e-8, dict(max_abs_error=max(log_errors)))
    ratios = pd.read_csv(base / 'q1_log_ratio_gate.csv')
    expected_pairs = [('ethyl_hexanoate','ethyl_octanoate'),('ethyl_acetate','isopentyl_acetate'),('isoamyl_alcohol','isobutanol')]
    c.check('ratio_membership_units_and_scale', list(zip(ratios.left,ratios.right)) == expected_pairs and all(a in features[:37] and b in features[:37] and metadata.loc[a,'unit'] == metadata.loc[b,'unit'] == 'mg/L' for a,b in expected_pairs))
    defect = pd.read_csv(base / 'protected_defect_units_thresholds.csv').set_index('field')
    for f in defect.index:
        c.equal('thresholds/' + f, defect.loc[f,['threshold_mean','threshold_median']].to_numpy(float), metadata.loc[f,['threshold_mean','threshold_median']].to_numpy(float))
        c.check('unit/' + f, defect.loc[f,'unit'] == metadata.loc[f,'unit'])
    c.check('unknown_MeSH_nonenal_thresholds', defect.loc[['MeSH','X.E..2.nonenal'],['threshold_mean','threshold_median']].isna().all().all())
    aggregate = pd.read_csv(base / 'aggregate_formula_gate.csv')
    c.check('unknown_composition_formula_not_invented', set(aggregate.field) == {'kcalperc','esters_sum','aroma_hops_sum','acids_sum','sulfur_sum'} and not aggregate.formula_verified.any() and aggregate[['components','weights','composition_unit']].isna().all().all())
    w, cached = load_workbook(DATA / '3.xlsx', data_only=False), load_workbook(DATA / '3.xlsx', data_only=True)
    marks = []
    for sheet in w:
        if sheet.title == 'summary':
            continue
        occupied = set()
        for row in sheet:
            for cell in row:
                if cell.data_type == 'f':
                    for coordinate in re.findall(r'ISBLANK\(([A-Z]+\d+)\)', cell.value):
                        if sheet[coordinate].value is not None:
                            occupied.add(coordinate)
        marks.append(len(occupied))
    scores = [cell.value for row in cached['summary'].iter_rows(min_row=2) for cell in row[1:51]]
    c.check('12_cards_blank_and_600_zero_caches_not_truth', len(marks) == 12 and sum(marks) == 0 and len(scores) == 600 and all(v == 0 for v in scores))
    tree = html.fromstring((base / 'public/article_PMC10966102.html').read_bytes())
    text = ' '.join(tree.text_content().split())
    c.check('original_paper_per_taster_seven_point_evidence', all(s in text for s in ['7-point scale', 'Not all panelists were present at every tasting', 'Scores were scaled by standard deviation and mean-centered per taster']))
    gate = json.loads((base / 'score_identification_gate.json').read_text())
    c.check('score_and_external_validation_gate_remains_closed', gate['original_0_6_identified'] is False and gate['original_score_output'] is None and gate['external_validation_new_sample_claim_permitted'] is False and gate['aggregate_hard_equalities_permitted'] is False and gate['stale_hops_chemical_nonincrease_verifiable'] is False)
    c.numbers.update(public_max_abs_difference=public_errors, maximum_log10_error=max(log_errors), chemical_missing_cells=int(x[features].isna().sum().sum()), panel_beer_id_unique=int(y.beer_id.nunique()))
