#!/usr/bin/python3
"""Offline, v2-only reproduction. Never calls the legacy run_all or changes inputs.

Default: rerun the frozen evidence/model/audit entrypoints, compare all existing
v2 scientific CSV/NPZ tables numerically, and verify the preserved v1 fingerprints.
--verify-only: rerun the independent audit without retraining.
--check-integrity: check only the frozen protocol and original files.
Python 3.9; research reanalysis, not independent external scientific validation.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
REPO = WORK.parent
OUT = WORK / 'output/research_v2'
PROTOCOL = HERE / 'protocol.json'
BASELINE = OUT / 'baseline_manifest.json'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_frozen_files():
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    actual = sha256(PROTOCOL)
    if actual != baseline['protocol_sha256']:
        raise AssertionError('Frozen protocol hash changed: ' + actual)
    failures = []
    for relative, expected in baseline['files'].items():
        path = REPO / relative
        if not path.is_file():
            failures.append({'path': relative, 'reason': 'missing'})
        elif sha256(path) != expected:
            failures.append({'path': relative, 'reason': 'sha256_changed'})
    for name, expected in baseline['stage_one_gate_hashes'].items():
        path = OUT / 'evidence' / name
        if not path.is_file() or sha256(path) != expected:
            failures.append({'path': 'evidence/' + name, 'reason': 'frozen_stage_one_gate_changed'})
    if failures:
        raise AssertionError('Preserved input/v1/evidence gate changed: ' + json.dumps(failures, ensure_ascii=False))
    return {'protocol_sha256': actual, 'files_checked': len(baseline['files']),
            'official_input_count': len(baseline['official_inputs']),
            'stage_one_gates_checked': len(baseline['stage_one_gate_hashes']),
            'baseline_commit': baseline['baseline_git_commit'], 'status': 'pass'}


def scientific_snapshot():
    import numpy as np
    import pandas as pd
    snapshot = {}
    for module in ['q1', 'q2', 'q3']:
        directory = OUT / module
        if not directory.exists():
            continue
        for path in sorted(directory.rglob('*')):
            relative = str(path.relative_to(OUT))
            if path.is_file() and (path.name.endswith('.csv') or path.name.endswith('.csv.gz')):
                snapshot[relative] = ('csv', pd.read_csv(path), sha256(path))
            elif path.is_file() and path.suffix == '.npz':
                with np.load(path, allow_pickle=False) as data:
                    snapshot[relative] = ('npz', {k: data[k].copy() for k in data.files}, sha256(path))
    return snapshot


def compare_snapshots(before, after):
    import numpy as np
    import pandas as pd
    if not before:
        return {'status': 'not_tested_first_run', 'reason': 'No previous v2 scientific outputs exist.', 'compared': 0}
    if set(before) != set(after):
        raise AssertionError('Scientific artifact set changed on replay: ' + repr(sorted(set(before) ^ set(after))))
    results = []
    for relative in sorted(before):
        kind, a, old_hash = before[relative]
        kind2, b, new_hash = after[relative]
        if kind != kind2:
            raise AssertionError('Artifact format changed: ' + relative)
        if kind == 'csv':
            pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9, atol=1e-11)
        else:
            if set(a) != set(b):
                raise AssertionError('NPZ keys changed: ' + relative)
            for key in sorted(a):
                if a[key].shape != b[key].shape or a[key].dtype.kind != b[key].dtype.kind:
                    raise AssertionError('NPZ schema changed: ' + relative + '/' + key)
                if a[key].dtype.kind in 'biufc':
                    if not np.allclose(a[key], b[key], rtol=1e-9, atol=1e-11, equal_nan=True):
                        raise AssertionError('NPZ values changed: ' + relative + '/' + key)
                elif not np.array_equal(a[key], b[key]):
                    raise AssertionError('NPZ labels changed: ' + relative + '/' + key)
        results.append({'artifact': relative, 'status': 'pass', 'sha256_before': old_hash,
                        'sha256_after': new_hash, 'byte_identical': old_hash == new_hash})
    return {'status': 'pass', 'compared': len(results), 'rtol': 1e-9, 'atol': 1e-11,
            'note': 'Semantic comparison; compressed file timestamps need not be byte-identical.', 'artifacts': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--verify-only', action='store_true')
    modes.add_argument('--check-integrity', action='store_true')
    args = parser.parse_args()
    started = time.monotonic()
    initial = verify_frozen_files()
    print('Frozen protocol and preserved v1/input integrity:', initial, flush=True)
    if args.check_integrity:
        return
    protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    env = os.environ.copy()
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
        env[name] = '1'
    entrypoints = protocol['entrypoints']
    modules = ['audit'] if args.verify_only else ['evidence', 'q1', 'q2', 'q3', 'audit']
    source_hashes = {name: sha256(HERE / entrypoints[name]) for name in modules}
    source_tree = {str(path.relative_to(HERE)): sha256(path) for path in sorted(HERE.glob('*.py'))}
    previous = {} if args.verify_only else scientific_snapshot()
    steps = []
    failure = None
    try:
        for name in modules:
            script = HERE / entrypoints[name]
            print('\n>>> v2 ' + name + ': ' + script.name, flush=True)
            then = time.monotonic()
            subprocess.run([sys.executable, str(script)], cwd=str(REPO), env=env, check=True)
            if sha256(script) != source_hashes[name]:
                raise AssertionError('Source changed while running: ' + script.name)
            steps.append({'module': name, 'status': 'pass', 'seconds': time.monotonic() - then,
                          'script_sha256': source_hashes[name]})
        final = verify_frozen_files()
        source_after = {str(path.relative_to(HERE)): sha256(path) for path in sorted(HERE.glob('*.py'))}
        if source_after != source_tree:
            raise AssertionError('V2 helper/source tree changed during replay')
        comparison = {'status': 'not_requested_verify_only'} if args.verify_only else compare_snapshots(previous, scientific_snapshot())
    except Exception as error:
        failure = error
        final = verify_frozen_files()
        comparison = {'status': 'failed', 'error': str(error)}
    report = {'scope': 'Offline computation/artifact replay; not new external validation.',
              'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'python': sys.version, 'mode': 'verify_only' if args.verify_only else 'full_reproduction',
              'status': 'fail' if failure else 'pass', 'seconds': time.monotonic() - started,
              'initial_integrity': initial, 'final_integrity': final, 'steps': steps,
              'source_tree_sha256': source_tree, 'scientific_replay': comparison}
    destination = OUT / ('verification_checks.json' if args.verify_only else 'reproduction_checks.json')
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ['steps', 'scientific_replay']}, ensure_ascii=False, indent=2))
    print('Scientific replay:', comparison.get('status'), comparison.get('compared'), flush=True)
    if failure:
        raise failure


if __name__ == '__main__':
    main()
