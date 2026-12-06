# ADR 0001 — Provisional LightGBM + KNN V2 Baseline

## Status

Provisional demo fallback; final model selection is deferred.

## Decision

Keep `lgbm_knn_v2` (LightGBM regressor plus KNN empirical probability) as the runnable V2 baseline for cutoffs i = 1..7. Do not treat it as the final production winner.

## Context

The new coded transcript dataset is cutoff-aware and contains 50 course columns. Seven candidate configurations were evaluated on one fixed holdout split per cutoff. Candidate-specific NFR evidence, repeated validation, and adjusted-probability calibration checks are still outstanding.

## Rationale

- The baseline uses a fixed 70/15/15 split and trains separate cutoff models.
- Candidate results and limitations are recorded in `doc/MODEL_SELECTION_REPORT.md` and `data/experiments/model_selection_v2/`.
- The baseline is retained to keep the application runnable while the selection gates remain open.

## Consequences

- Candidate comparison is a single holdout experiment, not a final model selection.
- Do not infer final scorecard/Pareto or production approval from the current registry status.
- Confidence and penalty values come from the baseline validation split; adjusted-probability calibration still needs validation per target and cutoff.
