#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check manuscript provenance and unchanged evidence, without rerunning models.

Stdlib only. Run after render_main_v2.py. This is document/integrity validation,
not an additional run of the 1112-check independent scientific audit.
AI-assisted development: DeepSeek Harness, gpt-6.1-sol, 2026-10-24.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PAPER = ROOT / 'paper'
OUT = ROOT / 'output/manuscript_v2'
RESEARCH = ROOT / 'output/research_v2'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    checks = []

    def check(name, condition, details=None):
        checks.append({'check': name, 'status': 'pass' if condition else 'fail', 'details': details})

    snapshot = load(OUT / 'input_snapshot.json')
    changed = [p for p, expected in snapshot['files'].items()
               if not (REPO / p).is_file() or sha256(REPO / p) != expected]
    check('preexisting_paper_code_and_research_files_unchanged', not changed,
          {'count': len(snapshot['files']), 'changed': changed})

    frozen = load(RESEARCH / 'baseline_manifest.json')
    changed = [p for p, expected in frozen['files'].items()
               if not (REPO / p).is_file() or sha256(REPO / p) != expected]
    check('frozen_206_files_unchanged', not changed, {'count': len(frozen['files']), 'changed': changed})
    check('protocol_unchanged', sha256(ROOT / 'code/research_v2/protocol.json') == frozen['protocol_sha256'])
    gate_changed = [p for p, expected in frozen['stage_one_gate_hashes'].items()
                    if sha256(RESEARCH / 'evidence' / p) != expected]
    check('frozen_four_evidence_gates_unchanged', not gate_changed, gate_changed)

    replay = load(RESEARCH / 'reproduction_checks.json')
    audit = load(RESEARCH / 'audit/checks.json')
    check('existing_scientific_audit_receipt_passed', audit['complete_audit'] and
          audit['status'] == 'passed' and audit['check_count'] == 1112 and audit['failure_count'] == 0,
          'Existing scientific audit receipt; not a new scientific audit.')
    artifacts = replay['scientific_replay']['artifacts']
    changed = [a['artifact'] for a in artifacts
               if sha256(RESEARCH / a['artifact']) != a['sha256_after']]
    check('104_scientific_artifacts_still_match_replay', len(artifacts) == 104 and not changed, changed)
    changed = [p for p, expected in replay['source_tree_sha256'].items()
               if sha256(ROOT / 'code/research_v2' / p) != expected]
    check('v2_scientific_source_tree_unchanged', not changed,
          {'count': len(replay['source_tree_sha256']), 'changed': changed})

    render = load(PAPER / '主稿_v2排版检查.json')
    check('renderer_used_current_source', sha256(ROOT / render['source']) == render['source_sha256'])
    check('renderer_fingerprint_current', sha256(ROOT / 'code/render_main_v2.py') == render['renderer_sha256'])
    changed = [p for p, expected in render['source_appendix_hashes'].items()
               if sha256(REPO / p) != expected]
    check('all_printed_programs_match_executable_sources', not changed,
          {'programs': render['source_appendix_program_count'], 'changed': changed})
    changed = [p for p, expected in render['deliverable_sha256'].items()
               if sha256(ROOT / p) != expected]
    check('delivered_docx_and_pdfs_match_render_receipt', not changed, changed)
    check('body_with_references_and_short_appendix_within_30_pages',
          0 < render['main_plus_reference_and_short_appendix_pages'] <= 30,
          render['main_plus_reference_and_short_appendix_pages'])
    check('docx_has_native_equations_and_images', render['docx_native_math_elements'] > 10
          and render['docx_embedded_images'] >= 5,
          {'math': render['docx_native_math_elements'], 'images': render['docx_embedded_images']})

    source = (PAPER / '主稿_v2.md').read_text(encoding='utf-8')
    body_pdf = (OUT / '正文PDF提取.txt').read_text(encoding='utf-8')
    for label, pattern in [('Q1_RMSE', r'0\.480(?:869|9)'),
                           ('Q1_primary', r'0\.861(?:376|4)'),
                           ('Q1_coverage', r'89\.104'),
                           ('Q2_frequency', r'0\.329(?:867|9)'),
                           ('Q3_real_baseline', r'0\.565(?:849|8)'),
                           ('Q3_main_distance', r'0\.645(?:666|7)')]:
        check('core_result_present_in_source_and_pdf/' + label,
              bool(re.search(pattern, source)) and bool(re.search(pattern, body_pdf)))
    check('no_local_identity_in_visible_body', not re.search(r'b612-lp|/Users/|B612-LP', body_pdf))
    for forbidden in ['核心须人工完成', 'AI受限']:
        check('no_unrequested_restriction_boilerplate/' + forbidden, forbidden not in source)

    with zipfile.ZipFile(ROOT / render['docx']) as archive:
        check('docx_crc_and_xml_valid', archive.testzip() is None)
        xml = archive.read('word/document.xml').decode('utf-8')
        check('docx_page_number_restart_and_toc', 'TOC ' in xml and 'w:start="1"' in xml)
        metadata = archive.read('docProps/core.xml').decode('utf-8')
        check('docx_metadata_anonymous', not re.search(r'b612-lp|B612-LP', metadata))
    notice = render['ai_notice']
    check('ai_disclosure_matches_rendered_source', sha256(ROOT / notice['source']) == notice['source_sha256']
          and sha256(ROOT / notice['pdf']) == notice['pdf_sha256'])
    figure = load(OUT / 'figure_checks.json')
    check('workflow_figure_source_current', sha256(ROOT / 'code/plot_main_v2.py') == figure['source_sha256'])

    failures = [item for item in checks if item['status'] == 'fail']
    report = {'status': 'fail' if failures else 'pass',
              'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'scope': 'Document rendering/provenance and preservation checks only; no model fitting or new external validation.',
              'check_count': len(checks), 'failure_count': len(failures), 'checks': checks,
              'manuscript_sha256': sha256(PAPER / '主稿_v2.md'), 'checker_sha256': sha256(Path(__file__))}
    (OUT / 'integration_checks.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'checks'}, ensure_ascii=False, indent=2))
    if failures:
        raise AssertionError(json.dumps(failures, ensure_ascii=False))


if __name__ == '__main__':
    main()
