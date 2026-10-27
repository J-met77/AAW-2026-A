#!/usr/bin/env python3
"""Compare two complete frozen-v3 runs without fitting or changing either run.

Only explicitly named execution metadata are normalized. Every registered file
is byte-validated against its own manifest before semantic comparison. Null
stream digests, permutation counts, role assignments and scientific JSON fields
are never excluded. CLI receipts contain differences even when audit fails.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

RTOL = 1e-9
ATOL = 1e-10
JSON_TIMING_KEYS = frozenset(('elapsed_seconds', 'phase_seconds'))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def strip_execution_metadata(value):
    """Do NOT broaden this list: created_utc/seconds can be scientific keys."""
    if isinstance(value, dict):
        return {k: strip_execution_metadata(v) for k, v in value.items() if k not in JSON_TIMING_KEYS}
    if isinstance(value, list):
        return [strip_execution_metadata(v) for v in value]
    return value


def same_json(a, b, path='$'):
    """Return the first structural/value difference, with protocol float tolerance."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return path + ': keys differ'
        for key in sorted(a):
            reason = same_json(a[key], b[key], path + '.' + key)
            if reason:
                return reason
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return path + ': list length differs'
        for i, (x, y) in enumerate(zip(a, b)):
            reason = same_json(x, y, '%s[%d]' % (path, i))
            if reason:
                return reason
        return None
    if isinstance(a, bool) or isinstance(b, bool):
        return None if type(a) is type(b) and a == b else path + ': boolean differs'
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        equal = (a == b) if isinstance(a, int) and isinstance(b, int) else math.isclose(a, b, rel_tol=RTOL, abs_tol=ATOL)
        return None if equal else path + ': numeric value differs'
    return None if type(a) is type(b) and a == b else path + ': value/type differs'


def normalize_text(name, text):
    if name == 'synthetic_tests.txt':
        # Preserve every test name, status, assertion and summary count.
        text = re.sub(r'(?m)^(Ran \d+ tests? in )\d+(?:\.\d+)?s$', r'\1<execution-time>s', text)
        # Fixed-shape synthetic benchmark prints two clocks. The complete line
        # is anchored: dimensions, style count, budgets and disclaimer remain
        # comparison targets; do not normalize other benchmark/scientific lines.
        return re.sub(
            r'(?m)^(Synthetic 250x217x50, 22 styles, B=1000: )\d+\.\d{3}'
            r'(s; naive B=249999 projection )\d+\.\d(s \(not real-data timing\))$',
            r'\1<execution-time>\2<projected-execution-time>\3', text)
    if name == 'q2/report.md':
        # Preserve the scientific disclaimer sharing this line with the clock.
        return re.sub(r'(?m)^(Elapsed seconds=)\d+(?:\.\d+)?;', r'\1<execution-time>;', text)
    return text


def _manifest_science(manifest):
    result = dict(manifest)
    for key in ('created_utc', 'seconds', 'artifacts_sha256'):
        result.pop(key, None)
    result['steps'] = [{k: v for k, v in row.items() if k != 'seconds'} for row in result.get('steps', [])]
    return result


def registered_files(root):
    return {p.relative_to(root).as_posix(): sha256(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p.name not in ('run_manifest.json', 'verification.json')}


def validate_run(root):
    root = Path(root).resolve()
    manifest = load_json(root / 'run_manifest.json')
    if manifest.get('status') != 'completed':
        raise ValueError('Only completed full research runs are auditable: ' + str(root))
    if manifest.get('modules') != ['q1', 'q2', 'q3', 'migration']:
        raise ValueError('Incomplete module chain')
    if manifest.get('external_validation') is not False:
        raise ValueError('Unexpected external-validation claim')
    actual = registered_files(root)
    if actual != manifest['artifacts_sha256']:
        bad = sorted(k for k in set(actual) | set(manifest['artifacts_sha256'])
                     if actual.get(k) != manifest['artifacts_sha256'].get(k))
        raise ValueError('Registered artifact byte mismatch: ' + ', '.join(bad))
    return manifest


def compare_file(name, first, second):
    if sha256(first) == sha256(second):
        return 'exact_bytes'
    if name.endswith('.json'):
        reason = same_json(strip_execution_metadata(load_json(first)), strip_execution_metadata(load_json(second)))
        if reason:
            raise ValueError(reason)
        return 'json_explicit_timing_normalized'
    if name.endswith(('.csv', '.csv.gz')):
        import pandas as pd
        a, b = pd.read_csv(first, float_precision='round_trip'), pd.read_csv(second, float_precision='round_trip')
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=RTOL, atol=ATOL)
        # Counts/IDs/booleans are exact, even when an integer is large enough
        # that relative floating tolerance would otherwise admit a changed unit.
        for column in a.columns:
            if a[column].dtype.kind in 'biu' and b[column].dtype.kind in 'biu':
                pd.testing.assert_series_equal(a[column], b[column], check_exact=True)
        return 'csv_protocol_tolerance'
    if name.endswith('.npz'):
        import numpy as np
        with np.load(first, allow_pickle=False) as a, np.load(second, allow_pickle=False) as b:
            if set(a.files) != set(b.files):
                raise ValueError('NPZ array names differ')
            for key in a.files:
                x, y = a[key], b[key]
                if x.shape != y.shape or x.dtype.kind != y.dtype.kind:
                    raise ValueError('NPZ shape/type differs: ' + key)
                if x.dtype.kind in 'fc':
                    np.testing.assert_allclose(x, y, rtol=RTOL, atol=ATOL, equal_nan=True)
                else:
                    np.testing.assert_array_equal(x, y)
        return 'npz_protocol_tolerance'
    if name in ('synthetic_tests.txt', 'q2/report.md'):
        a, b = [normalize_text(name, p.read_text(encoding='utf-8')) for p in (first, second)]
        if a != b:
            raise ValueError('Non-clock scientific/test text differs')
        return 'text_explicit_timing_normalized'
    raise ValueError('Artifact bytes differ; no normalization is allowed for this file type')


def compare(first, second):
    first, second = Path(first).resolve(), Path(second).resolve()
    if first == second or first in second.parents or second in first.parents:
        raise ValueError('Two distinct non-nested run roots are required')
    manifests = [validate_run(root) for root in (first, second)]
    receipt = {'status': 'pass', 'meaning': 'Independent complete raw-input retraining replay; not new external samples.',
               'first_root': str(first), 'second_root': str(second),
               'first_manifest_sha256': sha256(first / 'run_manifest.json'),
               'second_manifest_sha256': sha256(second / 'run_manifest.json'),
               'source_sha256': manifests[0]['source_sha256'], 'input_sha256': manifests[0]['input_sha256'],
               'comparison_source_sha256': sha256(__file__), 'external_validation': False,
               'new_external_samples': False, 'numeric_tolerance': {'rtol': RTOL, 'atol': ATOL},
               'json_removed_keys_only': sorted(JSON_TIMING_KEYS),
               'manifest_execution_fields': ['created_utc', 'seconds', 'steps[].seconds', 'artifacts_sha256 (validated separately)'],
               'verification_execution_fields': ['created_utc'],
               'text_execution_normalizations': [
                   'synthetic_tests.txt: only seconds in anchored Ran N tests in Xs summary',
                   'synthetic_tests.txt: only the two clocks in the exact 250x217x50 / 22 styles / B=1000 / B=249999 benchmark line',
                   'q2/report.md: only the leading Elapsed seconds numeric value; remainder retained'],
               'files': [], 'differences': []}
    reason = same_json(_manifest_science(manifests[0]), _manifest_science(manifests[1]))
    if reason:
        receipt['differences'].append({'path': 'run_manifest.json', 'reason': reason})
    names = [set(m['artifacts_sha256']) for m in manifests]
    for name in sorted(names[0] | names[1]):
        row = {'path': name, 'type': 'csv.gz' if name.endswith('.csv.gz') else Path(name).suffix.lstrip('.')}
        try:
            if name not in names[0] or name not in names[1]:
                raise ValueError('Artifact present in only one run')
            row['comparison'] = compare_file(name, first / name, second / name)
        except (ValueError, AssertionError, OSError) as error:
            row['comparison'] = 'different'
            receipt['differences'].append({'path': name, 'reason': str(error)[:4000]})
        receipt['files'].append(row)
    verification = [root / 'verification.json' for root in (first, second)]
    receipt['verification_receipts_present'] = [p.exists() for p in verification]
    verified_science = []
    for root, path in zip((first, second), verification):
        if not path.exists():
            continue  # Full training produces independent_checks, not this optional receipt.
        saved = load_json(path)
        reason = same_json(saved.get('checks'), load_json(root / 'independent_checks.json'))
        if saved.get('status') != 'pass' or saved.get('external_validation') is not False or reason:
            receipt['differences'].append({'path': 'verification.json', 'reason': reason or 'Invalid saved verification status'})
        verified_science.append({k: v for k, v in saved.items() if k != 'created_utc'})
    if len(verified_science) == 2:
        reason = same_json(*verified_science)
        if reason:
            receipt['differences'].append({'path': 'verification.json', 'reason': reason})
    receipt['counts_by_comparison'] = dict(Counter(row['comparison'] for row in receipt['files']))
    receipt['counts_by_file_type'] = dict(Counter(row['type'] for row in receipt['files']))
    receipt['compared_artifact_count'] = len(receipt['files'])
    receipt['difference_count'] = len(receipt['differences'])
    if receipt['differences']:
        receipt['status'] = 'fail'
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first', type=Path, required=True)
    parser.add_argument('--second', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    receipt = compare(args.first, args.second)
    save_json(args.output, receipt)
    print(json.dumps({'status': receipt['status'], 'artifacts': receipt['compared_artifact_count'],
                      'differences': receipt['difference_count']}, ensure_ascii=False))
    return 0 if receipt['status'] == 'pass' else 2


if __name__ == '__main__':
    raise SystemExit(main())
