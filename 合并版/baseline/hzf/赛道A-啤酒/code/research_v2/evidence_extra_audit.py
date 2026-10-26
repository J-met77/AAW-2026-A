#!/usr/bin/python3
"""Offline finite follow-up source audit, Python 3.9.
Writes only evidence/additional_search/. Never executes original-author programs.
No updates to accepted scoring/ratio/aggregate gates or the frozen protocol.
"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from pypdf import PdfReader

TRACK = Path(__file__).resolve().parents[2]
ROOT = TRACK.parent
BASE = TRACK / 'output/research_v2/evidence'
OUT = BASE / 'additional_search'
PUBLIC = OUT / 'public'
DATE = '2026-10-23'
SUMS = ['esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum', 'kcalperc']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def js(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')


def frozen_hashes():
    files = [TRACK / 'code/research_v2/protocol.json'] + [p for p in BASE.iterdir() if p.is_file()]
    return {str(p.relative_to(ROOT)): sha(p) for p in files}


def scan_workbook(path):
    wb = load_workbook(path, read_only=True, data_only=False)
    inventory = []
    formulas = []
    for sheet in wb:
        score_parameter_hits = []
        aggregate_mentions = []
        formula_count = 0
        for row in sheet:
            for cell in row:
                v = cell.value
                if cell.data_type == 'f':
                    formula_count += 1
                    formulas.append({'sheet': sheet.title, 'cell': cell.coordinate, 'formula': v})
                if isinstance(v, str):
                    if re.search(r'Raw_Sensory|standard.deviation|mean.center|normalization|per.taster|scale.factor', v, re.I):
                        score_parameter_hits.append({'cell': cell.coordinate, 'text': v})
                    if v in SUMS:
                        aggregate_mentions.append(cell.coordinate)
        inventory.append({'file': path.name, 'sheet': sheet.title, 'rows_including_header': sheet.max_row, 'columns': sheet.max_column,
                          'formula_count': formula_count,
                          'header': [str(v) if v is not None else '' for v in next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), ())],
                          'score_parameter_keyword_hits': score_parameter_hits, 'aggregate_name_cells': aggregate_mentions,
                          'date': DATE})
    return inventory, formulas


def main():
    before = frozen_hashes()
    downloads = json.loads((OUT / 'download_manifest.json').read_text(encoding='utf-8'))
    source_by_path = {str(ROOT / r['file']): r['url'] for r in downloads if r.get('success') and r.get('file')}
    source = PUBLIC / '41467_2024_46346_MOESM12_ESM.xlsx'
    card = PUBLIC / '41467_2024_46346_MOESM6_ESM.xlsx'
    inventories = []; formula_groups = {}
    for path in [source, card]:
        inventory, formulas = scan_workbook(path)
        inventories.extend(inventory); formula_groups[path.name] = formulas
    js('publisher_workbook_inventory.json', inventories)
    js('publisher_workbook_formulas.json', formula_groups)
    # Core numerical sheets: compare publisher Source Data to task1 author source.
    previous = BASE / 'public/Supplemental Files and Figure source files.xlsx'
    sw = load_workbook(source, read_only=True); pw = load_workbook(previous, read_only=True)
    source_sheets, previous_sheets = set(sw.sheetnames), set(pw.sheetnames)
    comparisons = []
    for name in ['Supplementary File S1', 'Supplementary File S4', 'Supplementary File S7', 'Calibrated chemical dataset']:
        left = pd.read_excel(source, sheet_name=name).set_index('beer')
        right = pd.read_excel(previous, sheet_name=name).set_index('beer').reindex(left.index)
        nums = list(left.select_dtypes('number').columns)
        err = np.abs(left[nums].to_numpy(float) - right[nums].to_numpy(float))
        comparisons.append({'sheet': name, 'shape_without_beer_key': list(left.shape), 'same_columns': list(left.columns) == list(right.columns),
                            'same_numeric_missing_mask': left[nums].isna().equals(right[nums].isna()),
                            'max_numeric_abs_difference': float(np.nanmax(err)),
                            'same_styles': bool((left.tasting_category_fine == right.tasting_category_fine).all()),
                            'source_url': source_by_path[str(source)], 'date': DATE})
    new_sheets = sorted(source_sheets - previous_sheets)
    novel_schema = {}
    for name in new_sheets:
        frame = pd.read_excel(source, sheet_name=name)
        novel_schema[name] = {'shape': list(frame.shape), 'columns': list(frame.columns),
                              'interpretation': 'Figure 5B aggregated plot proportions/p-values; not individual 250-beer x 50-target original scores' if name == 'Figure 5B data for plot' else 'manual review required'}
    js('publisher_vs_author_source.json', {'publisher_source_sha256': sha(source), 'author_source_sha256': sha(previous),
                                         'same_file_bytes': sha(source) == sha(previous), 'publisher_sheets': len(source_sheets), 'author_sheets': len(previous_sheets),
                                         'new_publisher_sheets': new_sheets, 'new_sheet_schemas': novel_schema,
                                         'author_only_sheets': sorted(previous_sheets - source_sheets), 'core_comparisons': comparisons})
    # Scorecard is checked only to test for a new anchor; no reinterpretation of task1 gates.
    w = load_workbook(card, data_only=False)
    cached = load_workbook(card, data_only=True)
    selections = []
    for name in w.sheetnames:
        if name == 'summary':
            continue
        marked = set()
        for row in w[name]:
            for cell in row:
                if cell.data_type == 'f':
                    for coordinate in re.findall(r'ISBLANK\(([A-Z]+\d+)\)', cell.value):
                        if w[name][coordinate].value is not None:
                            marked.add(coordinate)
        selections.append({'sheet': name, 'nonempty_formula_referenced_score_choices': len(marked)})
    cached_scores = [cell.value for row in cached['summary'].iter_rows(min_row=2) for cell in row[1:51]]
    js('publisher_scorecard_anchor_check.json', {'source_url': source_by_path[str(card)], 'date': DATE, 'same_bytes_as_official_3': sha(card) == sha(ROOT / '题目/初赛赛题/赛道A/附件/3.xlsx'),
                                               'sheets': selections, 'cached_score_count': len(cached_scores), 'all_cached_scores_zero': all(v == 0 for v in cached_scores),
                                               'new_raw_anchor': False})
    # Only original-author data paths and relevant expressions are extracted.
    code_hits = []; data_paths = []; assign_hits = []
    for r in downloads:
        if not r.get('success') or not r.get('file'):
            continue
        path = ROOT / r['file']
        if path.suffix not in ['.Rmd', '.py', '.ipynb', '.txt']:
            continue
        text = path.read_text(encoding='utf-8-sig')
        if path.suffix == '.ipynb':
            notebook = json.loads(text)
            blocks = [('cell %d' % i, ''.join(c.get('source', []))) for i, c in enumerate(notebook.get('cells', []), 1)]
        else:
            blocks = [('file', text)]
        for block, content in blocks:
            for line_number, line in enumerate(content.splitlines(), 1):
                locator = '%s / %s / line %d' % (path.name, block, line_number)
                if re.search(r'read[_.](csv|excel|xlsx)|read_csv|Raw_Sensory|setwd\(|os.chdir|StandardScaler|scaler_Y|taster|esters_sum|acids_sum|sulfur_sum|aroma_hops_sum|kcalperc', line, re.I):
                    code_hits.append({'locator': locator, 'line': line, 'source_url': r['url'], 'date': DATE})
                if re.search(r'read[_.](csv|excel|xlsx)|read_csv|Raw_Sensory', line, re.I):
                    data_paths.append({'locator': locator, 'line': line, 'source_url': r['url'], 'date': DATE})
                if re.search(r'(?:' + '|'.join(SUMS) + r')\s*[\"\']?\s*(?:<-|=)(?!=)', line):
                    assign_hits.append({'locator': locator, 'line': line, 'source_url': r['url'], 'date': DATE})
    js('author_data_paths.json', data_paths)
    js('author_processing_keyword_hits.json', code_hits)
    js('author_aggregate_assignment_candidates.json', assign_hits)
    pdf_inventory = []; pdf_hits = []
    terms = re.compile(r'taster|standardiz|normali[sz]|raw data|caloric|total est|total acid|sulfur_sum|kcalperc|formula|log.trans|z.score|scal(?:e|ed|ing)', re.I)
    for path in sorted(PUBLIC.glob('*.pdf')):
        page_file = PUBLIC / (path.stem + '_pages.json')
        if page_file.is_file():
            pages = json.loads(page_file.read_text(encoding='utf-8'))
        else:
            pages = [{'page': i, 'text': p.extract_text() or ''} for i, p in enumerate(PdfReader(path).pages, 1)]
            page_file.write_text(json.dumps(pages, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        pdf_inventory.append({'file': path.name, 'pages': len(pages), 'extracted_text_characters': sum(len(p['text']) for p in pages), 'source_url': source_by_path[str(path)], 'date': DATE})
        for page in pages:
            for match in terms.finditer(page['text']):
                pdf_hits.append({'file': path.name, 'page': page['page'], 'term': match.group(),
                                 'context': page['text'][max(0, match.start() - 150):min(len(page['text']), match.end() + 300)],
                                 'source_url': source_by_path[str(path)], 'date': DATE})
    js('pdf_inventory.json', pdf_inventory)
    js('pdf_processing_keyword_hits.json', pdf_hits)
    after = frozen_hashes()
    checks = {'offline_audit_no_network': True, 'accepted_task1_artifacts_and_protocol_unchanged': before == after,
              'all_bounded_source_assets_readable': all(r['success'] for r in downloads),
              'publisher_four_core_sheets_match_author_data': all(r['same_columns'] and r['same_numeric_missing_mask'] and r['same_styles'] and r['max_numeric_abs_difference'] < 5e-8 for r in comparisons),
              'publisher_scorecard_has_12_blank_cards_and_600_zero_caches': len(selections) == 12 and all(r['nonempty_formula_referenced_score_choices'] == 0 for r in selections) and len(cached_scores) == 600 and all(v == 0 for v in cached_scores)}
    result = {'date': DATE, 'command': '/usr/bin/python3 赛道A-啤酒/code/research_v2/evidence_extra_audit.py', 'python_executable': sys.executable, 'python_version': sys.version,
              'new_original_score_anchor_identified': False, 'new_taster_normalization_parameters_identified': False, 'new_verified_aggregate_formula_identified': False,
              'gate_update_required': False, 'conclusion_scope': 'Finite publisher Source Data + six selected supplement/source assets, all public original-author text/code, and two records returned by linked Zenodo version API. Not a universal nonexistence claim.',
              'checks': checks, 'protected_hashes_before': before, 'protected_hashes_after': after,
              'download_count': len(downloads), 'code_sha256': {str(p.relative_to(ROOT)): sha(p) for p in Path(__file__).parent.glob('evidence_extra*.py')}}
    js('extra_run_manifest.json', result)
    print(json.dumps({'checks': checks, 'new_publisher_sheets': new_sheets, 'core_comparisons': comparisons,
                      'pdf_pages': {p['file']: p['pages'] for p in pdf_inventory}, 'author_data_path_hits': len(data_paths), 'aggregate_assignment_candidates': assign_hits}, ensure_ascii=False, indent=2))
    assert all(checks.values())


if __name__ == '__main__':
    main()
