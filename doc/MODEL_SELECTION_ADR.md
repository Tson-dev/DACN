# Model Selection ADR — Plan A evidence

## Status

**Research recommendation only; no production promotion.** The current application baseline `lgbm_knn_v2` remains provisional until calibration, NFR, and registry gates are accepted.

## Evidence

- Repeated stratified 5-fold CV across seeds 42, 123, 2026, seven cutoffs and seven candidates.
- Isotonic calibration is evaluated using a stratified calibration holdout inside each outer training fold. Confidence intervals are paired bootstrap intervals over source student rows.
- Reproducibility status: **passed**.
- Reliability-first scorecard leader: **S1 / isotonic**, score 4.223/5. Pareto candidates are `S1:isotonic, H1:isotonic, S4:isotonic, H2:isotonic, S2:native, H1:native, H3:native, H2:native`.
- P_display acceptance gate (+0.01): **FAIL**, passed in 35/56 cutoff-target combinations.

## Decision

Use the scorecard leader as the **candidate for further review**, not as a production winner. Keep `lgbm_knn_v2` as the application fallback. The score is a relative, normalized ranking; overlapping bootstrap intervals are not evidence of statistical equivalence and are not a significance test.

## Consequences and limits

- The dataset has 1,655 unique records from one program/discipline. Do not generalize to other programs.
- NFR covers cutoff 4 per candidate and in-process estimator calls; it is not an HTTP or full seven-cutoff deployment benchmark.
- Plan A intentionally excludes formal paired significance tests and broad hyperparameter search.
- If any reproducibility or calibration hard gate fails, retain the provisional baseline and describe the failure rather than tuning the result after evaluation.
