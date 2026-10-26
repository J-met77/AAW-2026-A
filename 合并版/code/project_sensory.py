#!/usr/bin/env python3
"""Refit the frozen full-data predictor and project generated/transfer spectra.

This does not rerun model selection and does not evaluate generalization. The
frozen deployment specification is replayed and its fitted predictions checked
before any new projection. Optional proxy screening is an all-data descriptive
construction, never an independent sensory validation or chemical certificate.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from q1_anchor import AnchorCalibrator, grades

BASE = Path(__file__).resolve().parents[1]
DEFECT_TARGETS = ['dms', 'diacetyl', 'X4vg', 't2n', 'stale_hops']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_module(path):
    spec = importlib.util.spec_from_file_location('unified_frozen_q1_models', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_table(out, name, frame):
    frame.to_csv(out / name, index=False)


def project(model, anchor, native, identity, targets, output, stem):
    p = np.asarray(model.predict(native))
    s = anchor.transform(p)
    for kind, array in [('processed', p), ('proxy_scores', s), ('proxy_grades', grades(s))]:
        frame = pd.concat([identity.reset_index(drop=True), pd.DataFrame(array, columns=targets)], axis=1)
        write_table(output, stem + '_' + kind + '.csv', frame)
    return p


def validate_generation_block(native, identities, features, configs, per_style=200):
    if native.shape != (len(identities), len(features)):
        raise ValueError('Generation array/index shape mismatch')
    if not identities.sample_id.is_unique or set(identities.config) != set(configs):
        raise ValueError('Generation IDs or configuration set invalid')
    expected = {(c, s): per_style for c in configs for s in ['Tripel','Kriek','Lambic']}
    actual = identities.groupby(['config','style']).size().to_dict()
    if actual != expected or not np.isfinite(native).all():
        raise ValueError('Generation counts or finite-value contract invalid')


def run(args):
    started = time.time()
    baseline, data, out = args.baseline_root, args.data_dir, args.output
    out.mkdir(parents=True, exist_ok=True)
    track = baseline / '赛道A-啤酒'
    q1, q3 = track / 'output/research_v2/q1', track / 'output/research_v2/q3'
    specpath = track / 'code/research_v2/protocol.json'
    input_paths = [data/'1.csv', data/'4.csv', specpath,
                   track/'code/research_v2/q1_models.py',
                   q1/'run_summary.json', q1/'predictions_fitted_processed.csv',
                   q3/'final_generated_profiles.npz', q3/'final_generated_index.csv',
                   q3/'migration_profiles.npz', q3/'migration_candidates.csv.gz',
                   track/'output/research_v2/evidence/protected_defect_units_thresholds.csv',
                   BASE/'results/q3/final_generated_profiles.npz',
                   BASE/'results/q3/final_generated_index.csv', BASE/'results/q1/full_anchor.json']
    input_before = {str(p.relative_to(BASE)) if BASE in p.parents else p.name:sha(p) for p in input_paths}
    source_paths = [Path(__file__), Path(__file__).with_name('q1_anchor.py')]
    source_before = {p.name:sha(p) for p in source_paths}
    protocol = json.loads(specpath.read_text(encoding='utf-8'))
    spec = json.loads((q1 / 'run_summary.json').read_text(encoding='utf-8'))
    raw = pd.read_csv(data / '1.csv')
    yraw = pd.read_csv(data / '4.csv').set_index('beer').loc[raw.beer].reset_index()
    features, targets = spec['features'], spec['targets']
    if list(raw.columns[3:]) != features or list(yraw.columns[3:]) != targets:
        raise ValueError('Frozen feature/target order mismatch')
    anchor_path = BASE / 'results/q1/full_anchor.json'
    anchor = AnchorCalibrator.from_serializable(json.loads(anchor_path.read_text(encoding='utf-8')))
    if anchor.targets != targets or set(anchor.training_beer) != set(raw.beer):
        raise ValueError('Full-data anchor role mismatch')
    modulepath = track / 'code/research_v2/q1_models.py'
    module = load_module(modulepath)
    dep = spec['deployment']
    model = module.make_model(dep['candidate'], dep['leaf'], features, targets, protocol)
    # Match the original search_models refit indexing exactly. Advanced row
    # indexing creates a C-contiguous target array; a different memory order can
    # alter last-bit impurity ties in randomized trees even with the same seed.
    x = raw.loc[:, features]
    y = yraw.loc[:, targets].to_numpy(float)
    all_indices = np.arange(len(raw))
    model.fit(x.iloc[all_indices], y[all_indices])
    fitted = model.predict(x)
    saved = pd.read_csv(q1 / 'predictions_fitted_processed.csv').set_index('beer').loc[raw.beer, targets].to_numpy(float)
    max_error = float(np.max(np.abs(saved - fitted)))
    np.testing.assert_allclose(fitted, saved, rtol=1e-10, atol=1e-12)
    generated, generated_ids = [], []
    old = np.load(q3 / 'final_generated_profiles.npz', allow_pickle=False)
    old_ids = pd.read_csv(q3 / 'final_generated_index.csv')
    use = old_ids.config == 'main'
    assert list(old['columns']) == features
    if len(old['native']) != len(old_ids):
        raise ValueError('Old generation array/index length mismatch')
    main_array, main_ids = old['native'][use], old_ids.loc[use].reset_index(drop=True)
    validate_generation_block(main_array, main_ids, features, ['main'])
    generated.append(main_array)
    generated_ids.append(main_ids)
    newpath = BASE / 'results/q3/final_generated_profiles.npz'
    if newpath.is_file():
        new = np.load(newpath, allow_pickle=False)
        new_ids = pd.read_csv(BASE / 'results/q3/final_generated_index.csv')
        if list(new['columns']) != features or len(new['native']) != len(new_ids):
            raise ValueError('New generation feature/index mismatch')
        validate_generation_block(new['native'], new_ids, features,
                                  ['per_style_copula_gate','independent_marginal','mean_diagonal_noise'])
        generated.append(new['native']); generated_ids.append(new_ids)
    native = pd.DataFrame(np.vstack(generated), columns=features)
    ids = pd.concat(generated_ids, ignore_index=True)
    if len(native) != 2400:
        raise ValueError('The complete deployment projection requires exactly 2400 spectra')
    processed = project(model, anchor, native, ids, targets, out, 'generated_sensory')
    means = pd.concat([ids[['config','style']], pd.DataFrame(processed, columns=targets)], axis=1)
    write_table(out, 'generated_processed_mean.csv', means.groupby(['config','style'], sort=False)[targets].mean().reset_index())
    write_table(out, 'generated_processed_sd.csv', means.groupby(['config','style'], sort=False)[targets].std().reset_index())
    candidates = pd.read_csv(q3 / 'migration_candidates.csv.gz')
    archive = np.load(q3 / 'migration_profiles.npz', allow_pickle=False)
    if len(candidates) != len(archive['repaired']) or list(archive['columns']) != features:
        raise ValueError('Candidate array/index contract mismatch')
    full = candidates[candidates.split == -1].copy()
    all_native = pd.DataFrame(archive['repaired'][full.index], columns=features)
    prediction = np.asarray(model.predict(all_native))
    source_ids = full.source_beer.unique().tolist()
    source_native = raw.set_index('beer').loc[source_ids, features]
    source_prediction = np.asarray(model.predict(source_native))
    source_lookup = {b: source_prediction[i] for i, b in enumerate(source_ids)}
    target_idx = [targets.index(t) for t in DEFECT_TARGETS]
    choices, checks, chosen_profiles = [], [], []
    full = full.reset_index().rename(columns={'index':'archive_index'})
    # All candidates remain visible. This fixed proxy screen does not change the
    # pre-specified A-only Pareto result or its historical held-out evaluation.
    for beer, group in full.groupby('source_beer', sort=False):
        baseline_p = source_lookup[beer]
        eligible = []
        for i, row in group.iterrows():
            delta = prediction[i, target_idx] - baseline_p[target_idx]
            passed = bool(np.all(delta <= 1e-10))
            for j, target in enumerate(DEFECT_TARGETS):
                checks.append({'source_beer':int(beer), 'candidate_index':int(row.candidate_index),
                               'target':target, 'source_processed':float(baseline_p[target_idx[j]]),
                               'output_processed':float(prediction[i,target_idx[j]]),
                               'delta':float(delta[j]), 'proxy_nonincrease':bool(delta[j] <= 1e-10),
                               'independent_sensory_validation':False})
            fallback = int(row.candidate_index) == 0
            feasible = bool(row.feasible) and (bool(row.finite_native) or fallback)
            budget = row.dChange <= .5 + 1e-10 and row.dID <= .5 + 1e-10
            source_dt = float(group.loc[group.candidate_index == 0, 'dT'].iloc[0])
            if feasible and passed and budget and (fallback or row.dT < source_dt - 1e-12):
                eligible.append((i, row))
        if not eligible:
            raise AssertionError('The exact-source fallback must satisfy its own proxy check')
        i, row = min(eligible, key=lambda p: (p[1].dT,p[1].dChange,p[1].dID,p[1].alpha,p[1].rho))
        choices.append({'source_beer':int(beer), 'candidate_index':int(row.candidate_index),
                        'candidate_id':str(row.candidate_id), 'alpha':float(row.alpha), 'rho':float(row.rho),
                        'fallback':int(row.candidate_index) == 0, 'dT':float(row.dT),
                        'dChange':float(row.dChange), 'dID':float(row.dID),
                        'observed_defect_n':int(row.observed_defect_n),
                        'unknown_defect_n':int(row.unknown_defect_n),
                        'all_five_processed_proxies_nonincrease':True,
                        'selection_uses_full_data_predictor':True,
                        'real_sensory_verified':False})
        chosen_profiles.append(all_native.iloc[i].to_numpy(float))
    choice = pd.DataFrame(choices)
    chosen = pd.DataFrame(chosen_profiles, columns=features)
    write_table(out, 'migration_proxy_screen_all_checks.csv', pd.DataFrame(checks))
    write_table(out, 'migration_proxy_screen_choices.csv', choice)
    write_table(out, 'migration_proxy_screen_native.csv', pd.concat([choice[['source_beer']],chosen],axis=1))
    projected = project(model, anchor, chosen, choice[['source_beer','candidate_index','fallback']], targets, out, 'migration_screened_sensory')
    defect_meta = pd.read_csv(track / 'output/research_v2/evidence/protected_defect_units_thresholds.csv')
    chemical_checks = []
    for i, selected in choice.iterrows():
        before = raw.set_index('beer').loc[int(selected.source_beer)]
        for meta in defect_meta.itertuples():
            a, b = float(before[meta.field]), float(chosen.loc[i, meta.field])
            if meta.stored_scale == 'log10':
                a, b = 10. ** a, 10. ** b
            known = bool(np.isfinite(a))
            passed = bool(np.isfinite(b) and b <= a + 1e-9) if known else None
            if known and not passed:
                raise AssertionError('Screened output violates an observed chemical upper bound')
            chemical_checks.append({'source_beer':int(selected.source_beer), 'field':meta.field,
                                    'unit':meta.unit, 'source':a, 'output':b,
                                    'source_observed':known, 'observed_nonincrease':passed,
                                    'missing_source_policy':'observed' if known else
                                        ('exact_original_NA' if selected.fallback else 'nonnegative_zero_assumption')})
    write_table(out, 'migration_screened_chemical_certificates.csv', pd.DataFrame(chemical_checks))
    # Also retain the original fixed-budget selection, even when it conflicts.
    fixed_positions = np.flatnonzero(full.selected.to_numpy(bool))
    fixed = all_native.iloc[fixed_positions]
    project(model, anchor, fixed, full.iloc[fixed_positions][['source_beer','candidate_index']].reset_index(drop=True),
            targets, out, 'migration_fixed_budget_sensory')
    unknown = int(choice.unknown_defect_n.sum())
    summary = {'deployment_spec':dep, 'refit_fitted_prediction_max_abs_error':max_error,
               'generated_rows':len(native), 'generated_configs':ids.config.unique().tolist(),
               'generated_images_are_model_projections_not_tasting':True,
               'proxy_screen_sources':len(choice), 'nonzero_migrations':int((~choice.fallback).sum()),
               'exact_source_fallbacks':int(choice.fallback.sum()),
               'unknown_chemical_source_pairs':unknown,
               'five_proxy_checks_pass_by_construction':True,
               'real_sensory_nonworsening_established':False,
               'historical_heldout_evaluation_unchanged':True, 'elapsed_seconds':time.time()-started,
               'input_sha256':input_before, 'source_sha256':source_before}
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report = '# 新的全量感官画像与代理筛查\n\n'
    report += '部署规格固定为 %s leaf=%d，重新拟合后与冻结全250拟合预测最大差 %.3g。不是重新选择模型或新泛化证据。\n\n' % (dep['candidate'], dep['leaf'], max_error)
    report += '生成谱 %d 行，画像统一使用新的连续模型与单调锚。预测不是实际品评；原0–6仍未知。\n\n' % len(native)
    report += '附加五感官代理筛查：非零迁移 %d/11，精确原谱回退 %d/11；保留未知化学原值 %d 项。筛查对完整64候选应用本轮新增的固定五代理非增加规则及原预算，再最小目标距离；完整检查保留。\n\n' % (int((~choice.fallback).sum()),int(choice.fallback.sum()),unknown)
    report += '五代理通过是选择定义产生的内部自洽，不是盲品验证。它不覆盖全部缺陷，也不改变预定Pareto选择的既有留出评价。源NA回退保留NA，不换成插补后的化学通过证书。\n'
    (out/'report.md').write_text(report,encoding='utf-8')
    after = {str(p.relative_to(BASE)) if BASE in p.parents else p.name:sha(p) for p in input_paths}
    if after != input_before or {p.name:sha(p) for p in source_paths} != source_before:
        raise RuntimeError('Projection inputs or source changed during computation')
    manifest = {'input_sha256':input_before, 'source_sha256':source_before,
                'inputs_unchanged':True,
                'outputs':{p.name:sha(p) for p in sorted(out.iterdir())
                           if p.is_file() and p.name != 'manifest.json'}}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('input_sha256','source_sha256')},ensure_ascii=False,indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline-root', type=Path, default=BASE/'baseline/hzf')
    p.add_argument('--data-dir', type=Path, default=BASE/'inputs')
    p.add_argument('--output', type=Path, default=BASE/'results/sensory')
    args = p.parse_args()
    with threadpool_limits(limits=1):
        run(args)


if __name__ == '__main__':
    main()
