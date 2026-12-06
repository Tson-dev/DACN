# SRS V2 Traceability

| Requirement | Implementation | Verification | Status |
|---|---|---|---|
| FR-03 View profile and transcript | `backend/routers/profile.py`, `backend/services/profile_service.py` | Profile route tests/manual API check | Partial; UI summary implemented |
| FR-04/05 Prediction and result metadata | `backend/routers/prediction.py`, `backend/ml/ml_service.py` | Prediction API integration test pending | Implemented baseline; test gap |
| FR-11/12 Profile and transcript administration | `backend/routers/admin.py`, `backend/models/course_result.py` | Manual API check | Partial; CSV import not implemented |
| FR-13 Course catalog | `backend/routers/admin.py`, `data/course_catalog.json` | Audit script and catalog API check | Implemented |
| FR-14 Model Lab | `backend/routers/model_lab.py`, `frontend/templates/dev/model_lab.html` | `tests/test_model_lab_api.py` | Partial; no neighbor detail |
| FR-15/16 Registry and provenance | `backend/ml/ml_service.py`, `data/model_registry.json` | `tests/test_confidence.py` | Partial; one model only |
| FR-17 Cutoff confidence and adjusted probability | `backend/ml/features.py`, `backend/ml/train.py` | `tests/test_features.py`, `tests/test_confidence.py` | Partial; probability calibration gate outstanding |
| BR-01/02 60-second cooldown | `backend/routers/prediction.py` | Prediction cooldown integration test pending | Implemented, test gap |
| BR-10 No future-semester leakage | `backend/ml/features.py`, `backend/ml/train.py` | `tests/test_features.py` | Implemented for feature selection |
| BR-12 Model Lab does not write history | `backend/routers/model_lab.py` | `tests/test_model_lab_api.py` | Implemented |
| BR-15 Reject cutoff 8 | `backend/ml/features.py`, request schemas | `tests/test_features.py` | Implemented |
| NFR-01/02/03 Performance/resource/startup | `doc/NFR_BENCHMARK.md` | Local single-process measurements | Provisional; repeat on target host |
| NFR-08/10 Reproducibility/governance | `backend/ml/train.py`, `data/model_registry.json`, `doc/MODEL_SELECTION_REPORT.md` | Dataset hash and fixed split | Partial; candidate comparison/report incomplete |
| Acceptance: ≥5 candidates per cutoff | `backend/ml/evaluation.py`, `data/experiments/model_selection_v2/` | One fixed holdout split per candidate/cutoff | Partial; repeated CV and candidate NFR remain |
| Acceptance: final model-selection ADR | `doc/adr/0001-model-selection.md` | Revisit after NFR, calibration and scorecard | Not met; ADR defers final approval |
| Acceptance: SDD V2 | `doc/DACN SDD v2.md` | Documentation review | Implemented |
