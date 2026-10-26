#!/usr/bin/python3
"""Independent audit primitives. Never writes outside the v2 audit directory."""
import os
import sys
sys.dont_write_bytecode = True
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_k] = '1'
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[3]
TRACK = ROOT / '赛道A-啤酒'
CODE = TRACK / 'code/research_v2'
OUT = TRACK / 'output/research_v2'
AUDIT = OUT / 'audit'
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
EXPECTED_PROTOCOL = '640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
PROTOCOL = json.loads((CODE / 'protocol.json').read_text(encoding='utf-8'))
SEED = 20261023


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return clean(x.tolist())
    if isinstance(x, np.generic):
        return clean(x.item())
    if isinstance(x, float) and not np.isfinite(x):
        return None
    if isinstance(x, Path):
        return str(x)
    return x


def dump(name, value):
    path = (AUDIT / name).resolve()
    if AUDIT.resolve() not in path.parents:
        raise RuntimeError('Audit write escaped its permitted directory')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean(value), ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


class Checks:
    def __init__(self, section):
        self.section = section
        self.rows = []
        self.numbers = {}

    def check(self, name, condition, details=None):
        passed = bool(condition)
        self.rows.append(dict(check=name, status='passed' if passed else 'failed', details=clean(details)))
        if not passed:
            print('FAIL', self.section, name, clean(details), flush=True)
        return passed

    def equal(self, name, actual, expected, rtol=1e-9, atol=1e-11):
        a, b = np.asarray(actual), np.asarray(expected)
        ok = a.shape == b.shape
        err = None
        if ok and a.dtype.kind in 'biufc' and b.dtype.kind in 'biufc':
            ok = bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=True))
            finite = np.isfinite(a) & np.isfinite(b)
            err = float(np.max(np.abs(a[finite].astype(float) - b[finite].astype(float)))) if finite.any() else 0.
        elif ok:
            ok = bool(np.array_equal(a, b))
        return self.check(name, ok, dict(actual_shape=a.shape, expected_shape=b.shape, max_abs_error=err, rtol=rtol, atol=atol))

    def table(self, name, actual, expected, keys, columns):
        a, b = actual.set_index(keys), expected.set_index(keys)
        unique = a.index.is_unique and b.index.is_unique
        self.check(name + '_keys', unique and set(a.index) == set(b.index), dict(actual=len(a), expected=len(b)))
        if unique and set(a.index) == set(b.index):
            a = a.reindex(b.index)
            for col in columns:
                self.equal(name + '/' + col, a[col].to_numpy(), b[col].to_numpy())

    def result(self):
        return dict(section=self.section, status='passed' if all(r['status'] == 'passed' for r in self.rows) else 'failed',
                    checks=self.rows, check_count=len(self.rows), independent_numbers=self.numbers)


def inputs():
    x = pd.read_csv(DATA / '1.csv')
    y = pd.read_csv(DATA / '4.csv').set_index('beer').loc[x.beer].reset_index()
    return x, y, list(x.columns[3:]), list(y.columns[3:])


def nrmse(y, p, sd):
    return float(np.mean(np.sqrt(np.mean((y - p) ** 2, axis=0)) / sd))


def metrics(y, p, sd):
    from scipy.stats import spearmanr
    error = y - p
    total = np.sum((y - y.mean(0)) ** 2, axis=0)
    squared = np.sum(error ** 2, axis=0)
    r2 = np.where(total > 0, 1 - squared / np.maximum(total, 1e-300), np.where(squared == 0, 1., 0.))
    corr = [spearmanr(y[:, j], p[:, j]).statistic if np.std(p[:, j]) > 1e-12 and np.std(y[:, j]) > 1e-12 else 0. for j in range(y.shape[1])]
    return dict(rmse=float(np.sqrt(np.mean(error ** 2))), mae=float(np.mean(np.abs(error))),
                macro_r2=float(np.mean(r2)), macro_spearman=float(np.mean(corr)), macro_nrmse=nrmse(y, p, sd))


def distance(a, b):
    return cdist(a, b) / np.sqrt(a.shape[1])


def energy(a, b):
    return float(2 * distance(a, b).mean() - distance(a, a).mean() - distance(b, b).mean())


def verify_manifest(c, section):
    path = OUT / section / 'run_manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8'))
    c.check('manifest_protocol_hash', manifest.get('protocol_sha256') == EXPECTED_PROTOCOL)
    for group in ('input_sha256', 'source_sha256', 'code_sha256', 'additional_source_sha256'):
        value = manifest.get(group, {})
        if isinstance(value, str):
            value = {manifest['source_path']: value}
        bad = []
        for relative, expected in value.items():
            p = ROOT / relative if '/' in relative else CODE / relative
            if not p.is_file() or sha(p) != expected:
                bad.append(str(relative))
        c.check('manifest_' + group, not bad, bad)
    for group in ('artifact_sha256', 'scientific_artifact_sha256'):
        bad = []
        for relative, expected in manifest.get(group, {}).items():
            p = OUT / section / relative
            if not p.is_file() or sha(p) != expected:
                bad.append(str(relative))
        c.check('manifest_' + group, not bad, bad)
    return manifest
