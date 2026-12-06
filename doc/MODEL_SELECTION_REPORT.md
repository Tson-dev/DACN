# Model Selection Report — Repeated CV (Plan A)

Generated from the canonical coded dataset. Results are evidence for a course project, not production certification.

## Protocol and reproducibility

- Repeated stratified 5-fold CV with seeds `42, 123, 2026`; 15 outer folds per cutoff (105 cutoff-fold evaluations total).
- GPA stratification uses ten rank-based quantile bins. All estimators share each fold's indices.
- Reserve 20% of each outer training fold as a stratified calibration holdout. Isotonic calibrators, residual scales, and penalties use only that calibration partition; estimators, imputers, and scalers fit only on the remaining training rows. The outer test fold is never used for fitting.
- Since each outer training fold contains 80% of the dataset, estimators use approximately 64% of rows; the held-out calibration partition is intentionally not refit into the estimator.
- Bootstrap: 1000 percentile 95% intervals, resampling source student rows and preserving repeated-seed predictions as paired observations.
- Reported metric means and bootstrap intervals use the pooled held-out predictions; `std` is the sample standard deviation across outer-fold metrics.
- Canonical dataset SHA-256: `0b494d43d1a1b001b92a05bd7bef2772c6858e6039fef4c08f34173d0f097ad2`; Python 3.13.7, scikit-learn 1.9.0, LightGBM 4.7.0.
- `PYTHONHASHSEED`: `unset`. The recorded rerun matched byte-for-byte; if unset, that is empirical reproducibility on this host, not a cross-environment guarantee.
- Reproducibility check: **passed**. Details and output hashes are in `data/experiments/model_selection_v2_cv/reproducibility.json`.

## Selected scorecard result (research ranking)

Highest weighted score: **S1 / isotonic** (4.223/5). This is a relative score among tested candidates, not a statistically significant winner or production selection. Current application registry remains on provisional `lgbm_knn_v2`.

Weights total 100%: stability 25%, GPA 20%, calibration 20%, confidence/penalty 10%, NFR 10%, reproducibility/deployability 5%, throughput 5%, simplicity 5%. Criteria are min-max normalized to 1–5 within the tested set (equal values receive 3). The simplicity score is a coarse component-count rubric, not an independently measured quality. Non-H1 candidates are not currently registered for application inference; their confidence/penalty score is neutral rather than measured.

| Candidate | Probability | Score / 5 | MAE | Brier | ECE | Pareto |
|---|---|---:|---:|---:|---:|:---:|
| S1 | isotonic | 4.223 | 0.1390 | 0.0510 | 0.0110 | yes |
| S1 | native | 4.114 | 0.1390 | 0.0527 | 0.0321 | no |
| H1 | isotonic | 4.025 | 0.1390 | 0.0559 | 0.0101 | yes |
| S4 | isotonic | 3.848 | 0.1453 | 0.0530 | 0.0104 | yes |
| H2 | isotonic | 3.827 | 0.1403 | 0.0559 | 0.0101 | yes |
| S2 | native | 3.807 | 0.1471 | 0.0495 | 0.0086 | yes |
| H1 | native | 3.787 | 0.1390 | 0.0662 | 0.0287 | yes |
| H3 | native | 3.743 | 0.1388 | 0.0495 | 0.0086 | yes |
| S4 | native | 3.700 | 0.1453 | 0.0554 | 0.0302 | no |
| H2 | native | 3.565 | 0.1403 | 0.0662 | 0.0287 | yes |
| S2 | isotonic | 3.492 | 0.1471 | 0.0511 | 0.0102 | no |
| H3 | isotonic | 3.452 | 0.1388 | 0.0511 | 0.0102 | no |
| S3 | isotonic | 2.329 | 0.2022 | 0.0559 | 0.0101 | no |
| S3 | native | 2.092 | 0.2022 | 0.0662 | 0.0287 | no |

### Scorecard-leading candidate per-cutoff uncertainty

| Cutoff | Metric | Mean | Fold std | Bootstrap CI low | Bootstrap CI high |
|---:|---|---:|---:|---:|---:|
| 1 | mae | 0.2708 | 0.0086 | 0.2575 | 0.2849 |
| 1 | brier | 0.0963 | 0.0039 | 0.0926 | 0.1002 |
| 1 | ece | 0.0124 | 0.0062 | 0.0099 | 0.0182 |
| 2 | mae | 0.1705 | 0.0054 | 0.1612 | 0.1808 |
| 2 | brier | 0.0637 | 0.0038 | 0.0610 | 0.0669 |
| 2 | ece | 0.0134 | 0.0058 | 0.0107 | 0.0176 |
| 3 | mae | 0.1472 | 0.0058 | 0.1395 | 0.1565 |
| 3 | brier | 0.0554 | 0.0016 | 0.0526 | 0.0585 |
| 3 | ece | 0.0128 | 0.0043 | 0.0106 | 0.0171 |
| 4 | mae | 0.1175 | 0.0065 | 0.1109 | 0.1253 |
| 4 | brier | 0.0439 | 0.0032 | 0.0416 | 0.0462 |
| 4 | ece | 0.0117 | 0.0044 | 0.0097 | 0.0153 |
| 5 | mae | 0.1001 | 0.0042 | 0.0938 | 0.1069 |
| 5 | brier | 0.0370 | 0.0021 | 0.0348 | 0.0393 |
| 5 | ece | 0.0096 | 0.0035 | 0.0080 | 0.0131 |
| 6 | mae | 0.0864 | 0.0062 | 0.0812 | 0.0924 |
| 6 | brier | 0.0314 | 0.0024 | 0.0295 | 0.0334 |
| 6 | ece | 0.0080 | 0.0029 | 0.0066 | 0.0109 |
| 7 | mae | 0.0806 | 0.0054 | 0.0749 | 0.0864 |
| 7 | brier | 0.0290 | 0.0020 | 0.0273 | 0.0311 |
| 7 | ece | 0.0092 | 0.0031 | 0.0075 | 0.0116 |

## Candidate NFR comparison

NFR uses a representative cutoff-4 serialized bundle per candidate. Bundles are fitted on the canonical dataset strictly for resource measurement; these fits are excluded from predictive metrics. Artifact size is for one cutoff, not the complete seven-cutoff deployment. Measurements use in-process estimator calls (not HTTP server throughput) on the host below.

| Candidate | p50 ms | p95 ms | p99 ms | RSS after 1,000 MB | Cold start median ms | Artifact MB | 20×50 req/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| H1 | 9.22 | 12.90 | 16.36 | 156.6 | 3599.6 | 1.09 | 114.9 |
| S1 | 0.91 | 1.99 | 2.64 | 154.8 | 3376.2 | 0.35 | 925.3 |
| S2 | 48.41 | 58.98 | 73.34 | 248.9 | 3767.4 | 21.11 | 16.8 |
| S3 | 15.17 | 19.99 | 26.78 | 156.4 | 3358.3 | 1.48 | 60.7 |
| S4 | 8.22 | 11.03 | 12.60 | 154.4 | 3577.0 | 0.68 | 146.3 |
| H2 | 16.56 | 21.66 | 24.97 | 158.0 | 3461.2 | 1.83 | 57.5 |
| H3 | 51.00 | 65.70 | 74.62 | 250.2 | 3877.4 | 21.45 | 16.5 |

Environment: `{'python': '3.13.7', 'platform': 'Windows-11-10.0.26300-SP0', 'logical_cpu_count': 12, 'machine': 'AMD64', 'processor': 'Intel64 Family 6 Model 154 Stepping 3, GenuineIntel', 'system_memory_mb': 32469.328125}`. Cold start includes a fresh Python process and imports. Full NFR protocol/results are in `data/experiments/model_selection_v2_cv/nfr_benchmark.json`.

## `P_display` and confidence validation

- Existing display penalty passed the +0.01 Brier **and** ECE tolerance for 35/56 cutoff-target combinations.
- P_display acceptance gate: **FAIL**. The penalty remains unmodified; no candidate is promoted based on this run.
- Detailed per-cutoff/target values: `data/experiments/model_selection_v2_cv/p_display_validation.csv`.
- H1 monotonic confidence versus outer-fold MAE correlation: `-0.9483167157232011`. The sample is small and the correlation is descriptive, not inferential.

## Hard-gate status

- Candidate NFR p95/RSS/concurrency/load checks passed: **7/7**.
- Reproducibility rerun-diff: **PASS**.
- Registry integration: only existing provisional H1 (`lgbm_knn_v2`) is wired into application inference; research candidates are not promoted.

## Pareto and limitations

- Pareto objectives: fold stability, mean GPA MAE, mean Brier, sequential p95 latency, and RSS after 1,000 requests. The frontier is marked above and fully listed in `data/experiments/model_selection_v2_cv/pareto.csv`.
- Calibration reliability bins are in `data/experiments/model_selection_v2_cv/reliability.csv`.
- Dataset has 1,655 unique rows from one program/discipline; results do not establish external validity.
- Bootstrap intervals are descriptive and student-row paired; repeated CV predictions are not independent samples. No Wilcoxon/paired significance tests, broad hyperparameter search, nested hyperparameter selection, or Docker/API throughput tests are included (Plan A scope).
- If repeatability or P_display hard gates fail, the application baseline remains provisional and the result must not be used to claim production readiness.

## Artifacts

- `metrics_summary.csv`: mean/std and bootstrap CI by candidate, probability variant, cutoff, metric.
- `per_fold_metrics.csv`: individual seed/fold metrics.
- `predictions.csv`: held-out row predictions and target probabilities.
- `reliability.csv`, `p_display_validation.csv`, `nfr_benchmark.json`, `scorecard.csv`, `pareto.csv`, `config.json`.
