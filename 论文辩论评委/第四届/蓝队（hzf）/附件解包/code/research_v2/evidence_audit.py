#!/usr/bin/python3
"""Reproducible read-only source/attachment audit (Python 3.9).
AI-assisted: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
Run: /usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_audit.py
Network: none. Public sources are acquired separately by evidence_fetch.py.
Only output/research_v2/evidence/ is written. Nothing is imputed or repaired.
"""
import datetime as dt
import hashlib
import json
import platform
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from lxml import html

TRACK = Path(__file__).resolve().parents[2]
ROOT = TRACK.parent
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUT = TRACK / 'output/research_v2/evidence'
PUBLIC = OUT / 'public'
PUB_XLSX = PUBLIC / 'Supplemental Files and Figure source files.xlsx'
ARTICLE = 'https://pmc.ncbi.nlm.nih.gov/articles/PMC10966102/'
ZENODO = 'https://zenodo.org/records/10653704'
PUB_URL = 'https://zenodo.org/api/records/10653704/files/Supplemental%20Files%20and%20Figure%20source%20files.xlsx/content'
DATE = '2026-10-23'
META = ['beer', 'beer_id', 'tasting_category_fine']
SUMS = ['esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum']
DEFECTS = ['DMS', 'X2.3.butanedione', 'X4VG', 'X.E..2.nonenal', 'acetaldehyde', 'DES', 'H2S', 'MeSH', 'SO2.mg.L.']
TOL = 5e-8  # stricter than published decimal precision; not a calibration tolerance


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    if isinstance(obj, np.generic):
        return clean(obj.item())
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    if isinstance(obj, Path):
        return str(obj.relative_to(ROOT))
    return obj


def js(name, obj):
    (OUT / name).write_text(json.dumps(clean(obj), ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def csv(name, rows, columns=None):
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows, columns=columns)
    frame.to_csv(OUT / name, index=False)
    return frame


def protected():
    # Input and v1/paper fingerprints are checked before/after THIS script run.
    # This is not a substitute for the Lead's pre-session baseline manifest.
    files = list(DATA.glob('*'))
    for base in [TRACK / 'paper', TRACK / 'code', TRACK / 'output']:
        for p in base.rglob('*'):
            if not p.is_file() or 'research_v2' in p.parts or '__pycache__' in p.parts:
                continue
            files.append(p)
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(files) if p.is_file()}


def inspect_public(a, y, forum, cal):
    wb = load_workbook(PUB_XLSX, read_only=True, data_only=False)
    inventory = []
    keyword_hits = []
    needles = re.compile(r'raw.sensory|taster|standard.deviation|mean.center|limit.of.detection|\bLOD\b|\bLOQ\b', re.I)
    for sheet in wb:
        formulas = []
        hits = []
        for row in sheet:
            for cell in row:
                value = cell.value
                if cell.data_type == 'f':
                    formulas.append({'cell': cell.coordinate, 'formula': value})
                if isinstance(value, str) and needles.search(value):
                    hits.append({'sheet': sheet.title, 'cell': cell.coordinate, 'text': value})
        # Only counts for public validation subjects; no personal/browser/IP values exported.
        inventory.append({'sheet': sheet.title, 'rows_including_header': sheet.max_row, 'columns': sheet.max_column,
                          'formula_count': len(formulas), 'header': [str(c.value) if c.value is not None else '' for c in sheet[1]],
                          'matching_keyword_cells': len(hits)})
        keyword_hits.extend(h for h in hits if not h['sheet'].startswith('Validation Results'))
    csv('public_workbook_inventory.csv', inventory)
    js('public_raw_anchor_search.json', {'scope': 'Every sheet/header/text cell/formula in the downloaded author workbook, selected author data-handling Rmd files, article Methods. Not a universal nonexistence claim.',
                                       'date': DATE, 'keyword_hits_excluding_validation_person_metadata': keyword_hits,
                                       'raw_250_panel_file_located': False,
                                       'referenced_but_not_in_zenodo_file_list': ['Raw_Sensory_data_Trained_panel.csv', 'Mapping_ColumnNames_short.csv'],
                                       'raw_reference_locator': 'Sensory data quality control - ANOVA on repeated samples.Rmd:22-26',
                                       'validation_results_boundary': 'Validation Results 1-3 are separate spiking/validation experiments with 8 named targets, not an identified 250 x 50 original panel-score table.'})
    align = []
    id_rows = []
    for i, local in [(1, a), (4, y), (7, forum)]:
        source = pd.read_excel(PUB_XLSX, sheet_name='Supplementary File S%d' % i)
        values = local.columns[3:]
        xx = local.set_index('beer'); yy = source.set_index('beer').reindex(xx.index)
        err = np.abs(xx[values].to_numpy(float) - yy[values].to_numpy(float))
        ids = xx.beer_id != yy.beer_id
        align.append({'local': '%d.csv' % i, 'public_sheet': 'Supplementary File S%d' % i, 'rows': len(local),
                      'same_columns': list(local.columns) == list(source.columns), 'same_beer_order': local.beer.tolist() == source.beer.tolist(),
                      'style_equal': bool((xx.tasting_category_fine == yy.tasting_category_fine).all()),
                      'feature_max_abs_difference': float(np.nanmax(err)), 'same_feature_missing_mask': bool(xx[values].isna().equals(yy[values].isna())),
                      'beer_id_mismatches': int(ids.sum()), 'local_beer_id_unique': int(local.beer_id.nunique()),
                      'public_beer_id_unique': int(source.beer_id.nunique()), 'is_new_external_dataset': False,
                      'source_url': PUB_URL, 'retrieval_date': DATE})
        for beer in xx.index[ids]:
            id_rows.append({'local': '%d.csv' % i, 'beer': int(beer), 'local_beer_id': format(xx.loc[beer, 'beer_id'], '.0f'),
                            'public_beer_id': format(yy.loc[beer, 'beer_id'], '.0f'), 'join_policy': 'beer_only; beer_id is metadata, not a safe key'})
    csv('public_attachment_alignment.csv', align)
    csv('identifier_disagreements.csv', id_rows)
    # Existing 8.xlsx is also a subset of the author source, not an independent measurement.
    public_cal = pd.read_excel(PUB_XLSX, sheet_name='Calibrated chemical dataset').set_index('beer').reindex(cal.index)
    ce = np.abs(cal.iloc[:, 2:].to_numpy(float) - public_cal.iloc[:, 2:].to_numpy(float))
    js('calibration_public_alignment.json', {'same_columns': list(cal.columns) == list(public_cal.columns),
                                           'same_numeric_missing_mask': bool(cal.iloc[:, 2:].isna().equals(public_cal.iloc[:, 2:].isna())),
                                           'max_abs_difference': float(np.nanmax(ce)), 'new_external_dataset': False})
    return align


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    before = protected()
    original = {p.name: sha(p) for p in DATA.glob('*') if p.is_file()}
    audit_old = json.loads((TRACK / 'output/audit/attachment_evidence.json').read_text(encoding='utf-8'))
    legacy_equal = {k: original[k] == v['sha256'] for k, v in audit_old.items() if k in original}
    a = pd.read_csv(DATA / '1.csv')
    y = pd.read_csv(DATA / '4.csv')
    forum = pd.read_csv(DATA / '7.csv')
    features = list(a.columns[3:]); targets = list(y.columns[3:])
    aa = a.set_index('beer')
    cal = pd.read_excel(DATA / '8.xlsx', sheet_name='Calibrated chemical dataset').set_index('beer').reindex(aa.index)
    ref = pd.read_excel(DATA / '8.xlsx', sheet_name='Sensory thresholds')
    ref['source_excel_row'] = np.arange(2, len(ref) + 2)
    assert ref.field_name_R.is_unique
    ref_index = ref.set_index('field_name_R')
    names = pd.read_excel(DATA / '8.xlsx', sheet_name='Sensory names')
    names['source_excel_row'] = np.arange(2, len(names) + 2)
    names = names[names.dataset == 'Trained panel']
    csv('sensory_dictionary_50.csv', names)
    public_align = inspect_public(a, y, forum, cal)
    raw_table = pd.read_excel(PUB_XLSX, sheet_name='Supplementary Table S1').fillna('')
    raw_table.columns = [str(c).strip() for c in raw_table.columns]
    raw_table['name_key'] = raw_table['Compound'].astype(str).str.strip().str.lower()
    assay = raw_table.drop_duplicates('name_key').set_index('name_key')
    dictionary = []; transforms = []; anomalies = []; cal_mismatch = []
    log_cols = features[:37]
    assert len(log_cols) == 37 and log_cols[-1] == 'kcalperc'
    for pos, c in enumerate(features, 1):
        x = aa[c].astype(float)
        meta = ref_index.loc[c]
        unit = meta['unit'] if pd.notna(meta['unit']) else 'unknown/not stated'
        role = 'calculated_attribute' if c in SUMS + ['kcalperc'] else 'measured_chemical_or_physicochemical_property'
        mode = 'log10_calibrated_positive_pairs' if c in log_cols else ('calibrated_native_with_pairwise_disagreements' if c in cal else 'native_stored_scale_unresolved')
        d = {'feature_index_1_based': pos, 'csv_column_1_based': pos + 3, 'field': c,
             'chemical_name': meta['chemical_name'], 'field_name_python': meta['field_name_python'], 'role': role,
             'origin': meta['origin_paper'], 'calibrated_flag': meta['calibrated'], 'declared_physical_unit': unit,
             'stored_scale': mode, 'physical_conversion_rule': '10**x; positive substitute at censored/nonpositive source values' if c in log_cols else ('identity on primary 1.csv; do not replace with 8.xlsx' if c in cal else 'no physical-unit inverse certified'),
             'missing_count': int(x.isna().sum()), 'missing_fraction': float(x.isna().mean()), 'finite_count': int(np.isfinite(x).sum()),
             'stored_min': float(x.min()), 'stored_q1': float(x.quantile(.25)), 'stored_median': float(x.median()), 'stored_q3': float(x.quantile(.75)), 'stored_max': float(x.max()),
             'stored_unique_count': int(x.nunique()), 'stored_mode': float(x.mode().iloc[0]), 'stored_mode_count': int(x.value_counts().iloc[0]),
             'threshold_mean': meta['threshold_mean'], 'threshold_median': meta['threshold_median'],
             'threshold_is_safety_limit': False, 'lod_or_loq': 'unknown; threshold != analytical LOD/LOQ',
             'metadata_locator': '8.xlsx / Sensory thresholds / row %d' % int(meta.source_excel_row),
             'public_metadata_locator': 'Sensory thresholds!A%d:K%d' % (meta.source_excel_row, meta.source_excel_row),
             'public_url': PUB_URL, 'retrieval_date': DATE}
        name_key = str(meta['chemical_name']).strip().lower()
        if name_key in assay.index:
            r = assay.loc[name_key]
            d.update(compound_class=r['Compound class'], detection_method=r['Method of detection'],
                     detection_method_evidence='Public workbook / Supplementary Table S1 / exact stripped compound-name match')
        else:
            d.update(compound_class='unknown/unmatched', detection_method='unknown/unmatched', detection_method_evidence='No fuzzy-name inference')
        for beer in x.index[x.isna()]:
            anomalies.append({'issue': 'missing_primary', 'beer': int(beer), 'field': c, 'primary_value': None, 'reference_value': None,
                              'action': 'retain; train-fold-only imputation; source truth unknown'})
        q1, q3 = x.quantile([.25, .75]); iqr = q3 - q1
        if iqr > 0:
            for beer in x.index[(x < q1 - 3 * iqr) | (x > q3 + 3 * iqr)]:
                anomalies.append({'issue': 'stored_scale_outer_fence_3IQR_descriptive', 'beer': int(beer), 'field': c,
                                  'primary_value': float(x.loc[beer]), 'reference_value': None,
                                  'action': 'review only; not a chemical validity test; do not delete to improve metrics'})
        if c in cal:
            z = cal[c].astype(float)
            valid = x.notna() & z.notna(); positive = valid & (z > 0)
            logerr = np.abs(x[positive] - np.log10(z[positive]))
            rawerr = np.abs(x[valid] - z[valid])
            expected = np.log10(z.where(z > 0)) if c in log_cols else z
            discrepancy = valid & z.gt(0) & ((x - expected).abs() > TOL)
            row = {'field': c, 'scale_policy': mode, 'valid_pairs': int(valid.sum()), 'positive_pairs': int(positive.sum()),
                   'positive_log10_max_abs_error': float(logerr.max()), 'native_max_abs_error': float(rawerr.max()),
                   'native_close_fraction': float((rawerr <= TOL).mean()), 'calibrated_zero_count': int(z.eq(0).sum()),
                   'calibrated_negative_count': int(z.lt(0).sum()), 'calibrated_missing_count': int(z.isna().sum()),
                   'positive_pair_disagreements_under_policy': int(discrepancy.sum()), 'tolerance': TOL,
                   'source': '1.csv joined to 8.xlsx / Calibrated chemical dataset by beer'}
            transforms.append(row)
            d.update({k: row[k] for k in ['positive_pairs', 'calibrated_zero_count', 'calibrated_negative_count', 'positive_pair_disagreements_under_policy']})
            for beer in z.index[z.le(0) | (z.isna() & x.notna())]:
                anomalies.append({'issue': 'calibration_nonpositive_or_missing', 'beer': int(beer), 'field': c,
                                  'primary_value': float(x.loc[beer]) if pd.notna(x.loc[beer]) else None,
                                  'reference_value': float(z.loc[beer]) if pd.notna(z.loc[beer]) else None,
                                  'action': 'not a measured positive concentration; do not infer analytical LOD or reverse censoring'})
            for beer in x.index[discrepancy]:
                cal_mismatch.append({'beer': int(beer), 'field': c, 'primary_value': x.loc[beer], 'reference_value': z.loc[beer],
                                     'policy': mode, 'action': 'use immutable 1.csv as primary; retain discrepancy; no silent correction'})
        dictionary.append(d)
    dictionary = csv('chemical_dictionary_231.csv', dictionary)
    tf = csv('transform_evidence_70.csv', transforms)
    af = csv('anomaly_review_queue.csv', anomalies)
    cm = csv('calibration_disagreements.csv', cal_mismatch)
    csv('missingness_231.csv', dictionary[['field', 'missing_count', 'missing_fraction']])
    # Explicit local sample alignment and collision audit, independent of row order.
    sample = aa[META[1:]].copy()
    local_checks = []
    for label, frame in [('4.csv', y), ('7.csv', forum), ('8.xlsx / calibrated', cal.reset_index())]:
        x = frame.set_index('beer').reindex(aa.index)
        local_checks.append({'table': label, 'rows': len(frame), 'beer_unique': bool(frame.beer.is_unique),
                             'same_beer_set': set(frame.beer) == set(a.beer), 'same_beer_order': frame.beer.tolist() == a.beer.tolist(),
                             'style_mismatches': int((x.tasting_category_fine != aa.tasting_category_fine).sum()),
                             'beer_id_mismatches_against_1': int((x.beer_id != aa.beer_id).sum()), 'beer_id_unique': int(frame.beer_id.nunique())})
        sample[label + '_beer_id'] = x.beer_id.map(lambda v: format(v, '.0f'))
        sample[label + '_style'] = x.tasting_category_fine
    sample['beer_id'] = sample.beer_id.map(lambda v: format(v, '.0f'))
    csv('sample_alignment_250.csv', sample.reset_index())
    csv('sample_alignment_summary.csv', local_checks)
    csv('style_counts.csv', a.groupby('tasting_category_fine').size().rename('count').reset_index())
    # No score recalculation: examine cached values and all referenced selection cells.
    w = load_workbook(DATA / '3.xlsx', data_only=False)
    wc = load_workbook(DATA / '3.xlsx', data_only=True)
    card_rows = []; card_references = []
    for s in w.sheetnames:
        if s == 'summary':
            continue
        marked = set()
        for row in w[s]:
            for cell in row:
                if cell.data_type != 'f':
                    continue
                for coordinate in re.findall(r'ISBLANK\(([A-Z]+\d+)\)', cell.value):
                    if w[s][coordinate].value is not None:
                        marked.add(coordinate)
        card_rows.append({'sheet': s, 'displayed_beer_number': w[s]['S3'].value, 'nonempty_score_selections': len(marked),
                          'original_250_sample_mapping': 'unverified; displayed form number is not proof of original sample identity'})
    for row in w['summary'].iter_rows(min_row=2):
        for cell in row[1:51]:
            card_references.append({'cell': cell.coordinate, 'target_card_label': w['summary'].cell(1, cell.column).value,
                                    'formula': cell.value, 'cached_value': wc['summary'][cell.coordinate].value})
    csv('scoring_card_checks.csv', card_rows)
    cardrefs = csv('scoring_card_references.csv', card_references)
    yd = y[targets]
    csv('target_distribution_50.csv', [{'target': c, 'mean': yd[c].mean(), 'sd_population': yd[c].std(ddof=0), 'min': yd[c].min(), 'max': yd[c].max(), 'missing': int(yd[c].isna().sum())} for c in targets])
    # Nine pre-existing protected chemical endpoints: explicit units, missing threshold stays NA.
    defects = []
    for c in DEFECTS:
        r = ref_index.loc[c]
        defects.append({'field': c, 'unit': r.unit, 'stored_scale': 'log10' if c in log_cols else 'identity_native',
                        'concentration_rule': '10**x (positive substitute possible)' if c in log_cols else 'x; source missing remains unknown',
                        'threshold_mean': r.threshold_mean, 'threshold_median': r.threshold_median,
                        'missing_primary': int(aa[c].isna().sum()), 'calibration_zero_count': int(cal[c].eq(0).sum()),
                        'threshold_interpretation': 'sensory detection literature reference, not universal acceptability or safety limit',
                        'source_url': PUB_URL, 'locator': 'Sensory thresholds!A%d:K%d' % (r.source_excel_row, r.source_excel_row), 'date': DATE})
    csv('protected_defect_units_thresholds.csv', defects)
    ratio_rows = []
    for left, right in [('ethyl_hexanoate', 'ethyl_octanoate'), ('ethyl_acetate', 'isopentyl_acetate'), ('isoamyl_alcohol', 'isobutanol')]:
        ratio_rows.append({'left': left, 'right': right, 'left_unit': ref_index.loc[left, 'unit'], 'right_unit': ref_index.loc[right, 'unit'],
                           'both_log10': left in log_cols and right in log_cols,
                           'same_declared_unit': ref_index.loc[left, 'unit'] == ref_index.loc[right, 'unit'],
                           'feature_definition': left + ' - ' + right, 'interpretation': 'log10 concentration ratio on positive calibrated pairs; censored values use substitutes',
                           'source_url': PUB_URL, 'locator': 'Sensory thresholds + calibrated dataset; empirical paired log10 audit', 'date': DATE})
    csv('q1_log_ratio_gate.csv', ratio_rows)
    # Source-backed calculated-property label is not a verified numerical composition identity.
    aggregates = []
    for c in ['kcalperc'] + SUMS:
        aggregates.append({'field': c, 'is_calculated_attribute': True, 'formula_verified': False,
                           'components': None, 'weights': None, 'composition_unit': None,
                           'stored_scale_evidence': 'log10_calibrated_positive_pairs' if c == 'kcalperc' else 'native_stored_scale_unresolved',
                           'source_url': ARTICLE + '#Sec3', 'locator': 'Results: five attributes calculated from individually measured compounds', 'date': DATE,
                           'search_scope': 'Article Methods/Results, all author workbook formulas/text, two figure Rmd files and sensory QC Rmd, Zenodo manifest',
                           'permitted_claim': 'calculated/composite label only; no hard composition equality, no fitted weights called known formula'})
    csv('aggregate_formula_gate.csv', aggregates)
    # Preserve article text with section identifiers for precise, locally auditable quotations.
    tree = html.fromstring((PUBLIC / 'article_PMC10966102.html').read_bytes())
    sections = []
    for elem in tree.xpath('//section[@id]'):
        sid = elem.get('id')
        if sid and re.match(r'^Sec\d+$', sid):
            title = ' '.join(elem.xpath('./h2/text()|./h3/text()|./h4/text()|./h5/text()'))
            sections.append({'id': sid, 'heading': title, 'text': ' '.join(elem.text_content().split())})
    js('article_sections.json', sections)
    checks = {
        'python_3_9_compatible_runtime': sys.version_info[:2] == (3, 9),
        'dictionary_exact_231_unique_fields': len(dictionary) == 231 and dictionary.field.is_unique and dictionary.field.tolist() == features,
        '50_trained_panel_semantic_targets': len(names) == 50 and set(names.R_name) == set(targets),
        'all_input_hashes_match_v1_audit': all(legacy_equal.values()),
        'all_37_positive_pair_log10_errors_below_tolerance': bool((tf.iloc[:37].positive_log10_max_abs_error < TOL).all()),
        'all_public_feature_tables_match_to_tolerance': all(v['feature_max_abs_difference'] < TOL and v['same_feature_missing_mask'] for v in public_align),
        'all_local_tables_join_by_unique_beer_and_matching_style': all(v['beer_unique'] and v['same_beer_set'] and v['style_mismatches'] == 0 for v in local_checks),
        'all_12_cards_have_no_score_selection': len(card_rows) == 12 and all(r['nonempty_score_selections'] == 0 for r in card_rows),
        'all_600_cached_card_scores_are_zero_not_raw_truth': len(cardrefs) == 600 and cardrefs.cached_value.eq(0).all(),
        'q1_ratio_units_verified': all(r['same_declared_unit'] and r['both_log10'] for r in ratio_rows),
    }
    gate = {
        'original_0_6_identified': False, 'original_score_output': None,
        'processed_sensory_training_permitted': True, 'proxy_0_6_permitted_if_explicit': True,
        'external_validation_new_sample_claim_permitted': False,
        'original_data_processing': 'Original paper: mean-center and SD-scale per taster; average across panelists; participation varies. Not a single beer-level/attribute-level z inverse.',
        'necessary_missing_information': ['per-taster original scores or identified raw anchors', 'taster/attribute normalization domain and ddof/parameters', 'beer-session-taster mapping, exclusions and aggregation weights', 'confirmed 50 target spelling/formula corrections'],
        'raw_score_search_result': 'Not located within the finite sources inspected; not a claim that no public raw scores exist anywhere.',
        'aggregate_hard_equalities_permitted': False,
        'stale_hops_chemical_nonincrease_verifiable': False,
        'stale_hops_reason': 'Sensory attribute; no one-to-one chemical concentration/threshold established in the inspected sources.',
        'all_unknown_lod_and_thresholds_remain_null': True,
        'checks': clean(checks)}
    js('score_identification_gate.json', gate)
    after = protected()
    assert before == after, 'Protected v1/paper/attachments changed during audit execution'
    checks['protected_files_unchanged_during_run'] = before == after
    js('checks.json', checks)
    source_manifest = json.loads((PUBLIC / 'download_manifest.json').read_text(encoding='utf-8'))
    manifest = {'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'python_executable': sys.executable,
                'python_version': platform.python_version(), 'platform': platform.platform(),
                'packages': {'numpy': np.__version__, 'pandas': pd.__version__, 'openpyxl': openpyxl.__version__},
                'command': '/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_audit.py',
                'network_in_audit': 'none', 'fetch_network': 'known public GET URLs only, no attachment upload',
                'source_files': source_manifest, 'attachment_hashes': original, 'legacy_attachment_hash_checks': legacy_equal,
                'protected_files_before': before, 'protected_files_unchanged_during_run': before == after,
                'code_sha256': {str(p.relative_to(ROOT)): sha(p) for p in Path(__file__).parent.glob('evidence*.py')},
                'summary': {'n': len(a), 'p': len(features), 'q': len(targets), 'chemical_missing_cells': int(aa[features].isna().sum().sum()),
                            'transform_groups': {'verified_log10_positive_pairs': 37, 'additional_calibrated_native_with_disagreements': len(tf) - 37, 'remaining_native_unresolved': len(features) - len(tf)},
                            'calibration_pair_disagreements': len(cm), 'anomaly_review_rows': len(af), 'checks_all_passed': all(bool(v) for v in checks.values())}}
    js('run_manifest.json', manifest)
    print(json.dumps(clean({'checks': checks, 'summary': manifest['summary'], 'public_alignment': public_align, 'local_alignment': local_checks}), ensure_ascii=False, indent=2))
    assert all(bool(v) for v in checks.values()), 'One or more evidence checks failed'


if __name__ == '__main__':
    main()
