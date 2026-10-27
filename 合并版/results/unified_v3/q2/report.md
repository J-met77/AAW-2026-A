# Unified v3 Q2: follow-up internal exploration

Subsequent internal exploration on already-explored observations; not new external validation or causality.

## Fixed budgets and evidence
- Pool 217; targets 50; observations 250.
- All 10850 pairwise tests and original-order 150 Top3 rows retained, including negative/null results.
- Full bootstrap refits: 200 stratified + 200 ordinary, with every draw, selection and training-local complete-link group saved.
- Actual correlation null budget 249999, seed 20262027; protocol default **249999**, fixed before looking at results, never adaptively extended. Each iteration computes every absolute style-adjusted rank correlation. Rank/style residual caching is algebraically equivalent to within-style joint-Y full refitting; no 249999 Ridge solves.
- Actual descriptive complete-ranking null budget 999, separately seeded; full protocol default **999**. Its Top3/group-any-member frequencies are descriptions, NOT bootstrap-frequency p-values.
- Plus-one p=(1+exceedances)/(1+B), comparison **absolute >= observed_absolute - 1e-12**. This fixed conservative tie tolerance includes mathematical ties despite floating summation roundoff; the original raw-statistic digest is unchanged and unrounded. This is a v3 comparison improvement; frozen v2 is not rewritten. Minimum p=4e-06; one BH family of 10850. Full budget minimum 4e-6 is below .05/10850 (~4.61e-6), resolving the old 199-permutation limitation but NOT establishing exchangeability, power or causality.
- Full stream SHA256: `3ef0cc6bf67b8922a52ca0b2bc06eace4fd628faf475afe10588057061638756`. Ordering: permutation-major, feature-major, target-major; C-order IEEE754 little-endian float64; absolute style-adjusted rank correlation; no header. 21699913200 stream bytes were hashed, not saved in full. Counts/p/q are in `permutation_evidence.npz`; first 199 full matrices + Y-row source indices in `null_audit.npz`; seed/budget/format in `permutation_metadata.json` permit complete independent replay. No early stopping.
- Permutable n=250; singleton styles=0; within-style residual df=228. Singleton rows remain unchanged, joint target dependence remains intact.

## Numeric outer-fold diagnostics, not rank predictions
Five models: StyleMean, per-target SelectedTop3, Top3GroupUnion, Full217, Full217MinusGroups. Every outer-training fold independently selects and rebuilds groups. Predictor preprocessing is training-only robust **asinh**, then median imputation, population-SD scaling and training-style X centering; fixed Ridge alpha25. Responses remain numeric processed Y; training style Y means are added with global fallback. No test-Y ranks or alpha selection. Groups use pre-style rank correlation, not the adjusted correlation used for ranking/testing.

All fold groups, selected molecules, complete model-feature membership and roles are saved. `oof_predictions.csv.gz` contains every numeric observed/predicted target, signed error, fold training SD and unknown-style flags. Fold-target and fold-target-style errors allow exact NRMSE recomputation; mean outer NRMSE is mean fold RMSE / that fold's training population SD, not pooled RMSE. Unknown style rows=0: global fallback is explicitly **not validated**, not passed. Known styles likewise are not chemical/physical certificates.

Exploratory priority requires stratified consensus frequency>=.5, global BHq<=.05 and that target's mean outer SelectedTop3 NRMSE below StyleMean. Priority Top3 rows=24; all-pair BH discoveries=250. Screening does not reorder/suppress Top3, and no discovery does not prove no association.

## Identity and interpretation boundary
This module supplies only static schema identities. Verified chemical-source claims=0; unknown provenance=217. `source_identity_evidence.csv` marks every unknown explicitly; unknown is not a pass, no fabricated provenance or literature certification. Group sizes and descriptive null any-member frequencies are separate and cannot establish mechanisms. Nonexchangeable observational styles, repeated use of the same observations and post-v2 budget changes preclude new external/causal validation claims.

Elapsed seconds=77.646; phase timing is in summary. Larger fixed permutation budget only improves Monte Carlo resolution; bootstrap stability is not significance and numerical/association screens are not sensory, chemistry or brewing guarantees.
