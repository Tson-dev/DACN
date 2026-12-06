# KẾ HOẠCH V2 — SRS v2 & PROJECT V2

**Dự án:** Target GPA Achievement Prediction System
**Phiên bản kế hoạch:** 2.0
**Ngày lập:** 2026-12-05
**Trạng thái:** Draft — chờ xác nhận các quyết định ở mục 12
**Tài liệu liên quan:**
- `doc/DACN SRS v2.md` (SRS v2 draft)
- `doc/KE_HOACH_V2_MODEL_LAB.md` (chi tiết Model Lab, giữ để tham khảo)
- Dataset: `TrainingData/Dataset on determinants of cumulative academic per/`

---

## 0. Tóm tắt điều hành

Dataset cũ (5.000 dòng, habits: Attendance, Study Hours, Sleep, Social, Previous CGPA) **bị loại bỏ hoàn toàn**. Dataset mới là dữ liệu thật đã ẩn danh:

- 1.656 sinh viên chương trình Kỹ thuật Ô tô tại một trường đại học định hướng ứng dụng tại Việt Nam.
- 56 biến theo README (file Excel có 57 cột — cần chốt).
- 50 môn học trải 8 học kỳ, mã hoá theo nhóm/học kỳ.
- Target: `GPA` tốt nghiệp cuối khoá (0.0–3.48 thực tế).
- Có các biến outcome/leakage: `ScholarshipRecipientsCount`, `DisciplineForm`, `DisciplineTypeName`.

Dataset mới **không còn** các biến habits, không có `Major` (tất cả cùng ngành Ô tô), không có `Previous_CGPA`, `Attendance`, `Study_Hours`, `Sleep_Hours`, `Social_Hours`. Vì vậy không thể chỉ "đổi file CSV"; phải thay đổi:

- SRS v2: mô tả dataset, feature set, prediction scenario, data model mới.
- Database: `StudentProfile` mới + `CourseCatalog` + `CourseResult`; bỏ các cột habits.
- API: profile trả về transcript; admin nhập bảng điểm; prediction giữ contract `{target_gpa}`.
- Frontend: thay form habits bằng bảng điểm theo học kỳ.
- ML: feature engineering mới, target mới, retrain và chọn model.
- Model Lab: debug/test nhiều model với profile/transcript mới.
- Tài liệu: SDD, README, Model Selection Report, ADR.

Kế hoạch này chia thành 8 phase, tổng khoảng **16–20 ngày làm việc** cho 1 dev. Trong đó:

- **Phase 0–1:** data audit + SRS v2/SDD v2.
- **Phase 2–4:** database, ML pipeline, model selection.
- **Phase 5–7:** backend/frontend + Model Lab.
- **Phase 8:** test, NFR, docs, Docker.

> Nguyên tắc: **không đưa model mới vào production cho đến khi có Model Selection Report + ADR**. Baseline cũ (LGBM + KNN) được giữ làm fallback về mặt kiến trúc, nhưng phải retrain trên dataset mới. **Model Lab là công cụ demo/học thuật** (không production-grade), tách biệt khỏi luồng nghiệp vụ.

---

## 1. Dataset mới — audit & tác động

### 1.1 Nguồn & cấu trúc

| Hạng mục | Giá trị |
|---|---|
| Tên | Dataset on determinants of cumulative academic performance and academic status in higher education |
| Phiên bản | V1 (Mendeley Data) |
| Số bản ghi | 1.656 |
| Số biến | 56 theo README; file có 57 cột |
| Chương trình | Kỹ thuật Ô tô |
| Target | `GPA` |
| GPA range | 0.0 – 3.48 (max thực tế 3.4808); mean 2.399; median 2.485 |
| Missing | Nhiều môn missing ở bản labeled; bản coded gần như đầy đủ |
| Trùng lặp | 1 dòng trùng hoàn toàn |
| PII | Không có; đã ẩn danh |

**File:**

| File | Vai trò |
|---|---|
| `01_processed_dataset_labeled.xlsx` | Bản labeled, đọc/kiểm tra/ánh xạ tên môn |
| `02_processed_dataset_harmonized_coded.xlsx` | Bản coded, dùng cho ML |
| `03_course_dictionary.xlsx` | Từ điển nhóm môn/viết tắt |
| `supplementary_outputs/*` | Hình SmartPLS, chỉ tham khảo |

### 1.2 Phân bố target GPA

| Khoảng GPA | Số sinh viên |
|---|---:|
| 0 – 1.0 | 58 |
| 1.0 – 2.0 | 121 |
| 2.0 – 2.5 | 690 |
| 2.5 – 3.0 | 724 |
| 3.0 – 3.5 | 63 |
| **Tổng** | **1.656** |

- 17 sinh viên GPA = 0.
- 57 sinh viên GPA < 1.
- Target GPA > 3.48 sẽ có xác suất 0% theo dữ liệu lịch sử; UI cần cảnh báo.

### 1.3 Các cột quan trọng

- `BirthPlace`: 28 tỉnh/thành (cardinality trung bình, có biến thể viết hoa/thường).
- `Sex`: 1.652 nam / 4 nữ → gần như hằng số, không nên dùng làm feature chính.
- `Academic Years`: toàn bộ = 4 → hằng số, loại.
- `ScholarshipRecipientsCount`: 0–8, tương quan với GPA, là outcome → loại khỏi feature.
- `DisciplineForm`, `DisciplineTypeName`: outcome/hậu quả → loại.
- 50 môn học mã hoá theo học kỳ: `_1` … `_8`.

### 1.4 Feature set đề xuất

**Dùng cho production (cutoff linh hoạt):**

- Với cutoff `i` = số học kỳ đã có dữ liệu (`1 ≤ i ≤ 7`, mặc định `i = 4`): dùng các môn của học kỳ `≤ i`.
- Mốc mặc định `i = 4` = 26 môn HK1–4 (xem SRS v2 §2.2.4).
- Derived features:
  - `gpa_to_date` (trung bình các môn đã có điểm trong HK1..i)
  - `failed_count` (grade < 1)
  - `missing_count`
  - `trend` (học kỳ gần nhất − HK1)
  - Nhóm môn trung bình: GE, FL, FE, SM, SK
  - `cutoff_i`, `missing_semesters m = 8 − i`
- Optionally `BirthPlace` nhóm top tỉnh + Other (chỉ nếu cải thiện qua CV).

**Loại trừ:**

- `GPA` (target).
- Tất cả môn của học kỳ `> i` (chưa hoàn thành), Capstone, Internship/Project.
- `ScholarshipRecipientsCount`, `DisciplineForm`, `DisciplineTypeName`.
- `Academic Years`.
- `Sex` khỏi feature chính do mất cân bằng.

**Lý do:** tránh leakage; chỉ dùng thông tin có sẵn tại cutoff `i` để dự đoán GPA tốt nghiệp. Không cho `i = 8` vì khi đó đã biết toàn bộ điểm tạo nên GPA.

### 1.5 Khảo sát sơ bộ trên dataset mới

Chạy 1 split 80/20 tại **cutoff `i = 4`**, feature HK1–4 + Sex, target `GPA`. **Chưa CV, chưa benchmark NFR, chưa chạy per-cutoff** — chỉ định hướng. Kết quả cuối phải chạy lại theo từng cutoff `i = 1..7`.

**GPA layer:**

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| LightGBM 300 cây | **0.1034** | **0.1575** | **0.9113** |
| HistGradientBoosting | 0.1133 | 0.1656 | 0.9019 |
| RandomForest 300 cây | 0.1219 | 0.1729 | 0.8932 |
| KNN Regression k=50 (distance) | 0.1897 | 0.2855 | 0.7084 |

**Các scenario khác (LightGBM):**

| Feature set | MAE | R² | Ghi chú |
|---|---:|---:|---|
| HK1–2 + Sex | 0.1531 | 0.8234 | Ít tín hiệu hơn |
| HK1–4 + Sex | 0.1034 | 0.9113 | Cân bằng, đề xuất |
| Toàn bộ 50 môn + Sex | 0.0824 | 0.9431 | **Không hợp lệ** do leakage |
| Demographics only | 0.3406 | ~0 | Gần như vô dụng |

**Probability layer (KNN empirical, HK1–4):**

| Target | Brier | AUC | Mean predicted | Actual |
|---:|---:|---:|---:|---:|
| 2.0 | 0.0661 | 0.9096 | 0.905 | 0.898 |
| 2.3 | 0.1114 | 0.9408 | 0.778 | 0.735 |
| 2.5 | 0.1118 | 0.9614 | 0.534 | 0.497 |
| 2.8 | 0.0687 | 0.9697 | 0.150 | 0.166 |
| 3.0 | 0.0374 | 0.9807 | 0.045 | 0.057 |
| 3.2 | 0.0080 | 0.9858 | 0.012 | 0.009 |

**Nhận xét:**

- HK1–4 đủ tín hiệu (R² ~0.91) để làm early-warning.
- Dùng toàn bộ 50 môn là leakage vì GPA được tính từ chính các môn đó (corr trung bình môn ↔ GPA = 0.994).
- KNN-only trên dataset mới tốt hơn dataset cũ (R² ~0.71) nhưng vẫn kém LGBM.
- RandomForest one-model là candidate đáng thử (GPA gần LGBM, probability leaf tốt trên dataset cũ). "1 thuật toán" không còn là ràng buộc; so sánh công bằng với 2 model.
- **Cutoff linh hoạt (hướng B):** phải đo riêng `i = 1..7`. Kỳ vọng R²/confidence tăng dần khi `i` tăng; `i = 1–2` sẽ kém hơn rõ rệt và cần trừ hao xác suất (`penalty(m)`).
- Cần CV + NFR trước khi chốt.

### 1.6 Data audit bắt buộc (Phase 0)

| # | Câu hỏi | Cách xử lý |
|---|---|---|
| D1 | File nào là canonical? | Coded cho ML; labeled cho hiển thị; ghi rõ trong SRS |
| D2 | `0` trong coded là điểm 0 hay missing? | So sánh labeled NaN; nếu missing → NULL + missing indicator |
| D3 | 56 hay 57 biến? | Đối chiếu README/file; ghi rõ |
| D4 | 1 dòng trùng | Giữ 1 hay loại? Ghi lý do |
| D5 | GPA tính thế nào? | Xác nhận trung bình cộng/credit-weighted; kiểm tra với course credits nếu có |
| D6 | Mapping mã môn ↔ tên môn | Tạo `data/course_catalog.json` từ dictionary + labeled |
| D7 | `BirthPlace` 28 giá trị | Nhóm tỉnh + Other hoặc bỏ |
| D8 | `Sex` imbalance | Giữ hiển thị, bỏ khỏi feature chính |
| D9 | Leakage | Loại môn học kỳ `> i`, Capstone, outcome; không cho `i = 8` |
| D10 | Target range | 0–4 cho input; cảnh báo >3.48 |
| D11 | Cutoff i & missing m | Chốt danh sách cutoff hỗ trợ (1..7); xây bảng `confidence(i)` + `penalty(m)` từ validation |
| D12 | Zero vs missing theo cutoff | Môn của học kỳ `> i` phải là missing (không phải 0) khi train theo cutoff |

**Deliverable Phase 0:** `doc/DATA_AUDIT.md`, `data/course_catalog.json`, `data/feature_spec_v2.json`.

---

## 2. Tác động: SRS cũ → SRS v2 / Project V2

| Thành phần | Hiện tại | V2 |
|---|---|---|
| Dataset | `Student_data.csv` 5.000 dòng habits | Dataset mới 1.656 dòng kết quả môn học |
| Target | `Final_CGPA` từ habits | `GPA` tốt nghiệp từ HK1–4 |
| StudentProfile | 6 habits + previous_cgpa | personal info + transcript |
| DB | 4 bảng | + CourseCatalog, CourseResult; PredictionHistory thêm model_id |
| Admin UI | Form habits | Grid bảng điểm theo học kỳ + import CSV |
| Student UI | Hiển thị habits | Hiển thị transcript + GPA tích luỹ |
| ML features | 6 numeric + gender + major one-hot | 26 course grades + derived + optional demographic |
| Model | LGBM + KNN | Baseline + candidates; chọn theo scorecard |
| Model Lab | Không có | Có, admin-only |
| Docs | SRS v1.1.3 | SRS v2, SDD v2, README, Model Report, ADR |
| Tests | Không có | Unit + integration + NFR |

---

## 3. Mục tiêu & phạm vi V2

### 3.1 Mục tiêu

**M1 — SRS v2:** mô tả đúng dataset mới, feature set, data model, API/UI, ML requirements, NFR, acceptance criteria.

**M2 — Project V2:** migrate toàn bộ code/database/UI/ML sang dataset mới, loại bỏ hoàn toàn dataset cũ.

**M3 — Model Selection:** so sánh tối thiểu 5 phương án trên cùng protocol, **cho từng cutoff `i = 1..7`**; chọn model theo scorecard + NFR; ghi report/ADR.

**M4 — Model Lab:** trang riêng cho developer (`/dev/model-lab`) để debug/test model với nhiều bộ giá trị, so sánh model, probability curve, **cutoff sweep**, confidence panel, neighbor inspector.

### 3.2 Không thuộc phạm vi

- Real-time data integration.
- Cloud deployment.
- Mobile app.
- Student self-registration.
- Auto retrain theo lịch.
- Runtime auto-switch nhiều model (chỉ so sánh offline).
- Explainable AI nâng cao (SHAP UI).

---

## 4. SRS v2 — các thay đổi chính

Đã tạo draft: `doc/DACN SRS v2.md`.

Tóm tắt thay đổi:

1. **Dataset:** mô tả nguồn, 1.656 dòng, 56/57 biến, 50 môn, target GPA, data quality.
2. **Prediction scenario:** dự đoán GPA tốt nghiệp tại cutoff `i` = số học kỳ đã có dữ liệu (`1..7`, mặc định `i = 4`); càng ít học kỳ → confidence càng thấp và xác suất hiển thị bị trừ hao `penalty(m)` với `m = 8 − i`.
3. **Feature set:** môn của học kỳ `≤ i` (mốc 26 môn HK1–4) + derived + `cutoff_i`/`m`; loại leakage/outcome; không cho `i = 8`.
4. **Data model:** StudentProfile mới (thêm `current_semester`/cutoff), CourseCatalog, CourseResult, PredictionHistory thêm model_id + confidence + adjusted_probability + missing_semesters.
5. **FR mới:** Manage Transcript, View Course Catalog, Model Lab, View Model Registry, View Provenance, **Prediction Confidence & Cutoff**.
6. **Business rules mới:** chỉ dùng môn `≤ i`; mỗi history ghi model version + cutoff + confidence; Model Lab không ghi history; không cho `i = 8`; penalty/confidence lấy từ validation; **dự đoán không giới hạn nhưng cooldown 60 giây**; `i = 1` cảnh báo mạnh.
7. **Thay đổi so với v1:** bỏ giới hạn **1 lần/ngày** → **không giới hạn + cooldown 1 phút**; đổi ngữ cảnh "học sinh" → **"sinh viên"**.
8. **NFR mới:** reproducibility, data provenance, model governance, observability.
9. **ML requirements:** candidate models, metrics, model selection, Model Lab.
10. **Acceptance criteria:** dataset cũ bị loại bỏ; UI/API/DB/ML/docs đồng bộ.

### 4.1 Traceability SRS v2 → Project V2

| SRS v2 | Project V2 hạng mục |
|---|---|
| Dataset & feature set | Phase 0 data audit, Phase 3 ML |
| StudentProfile/CourseResult | Phase 2 DB |
| FR-03/11/12/13 | Phase 5 backend, Phase 6 frontend |
| FR-04/05 | Phase 3 ML, Phase 5 API |
| FR-14/15/16 | Phase 7 Model Lab |
| NFR-01..12 | Phase 8 benchmark/test |
| Acceptance criteria | Phase 8 DoD |

---

## 5. Project V2 — kiến trúc & thay đổi

### 5.1 Database

**Bảng mới/cập nhật:**

```text
StudentProfile
  profile_id, user_id, student_code, full_name,
  sex, birth_place, academic_years, current_semester,
  created_at, updated_at

CourseCatalog
  course_code PK, course_name, semester, group,
  is_prediction_feature, description

CourseResult
  result_id PK, profile_id FK, course_code FK,
  grade NULL, created_at, updated_at
  UNIQUE(profile_id, course_code)

PredictionHistory
  history_id PK, user_id FK, target_gpa, predicted_gpa,
  success_probability, adjusted_probability, confidence,
  semesters_completed, missing_semesters,
  similar_student_count, model_id, model_version, feature_version,
  prediction_date, created_at
```

**Bỏ:** `attendance_percentage`, `study_hours_per_day`, `sleep_hours_per_day`, `social_hours_per_week`, `previous_cgpa`.

**Migration (đã chốt: tạo DB mới, bỏ dữ liệu cũ):**

- Dữ liệu cũ khác format (habits vs transcript) → **không migrate**.
- Backup `data/app.db` (nếu cần tham khảo), sau đó **tạo DB mới** với schema V2.
- Seed admin + course catalog + demo profiles/transcripts.
- Không viết script giữ dữ liệu cũ; không dùng Alembic.

### 5.2 Backend API

**Profile:**

- `GET /api/profile/me` → personal info + transcript + `gpa_to_date` + `transcript_completeness`.
- `PUT /api/admin/profiles/{id}` → personal info.
- `PUT /api/admin/profiles/{id}/transcript` → bulk upsert course results.
- `GET /api/admin/courses` → course catalog.
- `GET /api/admin/profiles/{id}/transcript` → transcript của student.

**Prediction:**

- `POST /api/predictions` → giữ request `{target_gpa}`; cutoff `i` suy ra từ transcript/`current_semester` (hoặc optional field).
- **Cooldown 60 giây:** nếu gọi lại quá sớm → trả `429` kèm `retry_after_seconds`; không ghi history.
- Internal: xác định cutoff `i`; build feature từ transcript tại `i`; predict; probability; tính confidence + `P_display`; save history với model_id, cutoff, confidence.
- Response thêm `model_id`, `model_version`, `semesters_completed`, `missing_semesters`, `confidence`, `adjusted_probability`, `warning`; giữ các field cũ.

**Model Lab:**

- `GET /api/dev/model-lab/models`
- `GET /api/dev/model-lab/models/{id}`
- `POST /api/dev/model-lab/predict`
- `POST /api/dev/model-lab/sweep`
- `POST /api/dev/model-lab/cutoff-sweep`
- `POST /api/dev/model-lab/compare`
- `POST /api/dev/model-lab/benchmark`

**Admin user:** giữ nguyên.

### 5.3 Frontend

**Admin edit profile:**

- Personal info: student_code, full_name, sex, birth_place, academic_years, **current_semester (cutoff)**.
- Transcript grid theo học kỳ 1–8, mỗi môn input 0–4 hoặc blank; học kỳ `> current_semester` **không được dùng** cho prediction.
- Import CSV/Excel (Should): cột `course_code,grade`.
- Validate trước khi lưu; hiển thị GPA tích luỹ tạm tính.

**Student dashboard:**

- Personal info.
- Transcript summary theo học kỳ.
- GPA tích luỹ đến cutoff hiện tại.
- Prediction form target GPA + hiển thị cutoff `i` / số học kỳ còn thiếu `m`.
- Kết quả + model version + **confidence** + **adjusted probability** + warning.
- Nút dự đoán hiển thị **cooldown countdown** sau mỗi lần dự đoán.

**Admin profiles list:**

- Hiển thị transcript completeness, GPA to date, số môn đã nhập.
- Nút Setup/Edit.

**Admin dashboard:**

- Thống kê user/profile/transcript completeness.
- Model production + dataset version.

**Model Lab:** xem mục 7.

### 5.4 ML pipeline

**Feature spec v2:**

- Course grades của học kỳ `≤ i` (mốc `i = 4` = 26 môn HK1–4).
- Missing indicator cho mỗi môn (nếu dùng labeled/missing); môn `> i` luôn coi là missing.
- Derived: `gpa_to_date`, `failed_count`, `missing_count`, `trend`, group means, `cutoff_i`, `m`.
- Optional: BirthPlace grouped.
- Không dùng Sex/Academic Years/outcome.

**Training:**

- Load coded dataset.
- Validate schema + target.
- **Per-cutoff construction:** với mỗi `i = 1..7`, tạo feature matrix (môn `≤ i`), mask môn `> i` thành missing.
- Build feature matrix + feature names.
- Fit imputer/scaler/encoders/KNN **trên train của từng cutoff**.
- Train candidates.
- Evaluate per-cutoff + save metrics.
- **Calibration:** fit `confidence(i)` và `penalty(m)` trên validation; enforce confidence đơn điệu không giảm. **Mặc định dùng Cách 2** (cận dưới tin cậy); **Cách 1** (`k×m`) chỉ tính/hiển thị trong Model Lab để tham khảo.
- Save artifact: model(s) per cutoff (hoặc single model + `i`), feature spec, course catalog, imputer/scaler, KNN reference, metrics, calibration table, dataset hash, feature version.

**Inference:**

- Load production model from registry.
- Xác định cutoff `i` từ transcript/`current_semester`.
- Build feature vector từ transcript tại `i` (môn `> i` → imputer).
- Predict GPA + probability + confidence + `P_display` + similar count.
- Return model metadata + cutoff/thông tin thiếu.

**Model runtime interface:**

```python
class ModelRuntime(Protocol):
    model_id: str
    metadata: dict
    def predict(self, profile, transcript, target_gpa, cutoff: int) -> PredictionResult: ...
    def predict_curve(self, profile, transcript, target_grid, cutoff: int) -> list[CurvePoint]: ...
    def neighbors(self, profile, transcript, k, cutoff: int) -> list[Neighbor]: ...
```

### 5.5 Config

Thêm:

```python
MODEL_DIR = DATABASE_DIR / "models"
MODEL_REGISTRY_PATH = DATABASE_DIR / "model_registry.json"
PRODUCTION_MODEL_ID = os.getenv("PRODUCTION_MODEL_ID", "lgbm_knn_v2")
FEATURE_VERSION = "v2_cutoff"
DEFAULT_CUTOFF = int(os.getenv("DEFAULT_CUTOFF", "4"))
TOTAL_SEMESTERS = 8
DATASET_PATH = BASE_DIR / "TrainingData" / "Dataset on determinants..." / "repository" / "data" / "02_processed_dataset_harmonized_coded.xlsx"
ENABLE_MODEL_LAB = os.getenv("ENABLE_MODEL_LAB", "true").lower() == "true"
```

### 5.6 Docker

- Đảm bảo copy toàn bộ dataset mới (hoặc mount volume).
- `libgomp1` vẫn cần cho LightGBM.
- `DATA_DIR` volume giữ DB/model.
- Benchmark cold start trong container.

---

## 6. Model selection plan

### 6.1 Candidates

> "1 thuật toán" **không còn là yêu cầu**. Thực nghiệm gồm cả model đơn và model kết hợp/tuần tự/hybrid. Ưu tiên GPA accuracy.

| ID | Nhóm | GPA | Probability | Vai trò |
|---|---|---|---|---|
| H1 | Kết hợp (tuần tự) | LGBM Regressor | KNN empirical | Baseline / fallback |
| S1 | Đơn | LGBM Regressor | LGBM leaf / target-augmented | Ứng viên GPA cao |
| S2 | Đơn | RF Regressor | RF leaf distribution | Ứng viên cân bằng |
| S3 | Đơn | KNN Regression | KNN empirical | Negative control |
| S4 | Đơn | HistGB Regressor | HistGB leaf | Challenger nhẹ |
| H2 | Kết hợp | LGBM + KNN Regression | KNN empirical | Thử cải thiện GPA |
| H3 | Hybrid | RF + LGBM ensemble | RF leaf / KNN | Challenger GPA |

### 6.2 Protocol

- **Per-cutoff:** chạy cùng protocol cho `i = 1..7`; báo cáo từng cutoff + trung bình có trọng số.
- Split cố định: 70% train / 15% validation / 15% test (hoặc 5-fold CV trên train+val, test giữ nguyên).
- Fit encoder/imputer/scaler/KNN chỉ trên train fold của từng cutoff.
- Target grid: 2.0, 2.2, …, 3.4 (dataset max 3.48).
- Không dùng môn `> i`/outcome.
- Lưu seed/split indices + danh sách cutoff.

### 6.3 Metrics

**GPA:** MAE, RMSE, R² (mean ± std) **theo từng cutoff**.

**Probability:** Brier, LogLoss, ECE, AUC, reliability, monotonicity **theo từng cutoff**.

**Confidence:** `confidence(i)` đơn điệu không giảm; tương quan với sai số thực tế.

**Adjusted probability:** Brier/ECE của `P_display` không tệ hơn `P_raw` (ngưỡng cho phép, ví dụ +0.01).

**Consistency:** corr(predicted_gpa, probability), probability giảm khi target tăng; `P_display ≤ P_raw`.

**NFR:** p50/p95/p99 latency, RAM, cold start, artifact size, Docker (đo cho cấu hình hỗ trợ mọi cutoff).

### 6.4 Hard gates

- CPU only.
- p95 < 100 ms.
- RAM < 500 MB.
- Cold start < 3 s.
- API contract không đổi.
- Không leakage (đặc biệt không cho `i = 8`).

### 6.5 Scorecard

**Ưu tiên đã chốt: GPA accuracy.**

| Tiêu chí | Trọng số |
|---|---:|
| **GPA accuracy (theo cutoff)** | **40%** |
| Probability quality + calibration | 20% |
| Confidence đúng đắn (đơn điệu, tương quan sai số) | 5% |
| Latency | 15% |
| RAM/cold start/size | 10% |
| Maintainability/portability | 10% |

> Số thuật toán không còn là tiêu chí chấm điểm.

### 6.6 Kỳ vọng sơ bộ

- **H1** có thể thắng GPA accuracy (baseline).
- **S2** có thể cân bằng GPA + probability + đơn giản.
- **S3** là negative control; GPA thấp hơn rõ rệt.
- **S1** cần đo probability leaf trên feature mới.
- **H3/H2** có thể cải thiện GPA nhưng phải kiểm tra NFR.
- **Cutoff thấp (`i = 1–2`)** kém chính xác hơn rõ rệt; cần confidence thấp + penalty lớn. **`i = 1` vẫn cho phép** nhưng hiển thị cảnh báo mạnh.
- Quyết định cuối cùng theo scorecard, không theo cảm tính.

### 6.7 Deliverables

- `doc/MODEL_SELECTION_REPORT.md`: bảng metrics, NFR, scorecard, Pareto, kết luận từng tiêu chí, model bị loại + lý do.
- `doc/adr/0001-model-selection.md`: quyết định + trade-off.
- `data/model_registry.json`, `data/models/*`, `data/experiments/*`.

---

## 7. Model Lab plan

Chi tiết đầy đủ ở `doc/KE_HOACH_V2_MODEL_LAB.md`. Tóm tắt:

### 7.1 Vị trí & quyền

- **Trang riêng cho developer:** `GET /dev/model-lab` (không nằm trong Admin Panel).
- `/api/dev/model-lab/*`.
- Yêu cầu role ADMIN + env `ENABLE_MODEL_LAB`; middleware chặn `/dev` và `/api/dev`.

### 7.2 Tính năng

- Chọn model từ registry + xem metadata.
- Nhập profile/transcript + **chọn cutoff `i`** + target GPA.
- Predict: GPA, probability, **confidence**, **adjusted probability**, similar count, latency, warnings.
- Probability curve target 0.01–4.0.
- **Cutoff sweep i = 1..7:** thấy GPA/probability/confidence/P_display thay đổi theo lượng dữ liệu.
- **Confidence panel:** `i`, `m`, `confidence`, `P_raw`, `P_display`, `penalty(m)`.
- Sweep 1 feature (target hoặc course grade/derived feature), tối đa 200 điểm.
- Compare nhiều model trên cùng input.
- Neighbor inspector.
- Feature vector + encoded vector.
- Export JSON/CSV.
- Không ghi history, không ảnh hưởng cooldown 60 giây của student.

### 7.3 API

- `GET /api/dev/model-lab/models`
- `GET /api/dev/model-lab/models/{id}`
- `POST /api/dev/model-lab/predict`
- `POST /api/dev/model-lab/sweep`
- `POST /api/dev/model-lab/cutoff-sweep`
- `POST /api/dev/model-lab/compare`
- `POST /api/dev/model-lab/benchmark`

### 7.4 UI

- Model selector + metadata.
- Form transcript theo học kỳ (thay vì habits).
- Result cards.
- SVG/canvas chart (không thêm thư viện).
- Compare table + delta.
- Neighbor table.
- Export.

### 7.5 An toàn

- Admin-only.
- Whitelist model_id.
- Không upload model.
- Validate input; giới hạn sweep/iterations.
- Không log transcript đầy đủ.

---

## 8. Work breakdown

### Phase 0 — Data audit & quyết định (1–2 ngày)

| Task | File | DoD |
|---|---|---|
| 0.1 Chốt canonical dataset | `doc/DATA_AUDIT.md` | Ghi rõ coded vs labeled, missing/zero |
| 0.2 Tạo course catalog | `data/course_catalog.json` | 50 môn, semester/group/name |
| 0.3 Tạo feature spec v2 | `data/feature_spec_v2.json` | Môn theo cutoff + derived + `i`/`m` + loại trừ |
| 0.4 Xác minh GPA formula, duplicate, target range | `doc/DATA_AUDIT.md` | Có kết luận |
| 0.5 Chốt tạo lại DB (bỏ dữ liệu cũ) | `doc/DATA_AUDIT.md` | Quyết định rõ |
| 0.6 Chốt cutoff hỗ trợ i = 1..7 + cách tính confidence/penalty | `doc/DATA_AUDIT.md` | Công thức + nguồn validation |

### Phase 1 — SRS v2 & SDD v2 (1–2 ngày)

| Task | File | DoD |
|---|---|---|
| 1.1 Review SRS v2 draft | `doc/DACN SRS v2.md` | Được duyệt |
| 1.2 Cập nhật SDD v2 | `doc/DACN SDD v2.md` | DB/API/module/ML mới |
| 1.3 Cập nhật traceability | `doc/SRS_v2_TRACEABILITY.md` | FR → task/test |
| 1.4 Cập nhật README | `README.md` | Dataset/feature/UI mới |

### Phase 2 — Database mới (tạo lại, bỏ dữ liệu cũ) (2 ngày)

| Task | File | DoD |
|---|---|---|
| 2.1 Sửa `StudentProfile` | `backend/models/student_profile.py` | Bỏ habits; thêm personal fields |
| 2.2 Thêm `CourseCatalog` | `backend/models/course.py` | Model + seed |
| 2.3 Thêm `CourseResult` | `backend/models/course_result.py` | Unique constraint |
| 2.4 Sửa `PredictionHistory` | `backend/models/prediction_history.py` | model_id/version + cutoff/confidence/P_display |
| 2.5 Tạo lại DB (drop cũ) | `backend/db.py` / script reset | DB mới + schema V2 |
| 2.6 Seed catalog + demo profiles | `backend/seed.py` | Có dữ liệu demo |
| 2.7 Schemas/services | `backend/schemas/*`, `backend/services/*` | CRUD transcript |

### Phase 3 — ML pipeline v2 (2–3 ngày)

| Task | File | DoD |
|---|---|---|
| 3.1 Feature builder | `backend/ml/features.py` | Môn ≤ i + derived + `i`/`m`; missing handling |
| 3.2 Train baseline v2 | `backend/ml/train.py` | Artifact per-cutoff + calibration + metrics |
| 3.3 Runtime interface | `backend/ml/runtime.py` | Interface có `cutoff` |
| 3.4 LGBM+KNN runtime | `backend/ml/runtimes/lgbm_knn.py` | Baseline per-cutoff |
| 3.5 RF/KNN/LGBM runtimes | `backend/ml/runtimes/*` | Candidates |
| 3.6 Registry | `backend/ml/registry.py` | Đọc/ghi metadata + calibration |
| 3.7 MLService đọc production model | `backend/ml/ml_service.py` | API cũ không đổi; trả confidence |

### Phase 4 — Model selection experiments (2–3 ngày)

| Task | File | DoD |
|---|---|---|
| 4.1 Evaluation harness | `backend/ml/evaluation.py`, `metrics.py` | CV + probability + per-cutoff |
| 4.2 Benchmark NFR | `backend/ml/benchmark.py` | Latency/RAM/cold start |
| 4.3 Chạy candidates (H1, S1–S4, H2, H3) trên i = 1..7 | `data/experiments/*` | metrics.json/report.md |
| 4.4 Calibration confidence/penalty | `backend/ml/calibration.py` | Bảng `confidence(i)`, `penalty(m)` |
| 4.5 Scorecard + Pareto | `doc/MODEL_SELECTION_REPORT.md` | Kết luận |
| 4.6 ADR | `doc/adr/0001-model-selection.md` | Quyết định |
| 4.7 Refit production artifact | `data/models/*` | Registry cập nhật |

### Phase 5 — Backend APIs (2 ngày)

| Task | File | DoD |
|---|---|---|
| 5.1 Profile API mới | `backend/routers/profile.py` | Transcript + GPA to date |
| 5.2 Admin transcript API | `backend/routers/admin.py` | Upsert/list |
| 5.3 Course catalog API | `backend/routers/admin.py` | GET courses |
| 5.4 Prediction API dùng feature mới | `backend/routers/prediction.py` | Contract giữ nguyên |
| 5.5 Schemas | `backend/schemas/profile.py`, `course.py`, `prediction.py` | Validate |
| 5.6 Model Lab API | `backend/routers/model_lab.py` | Predict/sweep/compare |
| 5.7 Main routes | `backend/main.py` | Page/API include |

### Phase 6 — Frontend (2–3 ngày)

| Task | File | DoD |
|---|---|---|
| 6.1 Admin edit profile + transcript grid | `frontend/templates/admin/edit_profile.html`, `admin.js` | Nhập/lưu được; chọn cutoff |
| 6.2 Admin profiles list | `frontend/templates/admin/profiles.html` | Completeness/GPA |
| 6.3 Student dashboard transcript | `frontend/templates/dashboard.html`, `dashboard.js` | Hiển thị đúng; confidence |
| 6.4 History | `frontend/static/js/history.js` | Model version + cutoff/confidence |
| 6.5 Course catalog page | `frontend/templates/admin/courses.html` | Danh sách môn |
| 6.6 CSS | `frontend/static/css/style.css` | Responsive |

### Phase 7 — Model Lab (3–4 ngày)

| Task | File | DoD |
|---|---|---|
| 7.1 Schema/service | `backend/schemas/model_lab.py`, `services/model_lab_service.py` | Load/cache model |
| 7.2 Router | `backend/routers/model_lab.py` | API |
| 7.3 Trang developer + route | `frontend/templates/dev/model_lab.html` | Page `/dev/model-lab` |
| 7.4 JS predict/curve/sweep/compare | `frontend/static/js/model_lab.js` | Cutoff sweep + confidence panel |
| 7.5 Export JSON/CSV | `frontend/static/js/model_lab.js` | Tải file |
| 7.6 Tests auth/no-history | `tests/test_model_lab_api.py` | Pass |

### Phase 8 — Test, NFR, docs, Docker (2 ngày)

| Task | File | DoD |
|---|---|---|
| 8.1 Unit tests ML | `tests/test_features.py`, `test_probability.py`, `test_confidence.py` | Pass |
| 8.2 Integration tests API | `tests/test_profile_api.py`, `test_prediction_api.py` | Pass |
| 8.3 NFR benchmark | `doc/NFR_BENCHMARK.md` | Số liệu |
| 8.4 Docker build/run | `Dockerfile`, `docker-compose.yml` | Chạy được |
| 8.5 Docs sync | `doc/*`, `README.md` | Đồng bộ |
| 8.6 Demo checklist | `doc/DEMO_CHECKLIST.md` | Kịch bản demo |

**Tổng:** 16–20 ngày làm việc.

---

## 9. Test plan

### 9.1 Unit

| Test | Nội dung |
|---|---|
| `test_features.py` | Môn ≤ i; môn > i thành missing; missing indicator; derived features; loại leakage |
| `test_probability.py` | 0 neighbor → 50; all/none; monotonic |
| `test_confidence.py` | `confidence(i)` đơn điệu; `P_display = clip(P_raw − penalty, 0, 100)`; `i = 8` bị từ chối |
| `test_course_catalog.py` | 50 môn; semester/group đúng |
| `test_metrics.py` | MAE/RMSE/R²/Brier/ECE |
| `test_registry.py` | Load model; model_id lạ bị từ chối |

### 9.2 Integration

| Test | Nội dung |
|---|---|
| `test_profile_api.py` | GET profile có transcript; PUT transcript upsert |
| `test_prediction_api.py` | Contract `{target_gpa}`; response có model_id + cutoff + confidence; i = 8 → lỗi |
| `test_cooldown.py` | Dự đoán không giới hạn; lần 2 trong 60s → `429` + `retry_after_seconds`; hết cooldown → thành công |
| `test_model_lab_api.py` | 401/403/200; no history |
| `test_admin_transcript.py` | Validate grade 0–4; unknown course |
| `test_schema.py` | DB schema mới; old fields absent |

### 9.3 NFR

- 1.000 prediction requests; p95 < 100ms.
- RAM < 500MB.
- Cold start < 3s.
- Docker.

### 9.4 Manual UI

- Admin nhập transcript nhiều môn; lưu; student xem đúng.
- Student predict; kết quả; history.
- Model Lab predict/curve/sweep/compare/export.
- Student không truy cập Model Lab.
- Model Lab không tạo history.
- Missing courses → warning.

---

## 10. Risks

| Rủi ro | Mức độ | Giảm thiểu |
|---|---|---|
| Missing/zero semantics sai | Cao | Data audit; so labeled vs coded; missing indicator |
| Leakage do dùng môn > i/HK5–8 | Cao | Feature spec theo cutoff; test tự động; chặn i = 8 |
| Confidence/penalty không có cơ sở | Trung bình | Fit từ validation; báo cáo Brier/ECE; test đơn điệu |
| Cutoff thấp quá kém | Trung bình | Cảnh báo mạnh; từ chối i < 2 nếu R² quá thấp |
| GPA formula khác giả định | Trung bình | Xác minh với dữ liệu; ghi chú credit weighting |
| `Sex`/`BirthPlace` gây nhiễu | Trung bình | Bỏ Sex; group BirthPlace; CV |
| Model mới fail NFR | Trung bình | Hard gates + fallback |
| DB cũ bị bỏ nhầm | Thấp | Backup `data/app.db` trước khi tạo DB mới |
| UI nhập 26 môn thủ công | Trung bình | Grid + CSV import; preset |
| Model Lab lộ dữ liệu | Trung bình | Admin-only; whitelist; no upload |
| Dataset 1.656 dòng nhỏ | Trung bình | CV; báo cáo CI; không overclaim |
| Tài liệu lệch | Trung bình | SRS v2 + SDD v2 + traceability |
| Scope creep | Trung bình | MVP trước; Should/Could sau |

---

## 11. Acceptance criteria

- [ ] Dataset cũ bị loại bỏ khỏi code/config/README/artifacts.
- [ ] Dataset mới dùng thống nhất cho train/eval/inference.
- [ ] SRS v2 + SDD v2 + README cập nhật.
- [ ] DB schema mới: StudentProfile + CourseCatalog + CourseResult; không còn habits.
- [ ] Admin nhập/sửa transcript; student xem transcript.
- [ ] Prediction API giữ contract `{target_gpa}`; history có model_id + cutoff + confidence.
- [ ] Hỗ trợ cutoff i = 1..7; confidence đơn điệu không giảm; `P_display` từ validation.
- [ ] Model Lab admin-only `/dev/model-lab`; predict/curve/sweep/compare/export; cutoff sweep + confidence panel; không ghi history.
- [ ] Ít nhất 5 model được so sánh cùng protocol trên từng cutoff.
- [ ] Model Selection Report + ADR.
- [ ] NFR pass: p95 < 100ms, RAM < 500MB, cold start < 3s, CPU only.
- [ ] Tests pass.
- [ ] Docker build/run.

---

## 12. Quyết định đã chốt & câu hỏi còn lại

### 12.1 Đã chốt

| # | Quyết định |
|---|---|
| 1 | "1 thuật toán" **không còn là yêu cầu**. Thực nghiệm gồm cả 1 model (regression-only / KNN-only / RF-only) và 2 model/kết hợp/tuần tự/hybrid. |
| 2 | **Ưu tiên GPA accuracy** (scorecard GPA 40%). |
| 3 | Model Lab là **trang riêng cho developer** `/dev/model-lab`, bảo vệ bằng role ADMIN + `ENABLE_MODEL_LAB`. |
| 4 | **Tạo database mới, bỏ dữ liệu cũ** — không migrate. |
| 5 | Đồng ý thêm dev deps `pytest`, `httpx`, `psutil`, `openpyxl`. |
| 6 | **Prediction point linh hoạt (hướng B):** cutoff `i` = số học kỳ đã có dữ liệu, `1 ≤ i ≤ 7`, mặc định `i = 4`; không cho `i = 8`. |
| 7 | **Confidence giảm khi thiếu thông tin:** `m = 8 − i`; hiển thị `confidence`, `P_raw`, `P_display = clip(P_raw − penalty(m), 0, 100)`; `confidence` và `penalty` suy ra từ validation, không hard-code. |
| 8 | **Canonical dataset:** dùng **coded** cho ML, **labeled** cho hiển thị. |
| 9 | **Missing vs zero:** giữ **missing thật (NULL) + missing indicator** thay vì 0. |
| 10 | **Target GPA range:** giữ **0–4.0**, chỉ cảnh báo khi > 3.48. |
| 11 | **Transcript input:** **grid thủ công + CSV import**. |
| 12 | **Penalty mặc định = Cách 2** (cận dưới tin cậy); **Cách 1** (`k×m`) chỉ tính/hiển thị trong Model Lab để tham khảo. |
| 13 | **`i = 1` vẫn được phép** nhưng hiển thị cảnh báo mạnh (không chặn). |
| 14 | **Dự đoán không giới hạn**, thay bằng **cooldown 60 giây**; Model Lab là **demo/academic**. |

### 12.2 Còn lại

Không còn câu hỏi chặn. Các mục từng mở đã được chốt ở mục 12.1.

---

## 13. Phụ lục

### 13.1 Course catalog HK1–4

Xem SRS v2 §2.2.4. Tổng 26 môn:

- HK1: 7 môn.
- HK2: 8 môn.
- HK3: 5 môn.
- HK4: 6 môn.

### 13.2 Lệnh dự kiến

```bash
# Data audit
python -m scripts.audit_dataset

# Train baseline + candidates
python train_model.py

# Experiment (per cutoff i = 1..7)
python -m backend.ml.experiments.run_experiment --config experiments/lgbm_knn_v2.json --cutoffs 1-7

# Compare
python -m backend.ml.experiments.compare_models --models lgbm_knn_v2 rf_single_v2 knn_only_v2

# Calibration confidence(i) + penalty(m)
python -m backend.ml.calibration --model lgbm_knn_v2

# Benchmark
python -m backend.ml.benchmark --model rf_single_v2 --iterations 1000

# Test
pytest -q

# Run
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### 13.3 Mapping FR → Phase

| FR | Phase |
|---|---|
| FR-03, FR-11, FR-12, FR-13 | Phase 2, 5, 6 |
| FR-04, FR-05 | Phase 3, 5 |
| FR-14, FR-15, FR-16 | Phase 7 |
| NFR-01..12 | Phase 8 |

---

*END OF PLAN*
