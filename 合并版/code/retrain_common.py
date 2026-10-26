#!/usr/bin/env python3
"""Outcome-free shared contracts for raw-input unified retraining (Python 3.9).

Only 1.csv and 4.csv observations and a static identity schema enter learning.
All eight official byte hashes are checked. No historical model/OOF/ranking or
all-sample correlation table is read by this module.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[_key] = '1'

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

BASE = Path(__file__).resolve().parents[1]
DEFAULT_PROTOCOL = BASE / 'code/retrain_protocol.json'
DEFAULT_SCHEMA = BASE / 'code/retrain_schema.json'
DEFAULT_OUTPUT = BASE / 'results/retrain_v2'


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _native(value):
    if isinstance(value, dict):
        return {str(k): _native(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_native(v) for v in value]
    if isinstance(value, np.ndarray):
        return _native(value.tolist())
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    return value


def save_json(path, value):
    path = Path(path)
    text = json.dumps(_native(value), ensure_ascii=False, indent=2,
                      sort_keys=True, allow_nan=False) + '\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def save_csv(path, frame_or_records):
    path = Path(path)
    frame = frame_or_records if isinstance(frame_or_records, pd.DataFrame) else pd.DataFrame(frame_or_records)
    path.parent.mkdir(parents=True, exist_ok=True)
    compression = {'method': 'gzip', 'mtime': 0} if path.name.endswith('.gz') else None
    frame.to_csv(path, index=False, encoding='utf-8', float_format='%.17g', compression=compression)


def load_protocol(path=None):
    path = Path(path) if path is not None else DEFAULT_PROTOCOL
    protocol = json.loads(path.read_text(encoding='utf-8'))
    if protocol.get('id') != 'beer-unified-retrain-v2-20261027':
        raise ValueError('Unsupported protocol ID; create a reviewed version before training')
    if protocol.get('status') != 'frozen_before_first_run':
        raise ValueError('Evaluation protocol must be frozen before training')
    if protocol['roles']['outer_folds'] != 5 or protocol['roles']['inner_folds'] != 3:
        raise ValueError('This milestone requires the declared 5x3 evaluation')
    return protocol


def validate_join(chem, panel, schema):
    features, targets, molecules = (list(schema[k]) for k in ('features', 'targets', 'molecules'))
    if len(set(features)) != len(features) or len(set(targets)) != len(targets):
        raise ValueError('Duplicate feature/target schema')
    if len(set(molecules)) != len(molecules) or not set(molecules).issubset(features):
        raise ValueError('Molecule identities must be a unique subset of predictors')
    if list(chem.columns[:3]) != ['beer', 'beer_id', 'tasting_category_fine']:
        raise ValueError('Unexpected chemical identity fields/order')
    if list(panel.columns[:3]) != ['beer', 'beer_id', 'tasting_category_fine']:
        raise ValueError('Unexpected response identity fields/order')
    if list(chem.columns[3:]) != features or list(panel.columns[3:]) != targets:
        raise ValueError('Observed predictor/response columns differ from frozen schema')
    n = schema['expected_samples']
    if len(chem) != n or len(panel) != n:
        raise ValueError('Unexpected number of independent beer rows')
    for frame in (chem, panel):
        if frame.beer.isna().any() or not frame.beer.is_unique:
            raise ValueError('beer must be unique and nonmissing; beer_id is not a join key')
        if frame.tasting_category_fine.isna().any():
            raise ValueError('Missing style identity')
    if set(chem.beer) != set(panel.beer):
        raise ValueError('Chemical and response sample identities differ')
    panel = panel.set_index('beer').loc[chem.beer].reset_index()
    if not np.array_equal(chem.tasting_category_fine.astype(str).to_numpy(),
                          panel.tasting_category_fine.astype(str).to_numpy()):
        raise ValueError('Style labels disagree after beer-key join')
    x = chem[features].apply(pd.to_numeric, errors='raise').astype(float)
    y = panel[targets].apply(pd.to_numeric, errors='raise').to_numpy(float)
    if np.isinf(x.to_numpy()).any() or not np.isfinite(y).all():
        raise ValueError('Infinite predictor or missing/nonfinite response')
    if x.isna().all(axis=0).any():
        raise ValueError('Entirely unobserved input column cannot be silently removed')
    ids = pd.to_numeric(chem.beer, errors='raise').to_numpy(float)
    if not np.isfinite(ids).all() or not np.equal(ids, np.floor(ids)).all():
        raise ValueError('beer IDs must be finite integers')
    return {'x': x, 'y': y, 'styles': chem.tasting_category_fine.astype(str).to_numpy(),
            'beer': ids.astype(np.int64), 'features': features, 'targets': targets,
            'molecules': molecules}


def input_hashes(data_dir=None):
    data_dir = Path(data_dir) if data_dir is not None else BASE / 'inputs'
    rows = json.loads((BASE / 'internal/official_input_hashes.json').read_text(encoding='utf-8'))['files']
    if len(rows) != 8 or len({r['name'] for r in rows}) != 8:
        raise ValueError('Official byte manifest must contain exactly eight unique files')
    actual = {}
    for row in rows:
        path = data_dir / row['name']
        if not path.is_file() or sha256(path) != row['sha256']:
            raise ValueError('Official input byte mismatch/missing: ' + row['name'])
        actual[row['name']] = row['sha256']
    return actual


def load_dataset(data_dir=None):
    data_dir = Path(data_dir) if data_dir is not None else BASE / 'inputs'
    before = input_hashes(data_dir)
    schema = json.loads(DEFAULT_SCHEMA.read_text(encoding='utf-8'))
    if (len(schema['features']), len(schema['targets']), len(schema['molecules'])) != (231, 50, 217):
        raise ValueError('Official schema must declare 231 predictors, 50 targets, 217 molecules')
    data = validate_join(pd.read_csv(data_dir / '1.csv'), pd.read_csv(data_dir / '4.csv'), schema)
    if before != input_hashes(data_dir):
        raise ValueError('Official inputs changed while reading')
    data.update(input_hashes=before, schema_sha256=sha256(DEFAULT_SCHEMA),
                observed_missing_cells=int(data['x'].isna().sum().sum()),
                label_scale='Processed continuous panel response; raw 0-6 not identified')
    return data


def build_outer_roles(data, protocol):
    n = len(data['beer'])
    spec = protocol['roles']
    folds = []
    splitter = KFold(spec['outer_folds'], shuffle=True, random_state=spec['outer_seed'])
    for fold, (train, test) in enumerate(splitter.split(np.arange(n)), 1):
        if len(train) - spec['calibration_size'] < spec['inner_folds']:
            raise ValueError('Not enough proper-training rows for declared calibration/inner CV')
        shuffled = np.random.RandomState(spec['outer_seed'] + spec['proper_seed_offset'] + fold).permutation(train)
        cal = shuffled[:spec['calibration_size']]
        proper = shuffled[spec['calibration_size']:]
        folds.append({'fold': fold, 'train': train, 'test': test, 'proper': proper, 'cal': cal})
    validate_role_plan(folds, n)
    return folds


def validate_role_plan(plan, n):
    universe, tests, fold_ids = set(range(n)), [], []
    for role in plan:
        fold_ids.append(role['fold'])
        parts = {}
        for key in ('train', 'test', 'proper', 'cal'):
            a = np.asarray(role[key])
            if a.ndim != 1 or not np.issubdtype(a.dtype, np.integer):
                raise ValueError('Role row indices must be 1D integers')
            if len(set(a.tolist())) != len(a) or not set(a.tolist()).issubset(universe):
                raise ValueError('Role has repeated/out-of-range row indices')
            parts[key] = set(a.tolist())
        if parts['train'] & parts['test'] or parts['train'] | parts['test'] != universe:
            raise ValueError('Outer roles do not partition observations')
        if parts['proper'] & parts['cal'] or parts['proper'] | parts['cal'] != parts['train']:
            raise ValueError('Proper/cal must be disjoint and partition outer training')
        tests.extend(role['test'].tolist())
    if len(set(fold_ids)) != len(plan) or sorted(fold_ids) != list(range(1, len(plan) + 1)):
        raise ValueError('Outer fold IDs must be unique and consecutive')
    if sorted(tests) != list(range(n)):
        raise ValueError('Every observation must be tested exactly once')


def role_records(data, protocol):
    rows = []
    for fold in build_outer_roles(data, protocol):
        for role in ('train', 'test', 'proper', 'cal'):
            for position, index in enumerate(fold[role]):
                rows.append({'fold': fold['fold'], 'role': role, 'position': position,
                             'row_index': int(index), 'beer': int(data['beer'][index])})
    return rows


def check_output_dir(path):
    """Reject writes to old artifacts/sources, also through symlinks or ancestors."""
    path = Path(path).resolve()
    protected = [BASE / p for p in ('inputs', 'baseline', 'paper', '交付', 'code', 'internal')]
    # Other historical result directories are protected as one ancestor. Only
    # the new subtree is exempt; an ancestor such as results itself is not.
    old_results = BASE / 'results'
    if path == old_results:
        raise ValueError('Output may not overwrite old scientific results')
    if old_results in path.parents:
        namespace=path.relative_to(old_results).parts[0]
        if namespace not in ('retrain_v2','retrain_v2_runs'):
            raise ValueError('Output may not overwrite old scientific results')
    for item in protected:
        item = item.resolve()
        if path == item or item in path.parents or path in item.parents:
            raise ValueError('Output overlaps protected input/source/delivery: ' + str(item))
    return path


def source_hashes():
    paths = set((BASE / 'code').glob('retrain_*.py'))
    paths.update((BASE / 'code').glob('test_retrain_*.py'))
    paths.update([BASE / 'code/run_retrain.py', DEFAULT_PROTOCOL, DEFAULT_SCHEMA,
                  BASE / 'code/requirements.txt', BASE / 'internal/official_input_hashes.json'])
    return {str(p.relative_to(BASE)): sha256(p) for p in sorted(paths) if p.is_file()}
