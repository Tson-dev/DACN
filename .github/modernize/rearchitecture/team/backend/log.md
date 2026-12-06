## [V2] Implemented runnable cutoff-aware vertical slice
- Preserved the existing SQLite DB and model artifact in `data/backups/` before the V2 reset.
- The coded dataset 0 value is a real grade; missing transcript values are `NULL`/NaN and receive missing indicators.
- V2 artifact and registry are empirical holdout outputs; do not infer that all candidate models are complete.
- Tests: 9 passed, including feature cutoff, calibration monotonicity, and Model Lab auth/predict checks.
