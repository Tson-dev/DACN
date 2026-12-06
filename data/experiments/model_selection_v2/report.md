# Candidate Model Comparison

Fixed seed 42, shared 70/15/15 split, separate models for cutoffs 1–7.
The validation split is used only for the residual-normal probability scale.
NFR is not measured per candidate; do not treat this report as final production approval.

| Candidate | Mean MAE | Mean RMSE | Mean R² | Mean Brier | Mean LogLoss | Mean ECE | Mean AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| H1 | 0.1312 | 0.2153 | 0.8237 | 0.0642 | 0.2088 | 0.0338 | 0.9303 |
| S1 | 0.1312 | 0.2153 | 0.8237 | 0.0486 | 0.1631 | 0.0346 | 0.9495 |
| S2 | 0.1464 | 0.2462 | 0.7768 | 0.0473 | 0.1542 | 0.0150 | 0.9437 |
| S3 | 0.1921 | 0.3084 | 0.6645 | 0.0642 | 0.2088 | 0.0338 | 0.9303 |
| S4 | 0.1356 | 0.2176 | 0.8170 | 0.0504 | 0.1673 | 0.0296 | 0.9456 |
| H2 | 0.1327 | 0.2167 | 0.8228 | 0.0642 | 0.2088 | 0.0338 | 0.9303 |
| H3 | 0.1345 | 0.2223 | 0.8139 | 0.0473 | 0.1542 | 0.0150 | 0.9437 |
