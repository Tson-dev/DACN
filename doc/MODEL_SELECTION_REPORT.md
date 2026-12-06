# Model Selection Report — V2

Ngày chạy: 2026-12-06

## Dataset và protocol

- Canonical: `02_processed_dataset_harmonized_coded.xlsx`, 1.656 rows × 57 columns; một dòng trùng được loại, train/eval N=1.655.
- SHA-256: `0b494d43d1a1b001b92a05bd7bef2772c6858e6039fef4c08f34173d0f097ad2`.
- Seed 42; cùng split 70% train / 15% validation / 15% test cho tất cả candidate và cutoff.
- Cutoff i=1..7; chỉ dùng course được đánh dấu prediction feature với semester ≤ i; imputer/scaler/KNN chỉ fit trên train.
- Target grid: 2.0–3.4, bước 0.2. Classification metrics được tính trên test labels `GPA >= target`.
- Đây là một holdout split, không phải 5-fold CV hoặc multi-seed study.

## Candidate và probability estimator

| ID | GPA estimator | Probability estimator |
|---|---|---|
| H1 | LightGBM | KNN empirical |
| S1 | LightGBM | Normal distribution theo residual validation |
| S2 | Random Forest | Empirical distribution trong leaf của từng cây |
| S3 | KNN regression | KNN empirical |
| S4 | HistGradientBoosting | Normal distribution theo residual validation |
| H2 | 75% LightGBM + 25% KNN GPA | KNN empirical |
| H3 | 50% LightGBM + 50% Random Forest | Random Forest leaf distribution |

`metrics.json` và sample-level `predictions.csv` nằm trong `data/experiments/model_selection_v2/`. Probability layer của S1/S4 là residual-normal variant; đây chưa phải phép so sánh đầy đủ mọi phương án leaf/calibration được đề xuất trong kế hoạch.

## GPA holdout MAE theo cutoff

| i | H1 | S1 | S2 | S3 | S4 | H2 | H3 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.2495 | 0.2495 | 0.2646 | 0.2704 | 0.2631 | **0.2456** | 0.2528 |
| 2 | 0.1718 | 0.1718 | 0.1853 | 0.2195 | 0.1829 | **0.1672** | 0.1760 |
| 3 | 0.1417 | 0.1417 | 0.1432 | 0.2199 | 0.1422 | 0.1415 | **0.1385** |
| 4 | 0.1056 | 0.1056 | 0.1171 | 0.1720 | 0.1101 | 0.1067 | **0.1060** |
| 5 | 0.0936 | 0.0936 | 0.1160 | 0.1561 | **0.0887** | 0.0982 | 0.1000 |
| 6 | **0.0793** | **0.0793** | 0.1011 | 0.1541 | 0.0842 | 0.0854 | 0.0847 |
| 7 | **0.0769** | **0.0769** | 0.0976 | 0.1528 | 0.0780 | 0.0843 | 0.0835 |

## Probability holdout Brier theo cutoff

| i | H1 | S1 | S2 | S3 | S4 | H2 | H3 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0893 | 0.0914 | 0.0890 | 0.0893 | 0.0975 | 0.0893 | 0.0890 |
| 2 | 0.0712 | 0.0628 | 0.0616 | 0.0712 | 0.0668 | 0.0712 | 0.0616 |
| 3 | 0.0676 | 0.0538 | 0.0498 | 0.0676 | 0.0540 | 0.0676 | 0.0498 |
| 4 | 0.0579 | 0.0423 | 0.0397 | 0.0579 | 0.0438 | 0.0579 | 0.0397 |
| 5 | 0.0543 | 0.0344 | 0.0327 | 0.0543 | 0.0325 | 0.0543 | 0.0327 |
| 6 | 0.0547 | 0.0299 | 0.0305 | 0.0547 | 0.0317 | 0.0547 | 0.0305 |
| 7 | 0.0541 | 0.0259 | 0.0277 | 0.0541 | 0.0264 | 0.0541 | 0.0277 |

## Summary (mean over cutoffs)

| Candidate | MAE | RMSE | R² | Brier | LogLoss | ECE | AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| H1 | 0.1312 | 0.2153 | 0.8237 | 0.0642 | 0.2088 | 0.0338 | 0.9303 |
| S1 | 0.1312 | 0.2153 | 0.8237 | 0.0486 | 0.1631 | 0.0346 | 0.9495 |
| S2 | 0.1464 | 0.2462 | 0.7768 | **0.0473** | **0.1542** | **0.0150** | 0.9437 |
| S3 | 0.1921 | 0.3084 | 0.6645 | 0.0642 | 0.2088 | 0.0338 | 0.9303 |
| S4 | 0.1356 | 0.2176 | 0.8170 | 0.0504 | 0.1673 | 0.0296 | 0.9456 |
| H2 | 0.1327 | 0.2167 | 0.8228 | 0.0642 | 0.2088 | 0.0338 | 0.9303 |
| H3 | 0.1345 | 0.2223 | 0.8139 | **0.0473** | **0.1542** | **0.0150** | 0.9437 |

## Findings and limitations

- H1/S1 tie on GPA because they share the same LightGBM regressor; probability estimators differ.
- H2 is slightly better on GPA at cutoffs 1–3; H1 has the lowest MAE at cutoffs 6–7; S4 is lowest at cutoff 5.
- S2/H3 have the best mean Brier/LogLoss/ECE in this one split, but H3 is an ensemble and neither has per-candidate NFR evidence.
- Confidence is monotonic by cutoff in the baseline artifact. `P_display` uses a residual-derived penalty table; Brier/ECE improvement for adjusted probability has not been validated per cutoff/target.
- No weighted scorecard, Pareto analysis, bootstrap confidence intervals, repeated CV, or candidate-by-candidate RAM/cold-start measurement has been completed.

## Decision

This report demonstrates seven candidate configurations on the required cutoffs; it is not sufficient to approve a final production winner. Keep `lgbm_knn_v2` as the provisional runnable baseline only. Complete the NFR gates, probability-calibration checks, repeated validation, scorecard, and ADR review before designating a final production model.
