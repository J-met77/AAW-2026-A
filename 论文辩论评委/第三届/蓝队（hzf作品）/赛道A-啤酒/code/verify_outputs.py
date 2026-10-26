#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Independent integration checks; no training, no mutations of model outputs.
Run: /usr/bin/python3 赛道A-啤酒/code/verify_outputs.py
Checks arithmetic/artifact consistency; this is not external scientific validation.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from sklearn.metrics import r2_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / '题目/初赛赛题/赛道A/附件'
OUT = ROOT / 'output'


def main():
    checks = []

    def check(condition, name, details=None):
        if not bool(condition):
            raise AssertionError(name + ': ' + str(details))
        checks.append({'check': name, 'status': 'pass', 'details': details})

    x = pd.read_csv(DATA / '1.csv')
    panel = pd.read_csv(DATA / '4.csv').set_index('beer').loc[x.beer].reset_index()
    targets = list(panel.columns[3:])
    y = panel[targets].to_numpy(float)
    check(x.beer.is_unique and panel.beer.is_unique, 'unique_beer_identity')
    check(len(targets) == 50, 'fifty_panel_targets')
    bundle = joblib.load(OUT / 'q1/model.joblib')
    check(not set(bundle['features']) & {'beer', 'beer_id', 'tasting_category_fine'},
          'metadata_not_used_as_sensory_features')
    cv = pd.read_csv(OUT / 'q1/cv_folds.csv').set_index('beer').loc[x.beer]
    check(len(cv) == len(x) and cv.outer_fold.nunique() == 5 and cv.index.is_unique,
          'every_beer_has_one_outer_test_fold')
    pred = pd.read_csv(OUT / 'q1/predictions_oof_standardized.csv').set_index('beer').loc[x.beer]
    p = pred[targets].to_numpy(float)
    metrics = pd.read_csv(OUT / 'q1/metrics.csv').set_index('model').loc['NestedSelector']
    rmse = float(np.sqrt(np.mean((y-p)**2)))
    r2 = float(r2_score(y, p, multioutput='uniform_average'))
    check(np.isclose(rmse, metrics.rmse, atol=1e-12) and
          np.isclose(r2, metrics.macro_r2, atol=1e-12),
          'independent_oof_metric_recomputation', {'rmse': rmse, 'macro_r2': r2})
    proxy = pd.read_csv(OUT / 'q1/predictions_oof_proxy_0_6.csv').set_index('beer').loc[x.beer]
    grades = proxy[targets].to_numpy(float)
    check(np.isfinite(grades).all() and ((grades >= 0) & (grades <= 6)).all() and
          (grades == np.floor(grades)).all(), 'proxy_grades_are_integers_zero_to_six')
    rebuilt = np.zeros_like(grades)
    folds = cv.outer_fold.to_numpy()
    for fold in np.unique(folds):
        tr, te = folds != fold, folds == fold
        for j in range(len(targets)):
            reference = np.sort(y[tr, j])
            percentile = (np.searchsorted(reference, p[te, j], 'left') +
                          np.searchsorted(reference, p[te, j], 'right'))/(2.*len(reference))
            rebuilt[te, j] = np.clip(np.floor(7*percentile), 0, 6)
    check(np.array_equal(grades, rebuilt), 'proxy_thresholds_use_outer_training_labels_only')
    raw = pd.read_csv(OUT / 'q1/summary_raw_0_6_unidentifiable_all250.csv')
    check(raw.iloc[:, 1:-1].isna().all().all(), 'unidentifiable_original_grades_not_fabricated')
    fitted = pd.read_csv(OUT / 'q1/predictions_fitted_standardized.csv').set_index('beer').loc[x.beer]
    replay = bundle['model'].predict(x[bundle['features']])
    check(np.allclose(replay, fitted[targets].to_numpy(), atol=1e-12),
          'saved_model_prediction_replay')

    top = pd.read_csv(OUT / 'q2/top3_all_50_dimensions.csv')
    check(len(top) == 150 and top.target.nunique() == 50 and
          top.groupby('target')['rank'].apply(lambda s: set(s) == {1, 2, 3}).all(),
          'q2_every_panel_dimension_has_exactly_three_factors')
    selections = pd.read_csv(OUT / 'q2/bootstrap_top3_selections.csv')
    chosen = selections[selections.method == 'consensus']
    b = chosen.bootstrap.nunique()
    freq = chosen.groupby(['target', 'feature']).size()/b
    compare = [float(freq.get((r.target, r.feature), 0.)) for r in top.itertuples()]
    check(b >= 200 and np.allclose(compare, top.consensus_top3_frequency),
          'bootstrap_frequencies_rebuilt_from_selection_log', {'replicates': int(b)})
    eligible = set(pd.read_csv(OUT / 'q2/feature_mapping.csv').query(
        "feature_type == 'individual_compound'").feature)
    check(set(top.feature) <= eligible, 'q2_top_factors_exclude_aggregate_and_pool_parameters')

    generated = pd.read_csv(OUT / 'q3/generated_profiles.csv')
    features = list(x.columns[3:])
    check(len(generated) == 600 and generated.groupby('target_style').size().eq(200).all(),
          'three_target_styles_have_two_hundred_profiles_each')
    check(np.isfinite(generated[features].to_numpy()).all(), 'generated_native_profiles_are_finite')
    tr = pd.read_csv(OUT / 'q3/transferred_profiles.csv')
    check(len(tr) == 11 and tr.source_beer.is_unique and
          set(tr.source_beer) == set(x.loc[x.tasting_category_fine == 'Pils/Lager', 'beer']),
          'eleven_pils_lager_sources_all_transferred_once')
    defect = pd.read_csv(OUT / 'q3/transfer_defect_audit.csv')
    observed = np.isfinite(defect.source) & np.isfinite(defect.transferred)
    known = defect.loc[observed]
    check((known.transferred <= known.source + 1e-8).all(),
          'all_observed_defect_concentrations_nonincreasing',
          {'observed_pairs': int(observed.sum()), 'unknown_pairs': int((~observed).sum()),
           'not_a_guarantee_for_missing_baselines': True})
    check(int((~observed).sum()) == 2, 'two_missing_diacetyl_baselines_remain_explicit')
    membership = pd.read_csv(OUT / 'q3/split_membership.csv')
    disjoint = True
    for split, group in membership.groupby('split'):
        role_sets = [set(g.beer) for role, g in group.groupby('role')]
        disjoint &= (len(role_sets) == 3 and len(group) == 250 and group.beer.is_unique
                     and set(group.beer) == set(x.beer))
    check(disjoint and membership.split.nunique() == 9,
          'q3_generator_evaluator_holdout_roles_are_disjoint_in_every_split')
    ccounts = membership[membership.role == 'C_real_holdout'].groupby('beer').size()
    check(set(ccounts.index) == set(x.beer) and ccounts.eq(3).all(),
          'each_real_beer_is_held_out_three_times')
    secondary = pd.read_csv(OUT / 'q3/secondary_surrogate_safe_audit.csv')
    check(len(secondary) == 11 and
          (secondary.secondary_stale_hops <= secondary.source_stale_hops + 1e-9).all(),
          'secondary_stale_hops_model_proxy_does_not_increase',
          {'nonzero_transfers': int((secondary.alpha > 0).sum()),
           'fallbacks': int(secondary.fallback_to_source.sum()),
           'not_independent_sensory_validation': True})
    safe = pd.read_csv(OUT / 'q3/secondary_surrogate_safe_transfers.csv').set_index('source_beer')
    source = x.set_index('beer').loc[safe.index]
    replay_safe = bundle['model'].predict(safe[bundle['features']])
    stale_index = bundle['targets'].index('stale_hops')
    declared = secondary.set_index('source_beer').loc[safe.index]
    check(np.allclose(replay_safe[:, stale_index], declared.secondary_stale_hops, atol=1e-12),
          'secondary_proxy_replayed_from_saved_q1_model')
    defects = defect.feature.unique().tolist()
    src_values = source[defects].to_numpy(float)
    out_values = safe[defects].to_numpy(float)
    finite = np.isfinite(src_values) & np.isfinite(out_values)
    check((out_values[finite] <= src_values[finite] + 1e-8).all(),
          'secondary_screen_preserves_observed_chemical_constraints')
    result = {'scope': 'artifact arithmetic and replay, not independent experimental validation',
              'checks_passed': len(checks), 'checks': checks}
    destination = OUT / 'integration_checks.json'
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
