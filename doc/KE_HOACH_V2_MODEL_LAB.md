# KẾ HOẠCH V2 — MODEL LAB & MODEL SELECTION

**Dự án:** Target GPA Achievement Prediction System
**Phiên bản kế hoạch:** 2.0
**Ngày lập:** 2026-12-05
**Trạng thái:** Draft — chờ xác nhận
**Tài liệu liên quan:**
- `doc/DACN SRS v2.md` — SRS v2 (draft)
- `doc/KE_HOACH_V2_SRS_VA_PROJECT.md` — kế hoạch tổng thể V2
- Dataset: `TrainingData/Dataset on determinants of cumulative academic per/`

> Tài liệu này là bản chi tiết cho 2 hạng mục: **Model Lab** và **Model Selection**.
> Tài liệu này đã được cập nhật theo dataset mới (1.656 sinh viên, kết quả môn học), thay thế hoàn toàn bản 1.0 dựa trên dataset habits cũ.
> **Model Lab là công cụ demo/học thuật** để debug và so sánh model; **không phải thành phần production-grade** bắt buộc.

---

## 0. Tóm tắt

Dataset mới không còn các biến habits (Attendance, Study Hours, Sleep, Social, Previous CGPA, Major). Vì vậy:

- **Input của Model Lab** giờ là **hồ sơ cơ bản + bảng điểm theo cutoff `i`** (mặc định `i = 4` = 26 môn HK1–4), không phải form 8 trường habits.
- **Target** là `GPA` tốt nghiệp cuối khoá, thực tế 0.0–3.48.
- **Feature set production** linh hoạt theo cutoff: môn của học kỳ `≤ i` + derived; loại môn `> i`/Capstone/outcome để tránh leakage; không cho `i = 8`.
- **Model candidates** gồm cả **1 model** và **2 model/kết hợp/hybrid** (chi tiết mục 5). "1 thuật toán" không còn là yêu cầu; mục tiêu là tìm model cho **GPA chính xác nhất** trong khi vẫn đạt NFR.
- **Confidence theo lượng thông tin:** `m = 8 − i`; khi `m` càng lớn, confidence càng thấp và xác suất hiển thị bị trừ hao `penalty(m)` (mục 6).

Model Lab là **trang riêng cho developer** (yêu cầu quyền Admin) để:
- Nhập bảng điểm + chọn cutoff + target, xem GPA dự đoán, xác suất, confidence, neighbor, latency.
- Vẽ probability curve theo target.
- Cutoff sweep `i = 1..7` và sweep 1 feature (thường là 1 môn hoặc target).
- So sánh nhiều model trên cùng input.
- Export JSON/CSV.

Model Selection là quy trình **đo trên cùng protocol**, tạo scorecard + Pareto + báo cáo/ADR để chọn model có bằng chứng.

> Nguyên tắc: **production đóng băng cho đến khi có Model Selection Report**. Model Lab là công cụ **demo/academic**, không phải production; không ghi `PredictionHistory`, không ảnh hưởng cooldown 60 giây của student.

---

## 1. Hiện trạng & khoảng trống

### 1.1 Pipeline hiện tại (trước V2)

```text
profile habits (8 trường)
        |
LightGBM Regressor -> predicted_gpa
        |
KNN (K=50) trên feature đã scale -> 50 láng giềng -> % đạt target -> success_probability
```

- `train.py` fit `StandardScaler` + `NearestNeighbors` trên **toàn bộ X** (gồm cả test) → nguy cơ leakage khi đánh giá.
- `ml_service` chỉ load **một** artifact duy nhất.
- Không có metadata (dataset hash, ngày train, hyperparams, metrics).
- Không có API/UI debug; muốn test phải dùng tài khoản student (cooldown 60 giây).
- Không có test tự động.

### 1.2 Dataset mới

| Hạng mục | Giá trị |
|---|---|
| Số bản ghi | 1.656 |
| Số cột | 57 (README ghi 56 — cần chốt) |
| Chương trình | Kỹ thuật Ô tô |
| Target | `GPA` (0.0 – 3.48; max 3.4808) |
| Môn học | 50 môn, 8 học kỳ; HK1–4 = 26 môn (mốc `i = 4`) |
| Feature production | Môn `≤ i` + derived; loại `> i`/HK5–8/outcome; không cho `i = 8` |
| Cutoff | `i = 1..7`, mặc định 4; `m = 8 − i` |
| Missing | Bản labeled nhiều NaN; bản coded dùng 0 — cần audit |
| Sex | 1.652 nam / 4 nữ → bỏ khỏi feature chính |
| BirthPlace | 28 giá trị → nhóm hoặc bỏ |

### 1.3 Khảo sát sơ bộ trên dataset mới (chưa phải kết luận)

Split 80/20 tại **cutoff `i = 4`**, `random_state=42`, feature HK1–4 + Sex, target `GPA` (chưa chạy per-cutoff):

**GPA layer:**

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| LightGBM 300 cây | **0.1034** | **0.1575** | **0.9113** |
| HistGradientBoosting | 0.1133 | 0.1656 | 0.9019 |
| RandomForest 300 cây | 0.1219 | 0.1729 | 0.8932 |
| KNN Regression k=50 (distance) | 0.1897 | 0.2855 | 0.7084 |

**Probability layer (KNN empirical, HK1–4):**

| Target | Brier | AUC | Mean predicted | Actual |
|---:|---:|---:|---:|---:|
| 2.0 | 0.0661 | 0.9096 | 0.905 | 0.898 |
| 2.3 | 0.1114 | 0.9408 | 0.778 | 0.735 |
| 2.5 | 0.1118 | 0.9614 | 0.534 | 0.497 |
| 2.8 | 0.0687 | 0.9697 | 0.150 | 0.166 |
| 3.0 | 0.0374 | 0.9807 | 0.045 | 0.057 |
| 3.2 | 0.0080 | 0.9858 | 0.012 | 0.009 |

**Nhận xét nhanh:**
- HK1–4 đủ tín hiệu (R² ~0.91).
- Toàn bộ 50 môn cho R² ~0.94 nhưng **không hợp lệ** (leakage: GPA ≈ trung bình điểm các môn, corr 0.994).
- KNN-only tốt hơn dataset cũ nhưng vẫn kém LGBM rõ rệt.
- RandomForest one-model là candidate đáng thử (GPA gần LGBM, probability leaf tốt trên dataset cũ); "1 thuật toán" không còn là ràng buộc, nên so sánh công bằng với các phương án 2 model.
- Cần CV + NFR trước khi chốt.

### 1.4 Khoảng trống

| # | Vấn đề | Ảnh hưởng |
|---|---|---|
| G1 | Không có console/UI debug model | Khó test nhiều giá trị, khó demo |
| G2 | 2 thuật toán (LGBM+KNN) chưa có tài liệu so sánh | Khó bảo vệ trước hội đồng |
| G3 | Không có evaluation harness/metrics lưu trong artifact | Không tái lập, không so sánh |
| G4 | KNN/scaler fit trên toàn bộ X | Leakage khi đánh giá |
| G5 | `ml_service` hard-code 1 artifact | Không load nhiều model để so sánh |
| G6 | Thiếu metadata model | Không truy vết |
| G7 | Không có test | Rủi ro regression |
| G8 | Docs chưa thống nhất mô tả ML | Cần SRS v2 + SDD v2 |
| G9 | DB/WAL đang bị track | Repo bẩn |

---

## 2. Mục tiêu & phạm vi

### 2.1 Mục tiêu

**M1 — Model Lab:** trang riêng cho developer `/dev/model-lab` cho phép:
- Nhập hồ sơ + bảng điểm theo cutoff `i` (mặc định `i = 4`) + target GPA.
- Chọn model từ registry.
- Xem GPA, probability, **confidence**, **adjusted probability**, số neighbor, latency, warnings.
- Probability curve, sensitivity sweep, **cutoff sweep i = 1..7**, compare model.
- Neighbor inspector, feature vector, export JSON/CSV.
- **Không** ghi history, **không** ảnh hưởng cooldown 60 giây của student.

**M2 — Model Selection có bằng chứng:**
- Experiment harness tái lập được.
- So sánh ≥ 5 phương án cùng protocol, **trên từng cutoff i = 1..7**.
- Đo chất lượng ML + NFR + calibration confidence/penalty.
- `doc/MODEL_SELECTION_REPORT.md` + ADR: model nào tốt nhất từng tiêu chí, model nào bị loại, trade-off.
- Giữ nguyên API `/api/predictions`; chỉ thay implementation nếu được chọn.

### 2.2 Không thuộc phạm vi

- Không xoá model cũ ngay.
- Không retrain real-time.
- Không cloud deployment.
- Không thêm framework frontend.
- Không upload model từ trình duyệt.
- Không thay nghiệp vụ **cooldown 60 giây** của student.
- Không GPU.

### 2.3 Nguyên tắc

1. **Đo trước, sửa sau.**
2. **Cùng protocol** cho mọi model: cùng split, seed, target grid.
3. **Không leakage**: encoder/imputer/scaler/KNN chỉ fit trên train fold.
4. **NFR là cổng cứng.**
5. **Không model nào thắng mọi tiêu chí** → scorecard + Pareto + ghi trade-off.
6. **Production tách khỏi lab.**

---

## 3. Yêu cầu & tiêu chí nghiệm thu

### 3.1 Model Lab

| ID | Yêu cầu | Ưu tiên |
|---|---|---|
| LAB-01 | Chỉ developer/admin; student nhận 403 | Must |
| LAB-02 | Nhập hồ sơ + điểm theo cutoff (blank cho phép) + target, validate | Must |
| LAB-03 | Predict trả GPA/probability/confidence/adjusted probability/neighbor count/latency/warnings | Must |
| LAB-04 | Chọn model từ registry | Must |
| LAB-05 | So sánh ≥ 2 model cùng input | Must |
| LAB-06 | Probability curve target 0.01 → 4.0 | Must |
| LAB-07 | Cutoff sweep i = 1..7 + confidence panel | Must |
| LAB-08 | Sweep 1 môn (0–4) hoặc target | Should |
| LAB-09 | Neighbor inspector (distance + GPA) | Should |
| LAB-10 | Export JSON/CSV | Should |
| LAB-11 | Preset: random từ dataset, min/max, at-risk, edge cases | Could |
| LAB-12 | Không ghi history, không ảnh hưởng cooldown 60 giây | Must |
| LAB-13 | Cảnh báo out-of-distribution + transcript thiếu | Should |
| LAB-14 | Hiển thị metadata: version, metrics, ngày train, feature version, calibration | Should |
| LAB-15 | Benchmark latency p50/p95/p99 + RAM | Could |

### 3.2 Model Selection

| ID | Yêu cầu | Ưu tiên |
|---|---|---|
| MS-01 | So sánh tối thiểu S1–S4 + H1–H3 (≥ 5 phương án), trên từng cutoff i = 1..7 | Must |
| MS-02 | GPA: MAE, RMSE, R² (mean ± std qua CV) theo cutoff | Must |
| MS-03 | Probability: Brier, LogLoss, ECE, AUC, reliability theo cutoff | Must |
| MS-04 | Consistency: corr(predicted_gpa, probability); monotonic theo target | Must |
| MS-05 | NFR: p95 < 100ms, RAM < 500MB, cold start < 3s, CPU only | Must |
| MS-06 | Model size, training time, dependency footprint | Should |
| MS-07 | Scorecard có trọng số + Pareto frontier | Must |
| MS-08 | Metrics/artifacts/report tái lập được | Must |
| MS-09 | ADR ghi quyết định + trade-off | Must |
| MS-10 | Không regression API contract | Must |
| MS-11 | Confidence đơn điệu không giảm; `P_display` có Brier/ECE không tệ hơn `P_raw` | Must |

---

## 4. Khung quyết định chọn model

### 4.1 Hard gates

| Gate | Ngưỡng | Cách đo |
|---|---|---|
| CPU-only | Không GPU | Docker CPU |
| Latency p95 | < 100 ms | 1.000 request tuần tự, bỏ 50 warm-up |
| RAM | < 500 MB | RSS sau load + sau 1.000 request |
| Cold start | < 3 s | Process mới đến model ready |
| API contract | Không đổi `/api/predictions` | Regression test |
| Khả dụng | Load + encode không lỗi | Smoke test |
| Không leakage | Chỉ dùng môn `≤ i`; không cho `i = 8` | Test tự động |

Fail gate → **research candidate**, không production (hoặc tối ưu thêm).

### 4.2 Scorecard (100 điểm)

**Ưu tiên đã chốt: GPA accuracy là tiêu chí quan trọng nhất.**

| Tiêu chí | Trọng số | Cách chấm 1–5 |
|---|---:|---|
| **GPA accuracy (MAE/RMSE/R², theo cutoff)** | **40%** | 5 nếu tốt nhất; giảm dần theo MAE |
| Probability quality (Brier/LogLoss/ECE, theo cutoff) | 20% | 5 nếu tốt nhất; 3 nếu tương đương |
| Confidence/penalty đúng đắn | 5% | 5 nếu đơn điệu + tương quan sai số; 5 nếu `P_display` không tệ hơn `P_raw` |
| Latency p95 | 15% | 5 nếu < 30 ms; 1 nếu > 100 ms |
| RAM + cold start + size | 10% | 5 nếu dư margin |
| Maintainability / portability | 10% | 5 nếu chỉ dùng sklearn/LGBM hiện có |

> Số thuật toán (1 hay 2) **không còn là tiêu chí chấm điểm**. Phương án 2 model không bị trừ điểm chỉ vì dùng 2 model; ngược lại phải chứng minh mang lại lợi ích GPA/probability đủ để biện minh cho độ phức tạp.

**Quy tắc:**
- Fail hard gate → loại production, vẫn giữ trong báo cáo.
- Vì GPA là ưu tiên số 1: nếu 2 model lệch MAE < 0.005 (rất nhỏ) → mới xét probability rồi mới tới đơn giản.
- Trình bày **Pareto** accuracy ↔ latency ↔ complexity.

### 4.3 Khi không model nào đạt mọi tiêu chí

Bảng bắt buộc trong report:

| Model | GPA tốt | Probability tốt | NFR | Số model | Kết luận |
|---|---|---|---|---|---|
| H1 | ✓ | ✓ | ✓ | 2 | Production nếu accuracy tốt nhất |
| S3 | ✗ | ✓ | ✓ | 1 | Loại vì GPA kém (negative control) |
| S2 | ~ | ✓ | ✓ | 1 | Nếu lệch GPA không đáng kể, chọn vì đơn giản |
| S1/S4 | ~ | ✗ | ✓ | 1 | Cân nhắc nếu probability leaf được cải thiện |
| H2/H3 | ~/✓ | ~ | ~/✗ | 2+ | Chỉ chọn nếu vượt GPA rõ ràng và đạt NFR |

Kết luận phải nêu rõ **đang tối ưu cho GPA accuracy** (ưu tiên đã chốt), và ghi trade-off nếu phải hy sinh GPA để đạt NFR.

---

## 5. Phương án model

> Theo quyết định mới: **"1 thuật toán" không còn là yêu cầu**. Thực nghiệm phải bao gồm cả **model đơn** và **model kết hợp/tuần tự/hybrid**. Mục tiêu là tìm phương án **GPA chính xác nhất** đạt NFR, không phải tối thiểu số thuật toán.

Phân nhóm để so sánh:

- **Nhóm ĐƠN (1 model):** một thuật toán vừa dự đoán GPA vừa cho xác suất.
- **Nhóm KẾT HỢP (2 model trở lên):** nhiều thuật toán phối hợp (tuần tự, kết hợp, hybrid).

### 5.1 Nhóm ĐƠN — 1 model

#### S1 — Regression-only (LightGBM)
- GPA: LightGBM Regressor.
- Probability: **cùng model** qua leaf distribution (gom `GPA` của train samples trong leaf) hoặc biến thể.
- Ưu: GPA sơ bộ tốt nhất (MAE ~0.10); 1 model.
- Nhược: probability leaf trên dataset cũ kém hơn KNN empirical (cần đo lại); leaf có thể chứa nhiều mẫu.

#### S2 — Random Forest-only
- GPA: RF Regressor (trung bình cây).
- Probability: leaf empirical distribution (gom mẫu train cùng leaf của từng cây → tỷ lệ ≥ target).
- Ưu: 1 model; probability leaf tốt trên dataset cũ; chỉ sklearn.
- Nhược: model lớn/latency cao hơn; cần precompute leaf→y.

#### S3 — KNN-only
- GPA: KNN Regression (uniform/distance).
- Probability: cùng tập neighbor, `% đạt target` (KNN empirical).
- Ưu: 1 model, cực đơn giản, cùng neighbor cho cả GPA và probability.
- Nhược: GPA kém (MAE ~0.19, R² ~0.71) → nhiều khả năng bị loại vì GPA là ưu tiên số 1.
- Vai trò: **negative control**.

#### S4 — HistGradientBoosting-only
- GPA: HistGB Regressor; probability: leaf distribution.
- Ưu: nhẹ, không cần LightGBM; GPA sơ bộ gần LGBM (MAE ~0.11).
- Nhược: probability cần kiểm chứng.
- Vai trò: challenger nhẹ.

### 5.2 Nhóm KẾT HỢP — 2 model / tuần tự / hybrid

#### H1 — Tuần tự: Regression → KNN (baseline hiện tại)
- GPA: LightGBM Regressor.
- Probability: KNN empirical trên các môn `≤ i` đã scale.
- Ưu: GPA tốt nhất sơ bộ; probability ổn; đã production.
- Nhược: 2 model; KNN nhạy scaling; probability thô ở cực trị (target > 3.48 luôn ~0).
- Vai trò: **baseline bắt buộc, fallback.**

#### H2 — Kết hợp: Regression + KNN Regression
- GPA: trung bình có trọng số của LightGBM và KNN Regression (hoặc stacking nhẹ).
- Probability: KNN empirical hoặc leaf.
- Ưu: có thể giảm MAE nếu KNN bổ trợ vùng cục bộ.
- Nhược: KNN-only yếu nên đóng góp hạn chế; cần tune trọng số trên validation.

#### H3 — Hybrid: RF + LGBM / HistGB
- GPA: ensemble (average/stacking) của RF + LGBM (hoặc + HistGB).
- Probability: leaf distribution của RF, hoặc KNN empirical.
- Ưu: có thể tăng accuracy (mục tiêu ưu tiên).
- Nhược: complexity, latency/RAM cao hơn, dễ fail NFR.
- Vai trò: challenger để xem có vượt baseline về GPA không.

### 5.3 Mapping vai trò

| ID | Nhóm | GPA | Probability | Vai trò |
|---|---|---|---|---|
| H1 | Kết hợp (tuần tự) | LGBM | KNN empirical | Baseline / fallback |
| S1 | Đơn | LGBM | LGBM leaf / augmented | Ứng viên GPA cao |
| S2 | Đơn | RF | RF leaf | Ứng viên cân bằng |
| S3 | Đơn | KNN Regression | KNN empirical | Negative control |
| S4 | Đơn | HistGB | HistGB leaf | Challenger nhẹ |
| H2 | Kết hợp | LGBM + KNN Reg | KNN empirical | Thử cải thiện GPA |
| H3 | Hybrid | RF + LGBM (ensemble) | RF leaf / KNN | Challenger GPA |

### 5.4 Thứ tự thử

1. **H1** — baseline (đã production).
2. **S1** — regression-only, xem probability leaf có đủ tốt không.
3. **S2** — RF-only, đối thủ cân bằng.
4. **H3** — hybrid, xem có vượt baseline về GPA.
5. **H2** — regression + KNN regression.
6. **S3** — negative control.
7. **S4** — challenger nhẹ (nếu thời gian).

Không chốt dựa trên 1 split; phải CV + benchmark. Vì GPA là ưu tiên, candidate có MAE thấp nhất và đạt hard gate sẽ được ưu tiên, kể cả khi dùng 2 model.

---

## 6. Thiết kế Model Lab

### 6.1 Vị trí & quyền

- **Trang riêng cho developer:** `GET /dev/model-lab` — không nằm trong Admin Panel sidebar.
- API: `/api/dev/model-lab/*`.
- Bảo vệ: yêu cầu role **ADMIN** (hệ thống chỉ có ADMIN/STUDENT) + env `ENABLE_MODEL_LAB`; middleware phải chặn `/dev` và `/api/dev` cho non-admin, router vẫn gọi `_require_admin` (defense-in-depth).
- Có thể tắt ở production demo bằng `ENABLE_MODEL_LAB=false`.

### 6.2 UI

```text
┌──────────────────────────────────────────────────────────────┐
│ Developer > Model Lab                                       │
├──────────────────────────────────────────────────────────────┤
│ [Model selector ▼] metadata: version, metrics, K, size, calibration│
├──────────────────────────────────────────────────────────────┤
│ Hồ sơ: Sex, BirthPlace, Academic Years                       │
│ Cutoff i: [1..7 ▼]  (mặc định 4)  m = 8 - i                  │
│ Target GPA [3.00]                                            │
│ [Predict] [Random student] [Reset] [At-risk preset]          │
├──────────────────────────────────────────────────────────────┤
│ Bảng điểm theo học kỳ (0–4 hoặc blank)                       │
│  HK1..HKi: ...   (ô của học kỳ > i bị disable)               │
│  GPA đến cutoff i: 2.85   Số môn đã nhập: 22/26              │
├──────────────────────────────────────────────────────────────┤
│ Result: Predicted GPA | P_raw | P_display | Confidence | ms  │
├──────────────────────────────────────────────────────────────┤
│ Confidence panel: i, m, confidence, P_raw, P_display, penalty│
├──────────────────────────────────────────────────────────────┤
│ Probability curve (target 0.01 → 4.0)                        │
├──────────────────────────────────────────────────────────────┤
│ Cutoff sweep: i = 1..7 (GPA/P/confidence/P_display)          │
├──────────────────────────────────────────────────────────────┤
│ Sensitivity: [chọn môn/target ▼] [from] [to] [step] [Run]    │
├──────────────────────────────────────────────────────────────┤
│ Compare: [x] H1 [x] S2 [x] S1 → bảng + delta                 │
├──────────────────────────────────────────────────────────────┤
│ Neighbor inspector: top K (distance, GPA)                    │
├──────────────────────────────────────────────────────────────┤
│ Feature vector + derived + warnings                          │
├──────────────────────────────────────────────────────────────┤
│ [Export JSON] [Export CSV]                                   │
└──────────────────────────────────────────────────────────────┘
```

Chi tiết:
- **Transcript grid** theo học kỳ; blank = chưa có điểm (imputer xử lý). Học kỳ `> i` bị disable/không dùng. Derived (`gpa_to_date`, `failed_count`, `missing_count`, `trend`, group means) tính tự động và hiển thị read-only.
- **Predict**: không ghi DB; trả latency.
- **Probability curve**: sweep target 0.01→4.0 step 0.05; render SVG/canvas thuần.
- **Cutoff sweep**: chạy i = 1..7, trả GPA/P_raw/P_display/confidence cho từng i.
- **Confidence panel**: hiển thị `i`, `m`, `confidence`, `P_raw`, `P_display`, `penalty(m)`.
- **Sensitivity**: sweep 1 môn (0→4 step 0.1) hoặc target; tối đa 200 điểm.
- **Compare**: cùng transcript+target qua nhiều model; bảng + delta so baseline.
- **Neighbor inspector**: chỉ model hỗ trợ KNN; không lộ toàn dataset.
- **Warnings**: feature ngoài min/max train; transcript thiếu nhiều; target > 3.48; `i` nhỏ (ít thông tin).
- **Presets**: random 1 dòng dataset; all-min; all-max; at-risk (điểm thấp); edge (target 0.01/4.0).

### 6.3 API contract

Theo `StandardResponse` hiện có.

#### `GET /api/dev/model-lab/models`
```json
{
  "success": true,
  "data": {
    "models": [
      {
        "model_id": "lgbm_knn_v2",
        "display_name": "LightGBM + KNN (baseline)",
        "algorithm": ["LightGBM", "KNN"],
        "status": "production",
        "created_at": "2026-12-05T10:00:00+07:00",
        "metrics": {"mae": 0.1034, "rmse": 0.1575, "r2": 0.9113},
        "metrics_probability": {"brier_avg": 0.07, "ece": 0.04},
        "nfr": {"p95_latency_ms": 12.4, "ram_mb": 120, "cold_start_s": 1.1},
        "artifact_size_mb": 1.7,
        "knn_k": 50,
        "feature_version": "v2_cutoff",
        "cutoffs_supported": [1,2,3,4,5,6,7],
        "calibration_version": "cal_v1"
      }
    ]
  }
}
```

#### `POST /api/dev/model-lab/predict`
```json
{
  "model_id": "lgbm_knn_v2",
  "profile": {"sex": 0, "birth_place": "Ha Noi", "academic_years": 4},
  "transcript": {
    "FE_TM_1": 2.0, "GE_NDSE_1": 3.0, "FE_DG_1": 1.0,
    "GE_GC_1": 2.0, "FL_E1_1": 2.5, "GE_AM1_1": 2.0, "GE_P1_1": 2.0
  },
  "cutoff": 4,
  "target_gpa": 3.0,
  "include_neighbors": true
}
```
> `transcript` là map `course_code -> grade` (0–4); thiếu khóa = chưa có điểm. `cutoff` optional; nếu bỏ qua, suy ra từ transcript hoặc mặc định 4. Môn của học kỳ `> cutoff` bị bỏ qua.

Response:
```json
{
  "success": true,
  "data": {
    "model_id": "lgbm_knn_v2",
    "predicted_gpa": 2.71,
    "target_gpa": 3.0,
    "success_probability": 18.0,
    "confidence": 64.0,
    "adjusted_probability": 12.0,
    "semesters_completed": 4,
    "missing_semesters": 4,
    "penalty": 6.0,
    "similar_student_count": 50,
    "latency_ms": 7.9,
    "neighbors": [{"distance": 0.31, "gpa": 2.8}],
    "feature_vector": [2.0, 3.0, 1.0, 2.0, 2.5, 2.0, 2.0, "..."],
    "derived": {"gpa_to_date": 2.21, "failed_count": 1, "missing_count": 19, "trend": null},
    "warnings": ["Transcript thiếu 19/26 môn HK1–4", "Cutoff i=4: còn 4 học kỳ chưa có dữ liệu"]
  }
}
```

#### `POST /api/dev/model-lab/sweep`
```json
{
  "model_id": "lgbm_knn_v2",
  "profile": {"sex": 0, "birth_place": "Ha Noi", "academic_years": 4},
  "transcript": {"FE_TM_1": 2.0},
  "cutoff": 4,
  "sweep": {"feature": "target_gpa", "from": 0.01, "to": 4.0, "step": 0.05}
}
```
- `feature`: `target_gpa` hoặc `course:<course_code>` hoặc derived numeric.
- Tối đa 200 điểm.

#### `POST /api/dev/model-lab/cutoff-sweep`
```json
{
  "model_id": "lgbm_knn_v2",
  "profile": {"sex": 0, "birth_place": "Ha Noi", "academic_years": 4},
  "transcript": {"FE_TM_1": 2.0, "GE_NDSE_1": 3.0, "FL_E1_1": 2.5},
  "target_gpa": 3.0,
  "cutoffs": [1, 2, 3, 4, 5, 6, 7]
}
```
- Trả cho từng cutoff: `predicted_gpa`, `P_raw`, `P_display`, `confidence`, `missing_semesters`, `penalty`.

#### `POST /api/dev/model-lab/compare`
```json
{
  "model_ids": ["lgbm_knn_v2", "rf_single_v2"],
  "profile": {"sex": 0, "birth_place": "Ha Noi", "academic_years": 4},
  "transcript": {"FE_TM_1": 2.0},
  "target_gpa": 3.0
}
```

#### `POST /api/dev/model-lab/benchmark`
```json
{"model_id": "rf_single_v2", "iterations": 1000}
```
Response: `latency_ms.p50/p95/p99`, `ram_mb`, `artifact_size_mb`.

> Cold start đo bằng CLI/process mới, không đo trong process đang chạy.

#### `GET /api/dev/model-lab/models/{model_id}`
Metadata chi tiết (không trả file artifact).

#### `GET /api/dev/model-lab/courses`
Trả course catalog HK1–4 để render grid (course_code, name, semester, group, is_prediction_feature).

#### `GET /api/dev/model-lab/presets`
Trả vài preset (random student, at-risk, edge cases) — dữ liệu đã ẩn danh, chỉ trả feature/GPA.

### 6.4 Kiến trúc module

```text
backend/
  ml/
    features.py                 # build feature vector từ transcript theo cutoff (v2)
    registry.py                 # đọc/ghi data/model_registry.json
    runtime.py                  # interface ModelRuntime (có cutoff)
    runtimes/
      lgbm_knn.py               # H1
      knn_only.py               # S3
      rf_single.py              # S2
      lgbm_single.py            # S1
      histgb_single.py          # S4
      ensemble.py               # H2/H3 (optional)
    metrics.py                  # MAE/RMSE/R2/Brier/LogLoss/ECE/AUC
    evaluation.py               # CV + probability + per-cutoff
    calibration.py              # confidence(i), penalty(m)
    benchmark.py                # latency/RAM/cold-start
    experiments/
      run_experiment.py
      compare_models.py
  routers/
    model_lab.py
  schemas/
    model_lab.py
  services/
    model_lab_service.py
frontend/
  templates/dev/model_lab.html
  static/js/model_lab.js
  static/css/model_lab.css
```

Interface:
```python
class ModelRuntime(Protocol):
    model_id: str
    metadata: dict
    def predict(self, profile, transcript, target_gpa, cutoff: int) -> PredictionResult: ...
    def predict_curve(self, profile, transcript, target_grid, cutoff: int) -> list[CurvePoint]: ...
    def neighbors(self, profile, transcript, k, cutoff: int) -> list[Neighbor]: ...
```

`MLService` production load `PRODUCTION_MODEL_ID` từ registry; giữ method `predict(profile, transcript, target_gpa)` để router cũ không đổi hành vi ngoài; cutoff được suy ra/default bên trong.

### 6.5 Registry

`data/model_registry.json`:
```json
{
  "production_model_id": "lgbm_knn_v2",
  "models": [
    {
      "model_id": "lgbm_knn_v2",
      "display_name": "LightGBM + KNN (baseline)",
      "artifact": "data/models/lgbm_knn_v2/artifacts.pkl",
      "algorithm": ["LightGBM", "KNN"],
      "status": "production",
      "created_at": "2026-12-05T10:00:00+07:00",
      "dataset_hash": "sha256:...",
      "git_commit": "...",
      "feature_version": "v2_cutoff",
      "cutoffs_supported": [1,2,3,4,5,6,7],
      "calibration": {"confidence_by_cutoff": {"1": 41.0, "2": 63.0, "4": 82.0}, "penalty_by_m": {"1": 4.0, "2": 6.0}}}
      "metrics": {"mae": 0.1034, "rmse": 0.1575, "r2": 0.9113},
      "metrics_probability": {"brier_avg": 0.07, "logloss_avg": 0.3, "ece": 0.04},
      "nfr": {"p95_latency_ms": 12.4, "ram_mb": 120, "cold_start_s": 1.1},
      "artifact_size_mb": 1.7,
      "knn_k": 50,
      "training": {"split": "70/15/15", "seed": 42, "cv_folds": 5}
    }
  ]
}
```

Model Lab đọc registry; whitelist `model_id`; không nhận path.

### 6.6 An toàn & giới hạn
- Admin-only (middleware bảo vệ `/dev` + `/api/dev`, router check role).
- Whitelist `model_id`.
- Không upload model.
- Pydantic validate; sweep ≤ 200 điểm; iterations ≤ 5.000; cutoff ∈ [1, 7].
- Không ghi `PredictionHistory`.
- Không log transcript đầy đủ; log `model_id`, latency, target, cutoff.
- Cache runtime; LRU/unload khi nhiều model.
- Không expose dataset/artifact qua static.
- Presets trả dữ liệu đã ẩn danh, không trả `BirthPlace` thô nếu nhạy cảm.

### 6.7 Confidence & Information-Deficit (hướng B)

Ý tưởng: càng ít học kỳ dữ liệu (`i` nhỏ) → còn nhiều học kỳ thiếu (`m = n − i`, `n = 8`) → dự đoán càng kém tin cậy; phải phản ánh bằng confidence thấp và xác suất hiển thị thấp hơn xác suất thô.

Định nghĩa:
- `i ∈ [1, 7]`: cutoff (số học kỳ đã có dữ liệu).
- `m = 8 − i`: số học kỳ còn thiếu.
- `P_raw(i)`: xác suất đạt target đã calibrate tại cutoff i.
- `confidence(i)`: 0–100, suy từ validation, **đơn điệu không giảm** theo i.
- `penalty(m) ≥ 0`: mức trừ hao (điểm %).
- `P_display(i) = clip(P_raw(i) − penalty(m), 0, 100)`.

Cách tính (bắt buộc từ validation, không hard-code):
1. Với mỗi cutoff i, tính `MAE_i`, `R²_i` trên validation/test.
2. `confidence_raw(i) = clip(100 × R²_i, 0, 100)`; enforce đơn điệu (cumulative max hoặc isotonic).
3. `penalty(m)` chọn một trong hai:
   - **Cách 2 (cận dưới tin cậy, mặc định chính thức):** `penalty(m) = P_raw(i) − P_low(i)`, với `P_low(i)` là phân vị thấp (ví dụ 10%) từ phân bố residual/bootstrap. Khi đó `P_display` là cận dưới tin cậy.
   - **Cách 1 (trừ tuyến tính, chỉ tham khảo trong Model Lab):** `penalty(m) = k × m`; chỉ tính/hiển thị song song để so sánh, **không dùng cho production**.

Quy tắc hiển thị:
- Luôn hiển thị **cả** `P_raw`, `P_display`, `confidence`, kèm `i` và `m`.
- Nhãn rõ: "đã điều chỉnh do thiếu m học kỳ".
- `m ≥ 5` → cảnh báo "độ tin cậy thấp, chỉ tham khảo".
- `i = 1` → vẫn cho phép nhưng hiển thị **cảnh báo mạnh** (không chặn).

Giới hạn phải nêu trong báo cáo:
- GPA xấp xỉ trung bình điểm các môn (corr ~0.994) → `i` càng gần 8 càng giống "tính toán" hơn "dự báo"; giá trị cảnh báo sớm nằm ở `i = 2–4`.
- `penalty` phải được chứng minh bằng calibration trên holdout; không chọn để "trông đẹp".

---

## 7. Thiết kế thí nghiệm & đánh giá

### 7.1 Data protocol
- Canonical: `02_processed_dataset_harmonized_coded.xlsx`.
- **Per-cutoff:** với mỗi `i = 1..7`, mask môn của học kỳ `> i` thành missing.
- Split cố định: 70% train / 15% validation / 15% test, stratify theo bin GPA nếu cần.
- Hoặc 5-fold CV trên train+val; test giữ nguyên 1 lần.
- Fit imputer/scaler/encoder/KNN **chỉ trên train fold của từng cutoff**.
- Lưu `data/splits/split_v2.json` (seed + indices + danh sách cutoff).
- Production artifact refit trên toàn bộ 1.656 dòng sau khi chọn; metrics vẫn lấy từ holdout.
- **Calibration:** fit `confidence(i)` + `penalty(m)` trên validation; test chỉ dùng để báo cáo cuối.

### 7.2 Metrics
**GPA (theo từng cutoff i):** MAE, RMSE, R² (mean ± std); residual theo GPA bin, theo số môn đã nhập; range check [0, 3.5]; trung bình có trọng số qua cutoff.

**Probability** (target grid 2.0, 2.2, …, 3.4, theo từng cutoff):
- Brier, LogLoss, AUC, ECE + reliability.
- Mean predicted vs actual.
- Boundary: 2.0 (thấp) và 3.4 (cao).

**Confidence/penalty:**
- `confidence(i)` đơn điệu không giảm.
- Tương quan giữa `confidence(i)` và sai số thực tế (kỳ vọng âm: confidence cao → MAE thấp).
- `P_display` có Brier/ECE không tệ hơn `P_raw` quá ngưỡng cho phép.

**Consistency:**
- corr(predicted_gpa, probability) dương, cao.
- target tăng → probability không tăng.
- `P_display ≤ P_raw`; probability ∈ [0, 100].

**NFR (cấu hình hỗ trợ mọi cutoff):**
- Latency p50/p95/p99 trên 1.000 request.
- RAM RSS trước/sau load + sau 1.000 request.
- Cold start process mới.
- Artifact size, Docker image/startup.

### 7.3 Hyperparameter
| Model | Tham số |
|---|---|
| LGBM | giữ baseline; thử `n_estimators` 100/200/300, `num_leaves` 15/31/63 |
| KNN | K = 10/20/30/50/75/100/150; weights uniform/distance |
| RF | `n_estimators` 100/200/300/500; `max_depth` None/10/20; `min_samples_leaf` 1/2/5 |
| HistGB | default + `max_iter` 100/200 |
| Probability | leaf distribution; isotonic/Platt (chỉ fit validation) |

### 7.4 Quy trình
1. Freeze baseline: retrain artifact hiện tại trên feature v2 (mỗi cutoff), lưu `lgbm_knn_v2` + metrics.
2. Chạy `run_experiment.py` cho từng candidate × từng cutoff.
3. Xuất `metrics.json`, `predictions.csv`, `report.md`.
4. Fit calibration `confidence(i)` + `penalty(m)` trên validation.
5. Benchmark NFR (mọi cutoff).
6. Điền scorecard, vẽ Pareto.
7. Review, chốt production model.
8. Refit production artifact; cập nhật registry.
9. Viết `MODEL_SELECTION_REPORT.md` + ADR.

### 7.5 Artifact & báo cáo
```text
data/
  models/
    lgbm_knn_v2/artifacts.pkl
    rf_single_v2/artifacts.pkl
  experiments/
    2026-12-05_lgbm_knn_v2/
      metrics.json
      predictions.csv
      config.json
      report.md
  splits/split_v2.json
  model_registry.json
doc/
  MODEL_SELECTION_REPORT.md
  adr/0001-model-selection.md
```

---

## 8. Kế hoạch triển khai (phần Model Lab + Selection)

> Phần data audit, DB, SRS v2, UI transcript được mô tả ở `KE_HOACH_V2_SRS_VA_PROJECT.md`. Dưới đây là các phase liên quan trực tiếp Model Lab + Model Selection.

### Phase A — Baseline freeze & hygiene (0.5–1 ngày)
| Task | File | DoD |
|---|---|---|
| A.1 Chốt baseline v2, ghi metrics | `data/experiments/baseline_v2/` | Có metrics + hash |
| A.2 Metadata vào artifact | `backend/ml/train.py` | Có version/dataset_hash/metrics/K/feature_version |
| A.3 Registry | `backend/ml/registry.py`, `data/model_registry.json` | Đọc được |
| A.4 Dọn git DB/WAL | `.gitignore` | `git status` sạch runtime |
| A.5 pytest + cấu trúc test | `tests/`, `requirements-dev.txt` | `pytest` chạy |

### Phase B — Experiment harness (2 ngày)
| Task | File | DoD |
|---|---|---|
| B.1 Split cố định + loader per-cutoff | `backend/ml/evaluation.py` | Tái lập, mask môn > i |
| B.2 Metrics | `backend/ml/metrics.py` | Unit test |
| B.3 Benchmark NFR | `backend/ml/benchmark.py` | Latency/RAM/cold start |
| B.4 CLI experiment | `backend/ml/experiments/run_experiment.py` | metrics.json/report.md |
| B.5 Test chống leakage | `tests/test_evaluation.py` | Pass |
| B.6 Calibration confidence/penalty | `backend/ml/calibration.py` | Bảng `confidence(i)`, `penalty(m)` |

### Phase C — Implement & so sánh model (2–3 ngày)
| Task | File | DoD |
|---|---|---|
| C.1 Runtime interface | `backend/ml/runtime.py` | Interface có cutoff |
| C.2 H1 LGBM+KNN | `backend/ml/runtimes/lgbm_knn.py` | Tái lập baseline |
| C.3 S3 KNN-only | `backend/ml/runtimes/knn_only.py` | Metrics |
| C.4 S2 RF single | `backend/ml/runtimes/rf_single.py` | GPA + leaf prob |
| C.5 S1 LGBM single | `backend/ml/runtimes/lgbm_single.py` | ≥ 1 biến thể |
| C.6 S4 HistGB single | `backend/ml/runtimes/histgb_single.py` | Metrics |
| C.7 H2/H3 ensemble (optional) | `backend/ml/runtimes/ensemble.py` | Nếu kịp |
| C.8 CV + benchmark per-cutoff | `data/experiments/*` | Bảng so sánh i = 1..7 |
| C.9 Scorecard + Pareto | `doc/MODEL_SELECTION_REPORT.md` | Kết luận sơ bộ |

### Phase D — Chốt model & tích hợp production (1–2 ngày)
| Task | File | DoD |
|---|---|---|
| D.1 Review, chốt model | `doc/adr/0001-model-selection.md` | ADR duyệt |
| D.2 Refit production artifact | `backend/ml/train.py` | Artifact trong registry |
| D.3 `MLService` đọc registry | `backend/ml/ml_service.py` | API cũ không đổi |
| D.4 Feature flag fallback | `backend/config.py` | Quay lại model cũ được |
| D.5 Regression test prediction API | `tests/test_prediction_api.py` | Pass |

### Phase E — Model Lab backend (2 ngày)
| Task | File | DoD |
|---|---|---|
| E.1 Schema | `backend/schemas/model_lab.py` | Validate transcript/course/target/cutoff |
| E.2 Service load/cache runtime | `backend/services/model_lab_service.py` | Load theo model_id |
| E.3 Router predict/curve/sweep/cutoff-sweep/compare/benchmark | `backend/routers/model_lab.py` | API chạy |
| E.4 Page route + include + course/preset API | `backend/main.py` | `/dev/model-lab` mở được |
| E.5 Test auth + no history | `tests/test_model_lab_api.py` | 401/403/200 |

### Phase F — Model Lab frontend (2 ngày)
| Task | File | DoD |
|---|---|---|
| F.1 Template + nav | `frontend/templates/dev/model_lab.html` | Render |
| F.2 JS API + transcript grid + cutoff selector | `frontend/static/js/model_lab.js` | Predict được |
| F.3 Probability curve SVG | `frontend/static/js/model_lab.js` | Vẽ được |
| F.4 Compare + sweep + cutoff sweep chart | `frontend/static/js/model_lab.js` | Hoạt động |
| F.5 Confidence panel (i, m, P_raw, P_display, penalty) | `frontend/static/js/model_lab.js` | Hiển thị |
| F.6 CSS responsive | `frontend/static/css/model_lab.css` | Không vỡ layout |
| F.7 Export JSON/CSV | `frontend/static/js/model_lab.js` | Tải file |

### Phase G — Test, benchmark, tài liệu (1–2 ngày)
| Task | File | DoD |
|---|---|---|
| G.1 Unit test feature/probability/confidence | `tests/test_features.py`, `test_probability.py`, `test_confidence.py` | Pass |
| G.2 Integration test lab | `tests/test_model_lab_api.py` | Pass |
| G.3 NFR benchmark Docker | `doc/NFR_BENCHMARK.md` | Số liệu |
| G.4 Cập nhật SRS v2/SDD v2/README | `doc/*`, `README.md` | Đồng bộ |
| G.5 Hoàn thiện Model Selection Report | `doc/MODEL_SELECTION_REPORT.md` | Đủ bảng + kết luận |
| G.6 Demo checklist | `doc/DEMO_CHECKLIST.md` | Kịch bản demo |

**Tổng phần này:** ~9–12 ngày (nằm trong tổng 16–20 ngày của V2).

---

## 9. Test plan

### 9.1 Unit
| Test | Nội dung |
|---|---|
| `test_features.py` | Transcript → vector đúng thứ tự; môn `> i` missing; missing indicator; derived; loại outcome |
| `test_probability.py` | 0 neighbor → 50; all/none; monotonic theo target |
| `test_confidence.py` | `confidence(i)` đơn điệu; `P_display = clip(P_raw − penalty, 0, 100)`; chặn i = 8 |
| `test_metrics.py` | MAE/RMSE/R²/Brier/ECE |
| `test_registry.py` | Load; model_id lạ bị từ chối |
| `test_runtimes.py` | Mỗi runtime đúng schema; probability ∈ [0,100]; GPA ∈ [0,3.5]; cutoff hợp lệ |

### 9.2 Integration
| Test | Nội dung |
|---|---|
| `test_model_lab_auth.py` | 401/403/200 |
| `test_model_lab_no_history.py` | Predict lab không tạo History |
| `test_model_lab_whitelist.py` | model_id lạ → 404/400 |
| `test_model_lab_sweep_limit.py` | > 200 điểm → 422; cutoff ngoài 1..7 → 422 |
| `test_model_lab_transcript.py` | Course lạ / grade ngoài 0–4 → 422; môn > cutoff bị bỏ qua |
| `test_prediction_api_regression.py` | `/api/predictions` giữ contract + kết quả |
| `test_cooldown.py` | Dự đoán không giới hạn; cooldown 60s; Lab không ảnh hưởng cooldown |

### 9.3 Performance
- 1.000 request; p95 < 100ms; RSS < 500MB; cold start < 3s; host + Docker.

### 9.4 Manual UI
- [ ] Developer/admin truy cập `/dev/model-lab`; student → 403; URL trực tiếp cũng bị chặn.
- [ ] Nhập transcript theo học kỳ, blank được.
- [ ] Predict hợp lệ → kết quả.
- [ ] Target 0.01/4.0 không crash.
- [ ] Transcript thiếu nhiều → warning; i nhỏ → cảnh báo.
- [ ] Probability curve đúng.
- [ ] Cutoff sweep i = 1..7 hoạt động; confidence hiển thị đúng.
- [ ] Sweep môn/target hoạt động.
- [ ] Compare 2–3 model.
- [ ] Export JSON/CSV.
- [ ] Không tạo history.
- [ ] Responsive.

---

## 10. Rủi ro & giảm thiểu

| Rủi ro | Mức độ | Giảm thiểu |
|---|---|---|
| Leakage (dùng môn > i hoặc KNN fit toàn bộ) | Cao | Feature spec theo cutoff; fit train-only; test tự động; chặn i = 8 |
| Overfit kết luận vì 1 split | Cao | 5-fold CV, nhiều seed, mean ± std |
| Missing/zero semantics sai | Cao | Data audit; missing indicator |
| Confidence/penalty không có cơ sở | Trung bình | Fit từ validation; báo cáo ECE/Brier; test đơn điệu |
| Cutoff thấp quá kém | Trung bình | Vẫn cho phép `i = 1` nhưng cảnh báo mạnh; hiển thị rõ m |
| Model mới fail NFR | Trung bình | Hard gates; benchmark; fallback |
| RF lớn, cold start chậm | Trung bình | Giới hạn cây/sâu; precompute leaf; lazy load |
| Probability calibration ảo | Trung bình | ECE + reliability; calibration chỉ validation |
| Model Lab lộ dữ liệu | Trung bình | Admin-only (`/dev`); whitelist; no upload; preset ẩn danh |
| Regression production | Cao | Feature flag; giữ artifact cũ; regression test |
| Scope creep | Trung bình | MVP: predict + curve + compare; sweep/export sau |
| Docs lệch | Trung bình | SRS v2 + SDD v2 + ADR cùng PR |
| Dataset nhỏ 1.656 dòng | Trung bình | CV; CI; không overclaim |

---

## 11. Deliverables & DoD

### 11.1 Deliverables
**Code:**
- `backend/ml/features.py`, `registry.py`, `runtime.py`, `runtimes/*`
- `backend/ml/metrics.py`, `evaluation.py`, `benchmark.py`, `experiments/*`
- `backend/routers/model_lab.py`, `backend/schemas/model_lab.py`, `backend/services/model_lab_service.py`
- `frontend/templates/dev/model_lab.html`, `frontend/static/js/model_lab.js`, CSS
- `tests/*`
- `data/model_registry.json`, `data/models/*`, `data/experiments/*`, `data/splits/*`

**Tài liệu:**
- `doc/MODEL_SELECTION_REPORT.md`
- `doc/adr/0001-model-selection.md`
- `doc/NFR_BENCHMARK.md`
- Cập nhật `doc/DACN SRS v2.md`, `doc/DACN SDD v2.md`, `README.md`

### 11.2 DoD
- [ ] Model Lab chạy tại `/dev/model-lab`, chỉ admin/developer truy cập.
- [ ] Predict/curve/sweep/cutoff-sweep/compare/export hoạt động.
- [ ] Confidence panel + adjusted probability hiển thị đúng; i = 1..7.
- [ ] Không ghi history, không ảnh hưởng cooldown 60 giây của student.
- [ ] ≥ 5 phương án trên cùng protocol, đo trên từng cutoff.
- [ ] Bảng metrics GPA + probability + confidence + NFR.
- [ ] Scorecard + Pareto + kết luận từng tiêu chí.
- [ ] ADR quyết định + trade-off.
- [ ] Production dùng model đã chốt; API contract không đổi.
- [ ] NFR pass: p95 < 100ms, RAM < 500MB, cold start < 3s, CPU only.
- [ ] Test pass.
- [ ] Docs đồng bộ; README có hướng dẫn Model Lab + chạy experiment.
- [ ] Docker build/run.

---

## 12. Quyết định đã chốt & câu hỏi còn lại

### 12.1 Đã chốt

| # | Quyết định |
|---|---|
| 1 | "1 thuật toán" **không còn là yêu cầu**. Thực nghiệm gồm cả 1 model (regression-only / KNN-only / RF-only) và 2 model/kết hợp/tuần tự/hybrid. |
| 2 | **Ưu tiên GPA accuracy** (scorecard: GPA 40%). |
| 3 | Model Lab là **trang riêng cho developer** `/dev/model-lab` (không nằm trong Admin Panel), bảo vệ bằng role ADMIN + `ENABLE_MODEL_LAB`. |
| 4 | **Tạo database mới, bỏ dữ liệu cũ** (dữ liệu cũ khác format) — không viết migration giữ dữ liệu. |
| 5 | Đồng ý thêm dev dependencies `pytest`, `httpx`, `psutil`, `openpyxl`. |
| 6 | **Prediction point linh hoạt (hướng B):** cutoff `i` = số học kỳ đã có dữ liệu, `1 ≤ i ≤ 7`, mặc định `i = 4`; không cho `i = 8`. |
| 7 | **Confidence giảm khi thiếu thông tin:** `m = 8 − i`; hiển thị `confidence`, `P_raw`, `P_display = clip(P_raw − penalty(m), 0, 100)`; suy ra từ validation. |
| 8 | **Penalty mặc định = Cách 2** (cận dưới tin cậy); **Cách 1** (`k×m`) chỉ tính/hiển thị trong Model Lab để tham khảo. |
| 9 | **`i = 1` vẫn được phép** nhưng hiển thị cảnh báo mạnh (không chặn). |
| 10 | **Dự đoán không giới hạn số lần**, thay bằng **cooldown 60 giây** giữa hai lần liên tiếp. |
| 11 | **Model Lab là demo/academic**, không phải production-grade. |

### 12.2 Còn lại

Không còn câu hỏi chặn. Các mục từng mở đã được chốt ở mục 12.1 (penalty Cách 2, `i = 1` cảnh báo mạnh, Model Lab demo-only).

---

## 13. Phụ lục

### 13.1 Lệnh dự kiến
```bash
python -m scripts.audit_dataset          # data audit
python train_model.py                    # train baseline + candidates (per cutoff)
python -m backend.ml.experiments.run_experiment --config experiments/lgbm_knn_v2.json --cutoffs 1-7
python -m backend.ml.experiments.compare_models --models lgbm_knn_v2 rf_single_v2 knn_only_v2
python -m backend.ml.calibration --model lgbm_knn_v2   # confidence(i) + penalty(m)
python -m backend.ml.benchmark --model rf_single_v2 --iterations 1000
pytest -q
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### 13.2 Mapping yêu cầu mới → task
| Yêu cầu | Task/Phase |
|---|---|
| Trang web/console debug model | Phase E–F (LAB-01 → LAB-15) |
| Test nhiều giá trị | LAB-02, LAB-06, LAB-07, LAB-08, LAB-11 |
| So sánh model | Phase B–D (MS-01 → MS-11) |
| Confidence theo cutoff | Phase B.6, C.8, F.5, MS-11 |
| Chứng minh LGBM+KNN có tốt nhất? | Phase C, MS-01/MS-07/MS-09 |
| Thử 1 model: regression-only / RF-only / KNN-only | Phase C, runtime S1/S2/S3/S4 |
| Thử 2 model: tuần tự / kết hợp / hybrid | Phase C, runtime H1/H2/H3 |
| Đảm bảo NFR | Phase B.3, G.3, MS-05 |
| Ghi nhận model theo tiêu chí | `MODEL_SELECTION_REPORT.md` + ADR |

### 13.3 Ghi chú về SRS
- SRS v2 (`doc/DACN SRS v2.md`) mô tả dataset mới, feature theo cutoff, data model transcript, Model Lab, Model Selection, confidence/penalty.
- SRS cũ v1.1.3 và SPEC v1.3.2 mô tả dataset habits — **bị thay thế** bởi SRS v2.
- Tài liệu này không mặc định phải bỏ một model; nó thử nghiệm để tìm phương án tốt nhất và ghi trade-off.

---

*END OF PLAN v2.0*
