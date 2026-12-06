# NFR Benchmark V2

Generated: 2026-12-06. Measurements are for the locally loaded `lgbm_knn_v2` baseline, after the corrected cutoff feature set was retrained.

## Prediction latency and process memory

Method: load the artifact, call `ml_service.predict` 1,000 times at cutoff 4 using the same sample transcript, and measure process RSS after inference.

- p50: 8.595 ms
- p95: 10.607 ms
- p99: 11.731 ms
- RSS after model load and inference: 165.074 MB
- New Python process through model load: 2.438 s

## Candidate comparison status

`data/experiments/model_selection_v2/` contains candidate GPA/probability metrics. The above latency/RSS/cold-start values are for the baseline only; candidate-specific NFR measurements, Docker runtime benchmark, and target-host repeat are pending. Do not treat the full NFR gate as passed for every candidate.

## Docker

Docker build and runtime smoke test have not yet been rerun after configuring the image to train its baseline artifact and updating the compose dataset path.

## Gate interpretation

- Baseline p95 < 100 ms: pass in this local single-process measurement.
- Baseline RAM < 500 MB: pass in this local single-process measurement.
- Baseline cold start < 3 s: pass in one local new-process measurement.
- Overall candidate NFR and deployment sign-off: pending.
