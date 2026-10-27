# Q2 internal exploratory retraining

## Scope and retained results

Internal exploratory within-style observational association; not causal or external validation.

- Observations: 250; molecule pool: 217; targets: 50.
- Retained all 10850 molecule-target pairs in `all_pairs.csv`, all
  150 Top3 rows in their original consensus order in `top3.csv`, including
  negative and null results. Exploratory priority rows: 0.
- Bootstrap refits: 200 style-stratified (primary) and
  200 ordinary-pairs (sensitivity). Each fit independently
  imputes medians, ranks/standardizes, residualizes styles and refits alpha-25
  rank Ridge. Full Top3 selection rows for all three methods, sampled row IDs,
  per-pair frequencies and resample-rebuilt complete-link groups are retained.
- 199 joint-Y-row within-style null refits preserve target
  dependence. `null_statistics.npz` retains all absolute adjusted-rank statistics
  and source-row permutations; `null_selections.csv.gz` retains selection rows.
- Permutable observations: 250; singleton styles:
  0; within-style residual degrees of freedom:
  228. Singleton Y rows never move.
  Style-by-style counts are in `style_effective_samples.csv`.

## Statistic, multiplicity, and limited resolution

The predeclared statistic is absolute **style-adjusted rank correlation**, not
bootstrap frequency or consensus rank. The permutation p-value is
`(1 + number of null statistics >= observed statistic) / (1 + B)`; BH adjustment
uses all 10850 pairs as one family, not just Top3 or promising rows.

Here the minimum attainable p is 0.005. With 199 permutations in the
frozen full protocol it is 0.005 across 10,850 pairs. At BH q=0.05, the cutoff
only reaches that minimum at sorted rank 1085 for this run
(1,085 in the full protocol). This coarse Monte Carlo resolution substantially
limits discoveries. **No discoveries is not evidence of no association/effect**.
Observational within-style exchangeability is also not guaranteed, and no
causal or external significance claim is made.

Null Top3 frequency is a **descriptive selection probability**, never a p-value
for bootstrap stability. Group sizes and null any-member Top3 frequencies are
reported separately in `group_null_frequencies.csv`; larger groups can have
higher any-member probabilities without identifying a mechanism. Groups use
absolute rank correlation before style residualization, whereas rankings and
null tests use style-adjusted ranks. Group IDs are local to each training fit.

## Independent outer-fold numeric diagnostics

Each outer training fold independently rebuilds ranking and complete-link
replacement groups. Numeric processed Y, not test-target ranks, is predicted
using fixed-alpha-25 Ridge after training-only median imputation, numeric
population-SD scaling and training-style X/Y centering. Training style Y means
are added back, with training global X/Y fallback for an unseen style.

Five models are retained: StyleMean, each target's SelectedTop3, Top3GroupUnion,
Full217, and Full217MinusGroups. `outer_selected_top3.csv` and `outer_groups.csv`
record selections and training-local groups. `oof_predictions.csv.gz` records
every predicted and observed processed target, error and training SD;
`fold_target_errors.csv` and `fold_target_style_errors.csv.gz` record errors.
The primary comparison averages per-fold RMSE divided by that fold's training
population SD, separately for each target. Test outcomes never enter selection.

Priority screening requires primary stratified consensus frequency >= 0.5,
BH q <= 0.05, and the corresponding target's mean outer SelectedTop3 NRMSE
strictly below StyleMean. This only prioritizes internal exploration; it does
not reorder or suppress any of the original Top3 rows. The same previously
explored observations are not external validation. All null/negative results,
all pairwise tests and the style baseline are kept.
