# SOFTWARE REQUIREMENTS SPECIFICATION (SRS) v2

## Target GPA Achievement Prediction System

## Document Information

| Item | Value |
|---|---|
| Project Name | Target GPA Achievement Prediction System |
| Vietnamese Name | Hệ thống dự đoán khả năng đạt GPA mục tiêu |
| Version | 2.0 |
| Document Type | Software Requirements Specification |
| Status | Draft — chờ review |
| Based On | SRS v1.1.3, Dataset mới (Mendeley V1), Kế hoạch V2 |
| Effective Date | 2026-12-05 |

---

# 0. Thay đổi so với SRS v1.1.3

| # | Nội dung v1.1.3 | Nội dung v2.0 | Lý do |
|---|---|---|---|
| C1 | Dataset synthetic 5.000 dòng với habits (Attendance, Study Hours, Sleep, Social) | Dataset thật 1.656 dòng về kết quả học tập chương trình ô tô | Dataset cũ bị loại bỏ |
| C2 | Hồ sơ sinh viên gồm 6 feature habits | Hồ sơ sinh viên gồm thông tin cá nhân + bảng điểm các môn học | Khớp dataset mới |
| C3 | Dự đoán GPA dựa trên habits + Previous CGPA | Dự đoán GPA tốt nghiệp dựa trên kết quả học tập tại cutoff `i` (1..7, mặc định 4) | Tránh leakage, phù hợp dữ liệu, phản ánh lượng thông tin |
| C4 | Không có mô hình debug | Có Model Lab là trang riêng cho developer | Yêu cầu mới |
| C5 | Không có so sánh model | Có Model Selection Report + registry | Yêu cầu mới |
| C6 | Không có quản lý môn học | Có Course Catalog + Course Result | Cần cho transcript |
| C7 | PredictionHistory không lưu model | Thêm model_id/model_version + cutoff/confidence | Truy vết kết quả |
| C8 | NFR chỉ performance | Bổ sung reproducibility, data provenance, model governance | Chất lượng nghiên cứu |
| C9 | Một xác suất duy nhất | Tách `P_raw`, `P_display`, `confidence`; trừ hao theo số học kỳ thiếu | Phản ánh độ tin cậy |

---

# 1. Introduction

## 1.1 Purpose

Tài liệu này mô tả yêu cầu chức năng và phi chức năng của phiên bản 2.0 hệ thống dự đoán khả năng đạt GPA mục tiêu.

Phiên bản 2.0 thay thế dataset cũ bằng dataset thực tế đã được ẩn danh về kết quả học tập của sinh viên chương trình Kỹ thuật Ô tô tại một trường đại học định hướng ứng dụng tại Việt Nam. Do dataset mới không còn các biến thói quen (chuyên cần, giờ học, giờ ngủ, giờ xã hội) và không có trường "Major" hay "Previous CGPA", hệ thống phải được điều chỉnh cả về dữ liệu, giao diện, API và pipeline ML.

Mục đích của hệ thống v2:

- Dự đoán GPA tốt nghiệp dự kiến dựa trên kết quả học tập các học kỳ đầu.
- Ước lượng xác suất đạt GPA mục tiêu do sinh viên nhập.
- **Hiển thị độ tin cậy** và xác suất điều chỉnh theo số học kỳ còn thiếu thông tin.
- Hỗ trợ sinh viên và cố vấn học tập phát hiện sớm nguy cơ không đạt mục tiêu.
- Cung cấp công cụ debug/model lab riêng cho developer để kiểm thử model với nhiều bộ giá trị.
- Ghi nhận bằng chứng thực nghiệm để chọn model phù hợp với NFR.

## 1.2 Scope

Hệ thống v2 cho phép:

- Quản lý tài khoản người dùng.
- Quản lý hồ sơ sinh viên và bảng điểm môn học.
- Dự đoán GPA tốt nghiệp dự kiến.
- Ước lượng xác suất đạt GPA mục tiêu.
- Hiển thị confidence và xác suất điều chỉnh theo cutoff.
- Xem kết quả và lịch sử dự đoán trong ngày.
- Quản trị danh mục môn học.
- Developer debug/test model qua trang Model Lab riêng.
- So sánh và chọn model dựa trên bộ tiêu chí thống nhất.

## 1.3 Intended Audience

- Nhóm phát triển.
- Giảng viên hướng dẫn.
- Người kiểm thử.
- Người đánh giá đồ án.
- Cố vấn học tập (nếu triển khai thử).

## 1.4 References

- SRS v1.1.3.
- SPEC v1.3.2.
- SDD v1.0.
- Dataset: Nguyen, T.H.H., Ngo, T.D., Hoang, D.K., Dang, T.H., & Nguyen, T.K.S. (2026). *Dataset on determinants of cumulative academic performance and academic status in higher education* [Data set]. Mendeley Data, V1.
- `TrainingData/Dataset on determinants of cumulative academic per/repository/README.txt`.
- `03_course_dictionary.xlsx`.
- Kế hoạch V2: `doc/KE_HOACH_V2_SRS_VA_PROJECT.md`.
- Model Selection Report: `doc/MODEL_SELECTION_REPORT.md` (sẽ tạo).

---

# 2. Overall Description

## 2.1 Product Perspective

Hệ thống là ứng dụng web gồm:

- Frontend (Jinja2 + Vanilla JS).
- Backend API (FastAPI).
- ML Prediction Service (regression + similarity/probability).
- SQLite database.
- Model artifacts + Model Registry.

```mermaid
flowchart TB
    FE[Frontend]
    BE[FastAPI Backend]
    ML[ML Service]
    DB[(SQLite)]
    MR[Model Registry + Artifacts]

    FE --> BE
    BE --> ML
    ML --> MR
    BE --> DB
```

## 2.2 Dataset mới

### 2.2.1 Nguồn dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Tên dataset | Dataset on determinants of cumulative academic performance and academic status in higher education |
| Phiên bản | V1 |
| Nguồn | Mendeley Data |
| Số bản ghi | 1.656 sinh viên |
| Số biến | 56 theo README; file Excel có 57 cột (cần chốt trong data audit) |
| Chương trình | Kỹ thuật Ô tô, trường đại học định hướng ứng dụng tại Việt Nam |
| Loại dữ liệu | Longitudinal academic administrative data, đã ẩn danh |
| Target | `GPA` — GPA tốt nghiệp cuối khoá |
| Phạm vi GPA | 0.0 – 3.48 (thực tế; max 3.4808); quy ước 0 – 4.0 |
| Missing | Nhiều môn có missing do khác chương trình/cohort; cần data audit |
| PII | Không có; dữ liệu đã ẩn danh |

### 2.2.2 Các file dữ liệu

| File | Vai trò |
|---|---|
| `01_processed_dataset_labeled.xlsx` | Bản labeled, dùng để đọc/kiểm tra/ánh xạ tên môn |
| `02_processed_dataset_harmonized_coded.xlsx` | Bản coded, dùng cho ML pipeline |
| `03_course_dictionary.xlsx` | Từ điển viết tắt nhóm môn và mô tả |
| `supplementary_outputs/*` | Hình SmartPLS tham khảo, không dùng cho model |

### 2.2.3 Cột dữ liệu

- **Định danh/demographic:** `BirthPlace`, `Sex`, `Academic Years`.
- **Kết quả môn học:** 50 môn, mã hoá theo nhóm và học kỳ, ví dụ `FE_TM_1`, `GE_AM1_1`, `FL_E1_1`, `SM_AET_4`.
- **Target:** `GPA`.
- **Outcome/leakage:** `ScholarshipRecipientsCount`, `DisciplineForm`, `DisciplineTypeName`.
- **Không dùng làm feature:** `GPA` (target), các outcome trên, `Academic Years` (hằng số 4), `Sex` (gần như hằng số: 1.652 nam / 4 nữ).

### 2.2.4 Feature set dự kiến cho production

**Nguyên tắc:** chỉ dùng kết quả học tập của các học kỳ **đã hoàn thành `≤ i`** (mặc định `i = 4`) để dự đoán GPA tốt nghiệp. Không dùng học kỳ chưa hoàn thành (`> i`), Capstone, Internship hoặc các biến outcome vì sẽ gây leakage. Danh sách 26 môn HK1–4 dưới đây là **mốc mặc định**; khi `i > 4`, bổ sung môn HK5..i tương ứng.

**Học kỳ 1 (7 môn):**

| Mã | Tên môn |
|---|---|
| FE_TM_1 | Theoretical Mechanics |
| GE_NDSE_1 | National Defense and Security Education |
| FE_DG_1 | Descriptive Geometry |
| GE_GC_1 | General Chemistry |
| FL_E1_1 | English 1 |
| GE_AM1_1 | Advanced Mathematics 1 (Calculus I) |
| GE_P1_1 | Physics 1 |

**Học kỳ 2 (8 môn):**

| Mã | Tên môn |
|---|---|
| FE_TMach_2 | Theory of Machines |
| SM_AEE_2 | Automotive Electrical and Electronics |
| FE_ET_2 | Engineering Thermodynamics |
| FE_SM_2 | Strength of Materials |
| FL_E2_2 | English 2 |
| GE_AM2_2 | Advanced Mathematics 2 (Calculus II) |
| FE_MS_2 | Materials Science |
| FE_ED_2 | Engineering Drawing |

**Học kỳ 3 (5 môn):**

| Mã | Tên môn |
|---|---|
| FE_MC_3 | Mechatronics |
| FE_PMM_3 | Principles of Machinery & Machine Elements |
| FE_H_3 | Hydraulics |
| GE_BI_3 | Basic Informatics |
| FL_E3_3 | English 3 |

**Học kỳ 4 (6 môn):**

| Mã | Tên môn |
|---|---|
| GE_GP_4 | General Politics |
| SM_AC_4 | Automotive Construction |
| SK_CS_4 | Communication Skills |
| FE_ME_4 | Measurement Engineering |
| SM_AET_4 | Automotive Engine Theory |
| FL_E4_4 | English 4 |

**Tổng mốc mặc định:** 26 môn học kỳ 1–4 (`i = 4`).

**Feature bổ sung (derived, khuyến khích):**

- `gpa_to_date`: trung bình các môn đã có điểm trong HK1..i.
- `failed_count`: số môn có điểm < 1.0 trong HK1..i.
- `missing_count`: số môn chưa có điểm trong HK1..i.
- `trend`: trung bình học kỳ gần nhất − trung bình HK1 (nếu có).
- Nhóm môn trung bình: GE, FL, FE, SM, SK.
- `cutoff_i`, `missing_semesters m`: đặc trưng phản ánh lượng thông tin.

**Feature loại trừ:**

- `GPA` (target).
- Tất cả môn của học kỳ `> i` (chưa hoàn thành).
- `ScholarshipRecipientsCount`, `DisciplineForm`, `DisciplineTypeName`.
- `Academic Years` (hằng số).
- `Sex` khỏi feature set chính (mất cân bằng nghiêm trọng); vẫn hiển thị trong hồ sơ.
- `BirthPlace` chỉ dùng nếu qua kiểm định; 28 giá trị → nhóm tỉnh + `Other` để giảm chiều.

### 2.2.5 Kết quả khảo sát sơ bộ trên dataset mới

Chạy 1 split 80/20 tại **cutoff `i = 4`**, target `GPA`, feature HK1–4 + Sex (chưa CV, chưa benchmark NFR, chưa chạy per-cutoff):

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| LightGBM 300 cây | **0.1034** | **0.1575** | **0.9113** |
| HistGradientBoosting | 0.1133 | 0.1656 | 0.9019 |
| RandomForest 300 cây | 0.1219 | 0.1729 | 0.8932 |
| KNN Regression k=50 (distance) | 0.1897 | 0.2855 | 0.7084 |

**Probability layer (KNN empirical, HK1–4):**

| Target GPA | Brier | AUC | Mean predicted | Actual rate |
|---:|---:|---:|---:|---:|
| 2.0 | 0.0661 | 0.9096 | 0.905 | 0.898 |
| 2.3 | 0.1114 | 0.9408 | 0.778 | 0.735 |
| 2.5 | 0.1118 | 0.9614 | 0.534 | 0.497 |
| 2.8 | 0.0687 | 0.9697 | 0.150 | 0.166 |
| 3.0 | 0.0374 | 0.9807 | 0.045 | 0.057 |
| 3.2 | 0.0080 | 0.9858 | 0.012 | 0.009 |

**Kết luận sơ bộ:**

- HK1–4 đủ tín hiệu để dự đoán GPA tốt nghiệp (R² ~0.91).
- HK1–2 yếu hơn (R² ~0.82); đây là minh chứng định lượng cho việc thiếu thông tin → confidence thấp hơn và cần trừ hao xác suất (`penalty(m)`).
- Dùng toàn bộ 50 môn cho R² ~0.94 nhưng **không hợp lệ** vì dùng điểm các môn HK5–8/Capstone — là một phần của GPA cuối khoá.
- Demographics một mình gần như không có tín hiệu (R² ~0).
- Cần CV + benchmark per-cutoff trước khi chốt model.

## 2.3 Product Functions

### Student

- Đăng nhập.
- Xem hồ sơ cá nhân + bảng điểm.
- Xem GPA tích luỹ đến học kỳ hiện tại.
- Thực hiện dự đoán GPA tốt nghiệp + xác suất đạt mục tiêu.
- Xem kết quả dự đoán.
- Xem lịch sử dự đoán trong ngày.
- Đăng xuất.

### Admin

- Đăng nhập.
- Tạo tài khoản.
- Quản lý tài khoản.
- Quản lý hồ sơ sinh viên.
- Nhập/cập nhật bảng điểm môn học.
- Quản lý danh mục môn học.
- Khóa/mở khóa tài khoản.
- Sử dụng Model Lab để debug/test model.
- Xem metadata/model registry.
- Đăng xuất.

## 2.4 User Classes

| Tên | Mô tả | Quyền |
|---|---|---|
| Student | Người sử dụng chính | View Profile<br>View Transcript<br>Predict GPA Achievement<br>View Prediction History |
| Admin | Quản trị hệ thống | User Management<br>Student Profile & Transcript Management<br>Course Catalog<br>Model Lab |

## 2.5 Operating Environment

| Name | Environment |
|---|---|
| Backend | Python, FastAPI |
| Machine Learning | LightGBM, scikit-learn |
| Database | SQLite |
| Deployment | Docker, Docker Compose |
| Runtime | CPU only |

## 2.6 Constraints

- Không sử dụng GPU.
- Chỉ hỗ trợ Web Application.
- Sinh viên được dự đoán **không giới hạn số lần**, nhưng phải **chờ 1 phút (cooldown)** giữa hai lần dự đoán liên tiếp.
- Sinh viên không được tự đăng ký tài khoản.
- Sinh viên không được sửa hồ sơ/bảng điểm.
- Dataset là cố định; không gọi API dữ liệu ngoài.
- Prediction hỗ trợ **cutoff linh hoạt**: `i` = số học kỳ đã có dữ liệu (`1 ≤ i ≤ n−1`, với `n = 8`); mặc định `i = 4`. Chỉ dùng môn của học kỳ `≤ i`; không dùng học kỳ chưa học, Capstone, Internship hoặc outcome.
- Không cho phép `i = n = 8` khi dự đoán (vì khi đó đã biết toàn bộ điểm tạo nên GPA — leakage). `i = 1` vẫn được phép nhưng hiển thị **cảnh báo mạnh** do quá ít thông tin.
- Model Lab là trang riêng cho developer, **chỉ dùng cho demo/học thuật**, chỉ role Admin truy cập (qua `/dev/model-lab`).

## 2.7 Assumptions

- Dataset mới đã được chọn và thay thế hoàn toàn dataset cũ.
- Bảng điểm các học kỳ đã hoàn thành của sinh viên có thể được nhập bởi Admin (tối thiểu HK1).
- GPA trong dataset là GPA tốt nghiệp cuối khoá.
- Môn học được ánh xạ ổn định theo Course Catalog.
- Model đã được huấn luyện trước khi triển khai.

---

# 3. System Actors

| Actor | Name | Description | Permissions |
|---|---|---|---|
| A1 | Student | Người sử dụng chức năng dự đoán | Login, View Profile/Transcript, Submit Prediction, View Result, View History, Logout |
| A2 | Admin | Người quản trị hệ thống | Login, Create/Manage User, Manage Profile & Transcript, Manage Course Catalog, Use Model Lab, Lock/Unlock User, Logout |

---

# 4. Functional Requirements

| ID | Functional Requirement | Description | Input | Processing | Output |
|---|---|---|---|---|---|
| FR-01 | Login | Đăng nhập bằng tài khoản được cấp | Username, Password | Xác thực; kiểm tra trạng thái | Đăng nhập thành công hoặc lỗi |
| FR-02 | Logout | Đăng xuất | — | Xoá session | — |
| FR-03 | View Profile | Student xem hồ sơ + bảng điểm | — | Lấy profile + course results | Thông tin cá nhân, bảng điểm, GPA tích luỹ |
| FR-04 | Submit Prediction Request | Student gửi yêu cầu dự đoán | Target GPA | Validate; xác định cutoff `i`; load profile/transcript; build feature theo `i`; predict GPA; tìm similar; tính probability; tính confidence và xác suất điều chỉnh; lưu history | Prediction Result |
| FR-05 | View Prediction Result | Hiển thị kết quả | — | — | Predicted GPA, Target GPA, Success Probability, **Confidence**, **Adjusted Probability**, **Cutoff i / Missing Semesters m**, Similar Students, Model Version, Warning |
| FR-06 | View Prediction History | Xem lịch sử trong ngày | — | Lấy history hôm nay | Danh sách kết quả |
| FR-07 | Create User | Admin tạo tài khoản | Username, Password, Role | Validate; tạo user; tạo profile rỗng nếu STUDENT | User mới |
| FR-08 | View User List | Admin xem danh sách user | — | — | User List |
| FR-09 | Lock User | Admin khoá tài khoản | — | Cập nhật LOCKED | — |
| FR-10 | Unlock User | Admin mở khoá tài khoản | — | Cập nhật ACTIVE | — |
| FR-11 | Manage Student Profile | Admin xem/cập nhật hồ sơ | Thông tin cá nhân | Validate; lưu | Profile cập nhật |
| FR-12 | Manage Transcript | Admin nhập/cập nhật bảng điểm | Danh sách course_code + grade | Validate; upsert CourseResult | Transcript cập nhật |
| FR-13 | View Course Catalog | Admin xem danh mục môn | — | — | Danh sách môn theo học kỳ/nhóm |
| FR-14 | Model Lab | Admin debug/test model | Profile + target GPA + model_id | Load model; predict; sweep/compare | Kết quả chi tiết, latency, neighbors, curve |
| FR-15 | View Model Registry | Admin xem metadata model | — | Đọc registry | Model list + metrics + status |
| FR-16 | View Dataset/Model Provenance | Admin xem nguồn dữ liệu/phiên bản | — | — | Dataset hash, model version, feature version |
| FR-17 | Prediction Confidence & Cutoff | Hệ thống tính độ tin cậy theo cutoff | `i` (số HK đã có), n=8 | `m = n − i`; tra confidence và penalty từ validation; `P_display = clip(P_raw − penalty(m), 0, 100)` | Confidence 0–100, P_raw, P_display, cảnh báo thiếu thông tin |

---

# 5. Use Case Specifications

| Use Case | Actor | Pre-condition | Main Flow | Alternative Flow | Post-condition |
|---|---|---|---|---|---|
| UC-01 Login | Student, Admin | Tài khoản tồn tại | Nhập username/password → xác thực → tạo session → chuyển trang | Sai thông tin / tài khoản khoá → báo lỗi | Đăng nhập thành công |
| UC-02 Submit Prediction | Student | Đã đăng nhập; có transcript; đã hết cooldown 1 phút | Mở Prediction → nhập target → validate → xác định cutoff i → load transcript → build feature ≤ i → predict → tìm similar → tính probability → tính confidence + adjusted probability → lưu history → hiển thị | Trong thời gian cooldown → từ chối kèm thời gian còn lại; target sai → báo lỗi; transcript thiếu → báo lỗi/cảnh báo | Prediction History được tạo |
| UC-03 View Prediction Result | Student | Đã có kết quả | Hiển thị kết quả | — | — |
| UC-04 View Prediction History | Student | — | Lấy history hôm nay → hiển thị | — | — |
| UC-05 Manage Student Profile & Transcript | Admin | Đã đăng nhập | Chọn student → sửa thông tin → nhập bảng điểm → lưu | Dữ liệu sai → báo lỗi | Profile/Transcript cập nhật |
| UC-06 Create User | Admin | Đã đăng nhập | Nhập username/password/role → validate → tạo user → tạo profile rỗng | Username tồn tại → từ chối | User + profile rỗng |
| UC-07 View User List | Admin | — | Mở danh sách → hiển thị | — | — |
| UC-08 Lock User | Admin | — | Chọn user → Lock → cập nhật LOCKED | — | User LOCKED |
| UC-09 Unlock User | Admin | — | Chọn user → Unlock → cập nhật ACTIVE | — | User ACTIVE |
| UC-10 Use Model Lab | Admin/developer | Đã đăng nhập; model artifact tồn tại | Chọn model → nhập profile/transcript + cutoff + target → predict/sweep/cutoff-sweep/compare → xem kết quả | Model lỗi/không tồn tại → báo lỗi | Kết quả debug, không ghi history |

---

# 6. Business Rules

| Business Rule | Description |
|---|---|
| BR-01 | Sinh viên được dự đoán **không giới hạn số lần**, nhưng phải chờ **60 giây (cooldown)** kể từ lần dự đoán trước |
| BR-02 | Nếu còn trong thời gian cooldown, từ chối yêu cầu mới và trả về số giây còn lại |
| BR-03 | View Prediction History chỉ hiển thị kết quả của ngày hiện tại |
| BR-04 | Sinh viên không được tự đăng ký tài khoản |
| BR-05 | User có hai trạng thái: ACTIVE, LOCKED |
| BR-06 | Khi chuyển LOCKED, hiệu lực từ ngày tiếp theo; session hiện tại được dùng hết ngày (hoặc chặn ngay theo cấu hình) |
| BR-07 | Mọi tài khoản Student phải do Admin tạo |
| BR-08 | Student không được sửa Profile/Transcript |
| BR-09 | Admin là đối tượng duy nhất được sửa Profile/Transcript |
| BR-10 | Prediction chỉ dùng môn của các học kỳ đã hoàn thành `≤ i`; không dùng học kỳ chưa học, Capstone/Internship/outcome. |
| BR-11 | Mỗi PredictionHistory phải ghi model_id + model_version |
| BR-12 | Model Lab không ghi PredictionHistory, không ảnh hưởng cooldown của student |
| BR-13 | Chỉ model có trong registry và status hợp lệ mới được dùng cho production |
| BR-14 | Kết quả dự đoán phải hiển thị cutoff `i`, số học kỳ còn thiếu `m = n − i`, `confidence`, `P_raw` và `P_display`; không chỉ hiển thị một con số xác suất duy nhất. |
| BR-15 | Không cho dự đoán khi `i = n` (đủ 8 HK) vì trùng với target GPA (leakage). |
| BR-16 | `confidence` và `penalty(m)` phải lấy từ kết quả validation theo từng cutoff, không hard-code tuỳ ý. Mặc định dùng **Cách 2** (cận dưới tin cậy); **Cách 1** (`penalty = k × m`) chỉ hiển thị trong Model Lab/dev để tham khảo. |
| BR-17 | `i = 1` vẫn được phép dự đoán nhưng phải hiển thị **cảnh báo mạnh** vì quá ít thông tin (không chặn). |
| BR-18 | Model Lab chỉ phục vụ demo/học thuật, không phải thành phần production bắt buộc. |

---

# 7. Data Requirements

## 7.1 Role

| Field | Description |
|---|---|
| role_id | Định danh vai trò |
| role_name | ADMIN, STUDENT |

## 7.2 User

| Field | Description |
|---|---|
| user_id | Định danh người dùng |
| username | Tên đăng nhập |
| password_hash | Mật khẩu mã hoá |
| role_id | Vai trò |
| status | ACTIVE, LOCKED |
| created_at | Ngày tạo |
| updated_at | Ngày cập nhật |

## 7.3 StudentProfile

| Field | Description |
|---|---|
| profile_id | Định danh hồ sơ |
| user_id | Chủ sở hữu |
| student_code | Mã sinh viên |
| full_name | Họ tên |
| sex | 0/1 hoặc Male/Female |
| birth_place | Nơi sinh |
| academic_years | Số năm học (dataset: 4) |
| current_semester | Học kỳ hiện tại / cutoff `i` (1–8); có thể suy ra từ transcript hoặc Admin chọn |
| created_at | Ngày tạo |
| updated_at | Ngày cập nhật |

> Các trường habits cũ (`attendance_percentage`, `study_hours_per_day`, `sleep_hours_per_day`, `social_hours_per_week`, `previous_cgpa`) **bị loại bỏ**.

## 7.4 CourseCatalog

| Field | Description |
|---|---|
| course_code | Mã môn, ví dụ `FE_TM_1` |
| course_name | Tên môn |
| semester | Học kỳ 1–8 |
| group | GE, FL, FE, SM, SK, PI |
| is_prediction_feature | Có nằm trong feature hợp lệ (thuộc cutoff đang xét) không |
| description | Mô tả |

## 7.5 CourseResult

| Field | Description |
|---|---|
| result_id | Định danh |
| profile_id | FK StudentProfile |
| course_code | FK CourseCatalog |
| grade | Điểm 0–4 hoặc NULL nếu chưa có |
| created_at | Ngày tạo |
| updated_at | Ngày cập nhật |

**Ràng buộc:** unique `(profile_id, course_code)`.

## 7.6 PredictionHistory

| Field | Description |
|---|---|
| history_id | Định danh |
| user_id | Người thực hiện |
| target_gpa | GPA mục tiêu |
| predicted_gpa | GPA dự đoán |
| success_probability | Xác suất thô đã calibrate (`P_raw`) |
| adjusted_probability | Xác suất sau trừ hao `P_display` |
| confidence | Độ tin cậy 0–100 theo cutoff |
| semesters_completed | `i` — số học kỳ đã có dữ liệu |
| missing_semesters | `m = n − i` — số học kỳ còn thiếu |
| similar_student_count | Số sinh viên tương đồng |
| model_id | Model đã dùng |
| model_version | Phiên bản model |
| feature_version | Phiên bản feature set |
| prediction_date | Ngày dự đoán |
| created_at | Thời gian tạo |

## 7.7 ModelRegistry (file-based)

| Field | Description |
|---|---|
| model_id | Định danh model |
| display_name | Tên hiển thị |
| artifact_path | Đường dẫn artifact |
| algorithm | Danh sách thuật toán |
| status | production / challenger / rejected |
| metrics | MAE, RMSE, R², Brier, LogLoss, ECE |
| nfr | p95 latency, RAM, cold start, size |
| dataset_hash | Hash dataset |
| feature_version | Phiên bản feature |
| created_at | Ngày train |
| git_commit | Commit train |

## 7.8 Validation Rules

| Field | Rule |
|---|---|
| target_gpa | 0 < value ≤ 4.0; cảnh báo nếu > 3.48 |
| course grade | 0 ≤ value ≤ 4 hoặc NULL |
| sex | 0/1 |
| birth_place | ≤ 100 ký tự |
| academic_years | > 0; dataset hiện tại = 4 |
| student_code | unique, not empty |
| full_name | not empty |
| transcript completeness | Ít nhất 1 môn của HK1 để dự đoán; cảnh báo nếu thiếu môn trong cutoff |
| current_semester / cutoff i | 1 ≤ i ≤ 7 (n = 8); không cho i = 8 |
| confidence | 0–100; phải đơn điệu không giảm khi i tăng |
| adjusted_probability | 0–100; `P_display = clip(P_raw − penalty(m), 0, 100)` |

---

# 8. Non-Functional Requirements

| ID | Requirement | Description |
|---|---|---|
| NFR-01 | Performance | Response time p95 < 100 ms cho một prediction request |
| NFR-02 | Resource Usage | RAM < 500 MB |
| NFR-03 | Startup Time | Cold start < 3 giây |
| NFR-04 | CPU Only | Toàn bộ inference trên CPU |
| NFR-05 | Security | Password hash; session; RBAC; student không truy cập Admin/Model Lab (`/dev`) |
| NFR-06 | Maintainability | Kiến trúc module hoá; ML runtime có interface; registry tách biệt |
| NFR-07 | Portability | Triển khai bằng Docker |
| NFR-08 | Reproducibility | Seed cố định; dataset hash; model version; feature version; lưu metrics |
| NFR-09 | Data Privacy | Chỉ dùng dữ liệu ẩn danh; không hiển thị dữ liệu nhạy cảm |
| NFR-10 | Model Governance | Mọi model production phải có trong registry + Model Selection Report |
| NFR-11 | API Standard | RESTful, JSON |
| NFR-12 | Observability | Log model_id, latency, lỗi inference; không log toàn bộ transcript |

---

# 9. Machine Learning Requirements

## 9.1 Prediction Scenario

- **Input:** thông tin cá nhân cơ bản + điểm các môn của các học kỳ **đã hoàn thành** `≤ i`.
- **Output:** GPA tốt nghiệp dự kiến + xác suất đạt target + **confidence** + **xác suất điều chỉnh**.
- **Prediction point:** linh hoạt tại cutoff `i` = số học kỳ đã có dữ liệu (`1 ≤ i ≤ n−1`, `n = 8`); mặc định `i = 4`.
- **Thông tin còn thiếu:** `m = n − i`. Khi `m` càng lớn, confidence càng thấp và xác suất hiển thị càng bị trừ hao (mục 9.6).
- **Không dùng:** học kỳ chưa hoàn thành (`> i`), Capstone/Internship, Scholarship, Discipline (outcome).
- **Không cho** `i = n` (leakage: đã biết toàn bộ điểm tạo nên GPA).

## 9.2 Pipeline

```text
Dataset (coded)
   |
Data validation + schema check
   |
Cutoff construction: i = 1..n-1, m = n - i
   |
Feature engineering (courses <= i + missing indicators + derived)
   |
Train/Validation/Test split (fixed seed, shared across cutoffs)
   |
Model training per cutoff (or single model with i + missing indicators)
   |
Evaluation per cutoff (GPA + probability + confidence + NFR)
   |
Calibration: confidence(i), penalty(m) from validation
   |
Model selection + registry
   |
Artifact + metadata (per-cutoff models + calibration table)
```

## 9.3 Candidate Models

> "1 thuật toán" **không còn là yêu cầu**. Hệ thống so sánh cả model đơn và model kết hợp/tuần tự/hybrid; ưu tiên GPA accuracy. Mỗi candidate được đánh giá trên **cùng bộ cutoff**.

| ID | Nhóm | GPA layer | Probability layer | Vai trò |
|---|---|---|---|---|
| H1 | Kết hợp (tuần tự) | LightGBM Regressor | KNN empirical | Baseline / fallback |
| S1 | Đơn | LightGBM Regressor | Leaf distribution / target-augmented | Ứng viên GPA cao |
| S2 | Đơn | RF Regressor | RF leaf distribution | Ứng viên cân bằng |
| S3 | Đơn | KNN Regression | KNN empirical | Negative control |
| S4 | Đơn | HistGB Regressor | HistGB leaf | Challenger nhẹ |
| H2 | Kết hợp | LGBM + KNN Regression | KNN empirical | Thử cải thiện GPA |
| H3 | Hybrid | RF + LGBM ensemble | RF leaf / KNN | Challenger GPA |

## 9.4 Evaluation Criteria

**Ưu tiên:** GPA accuracy.

**GPA layer:** MAE, RMSE, R² (mean ± std qua CV) **cho từng cutoff i** và trung bình có trọng số.

**Probability layer:** Brier, LogLoss, ECE, AUC, reliability curve, monotonicity — **cho từng cutoff**.

**Confidence:** đơn điệu không giảm khi `i` tăng; tương quan với sai số thực tế (cutoff nhỏ → confidence thấp hơn).

**Adjusted probability:** `P_display` phải có Brier/ECE không tệ hơn `P_raw` sau khi trừ hao; nếu tệ hơn → dùng cận dưới tin cậy thay vì trừ.

**NFR:** p95 latency, RAM, cold start, model size (đo cho cấu hình production, gồm mọi cutoff được hỗ trợ).

**Consistency:** predicted GPA ↔ probability; probability giảm khi target tăng; `P_display ≤ P_raw` và `P_display ∈ [0, 100]`.

**Scorecard:** GPA accuracy 40%, probability 20%, confidence/penalty 5%, latency 15%, resource 10%, maintainability 10%. Số thuật toán không phải tiêu chí.

## 9.5 Model Lab Requirements

- Trang riêng cho developer `/dev/model-lab`; yêu cầu role ADMIN + `ENABLE_MODEL_LAB`.
- Chọn model từ registry.
- Nhập profile/transcript + chọn **cutoff i** + target.
- Predict, probability curve, sweep, compare, neighbor inspector.
- **Cutoff sweep:** chạy i = 1..7 để thấy predicted GPA, probability, confidence, adjusted probability thay đổi.
- **Confidence panel:** hiển thị `i`, `m`, `confidence`, `P_raw`, `P_display`, `penalty(m)`.
- Không ghi history.
- Export JSON/CSV.
- Hiển thị metadata + warning out-of-distribution.

## 9.6 Confidence & Information-Deficit Design

### 9.6.1 Định nghĩa

- `n = 8`: tổng số học kỳ của chương trình.
- `i ∈ [1, n−1]`: số học kỳ đã có dữ liệu (cutoff).
- `m = n − i`: số học kỳ còn thiếu thông tin.
- `P_raw(i)`: xác suất đạt target đã calibrate tại cutoff i.
- `confidence(i)` ∈ [0, 100]: độ tin cậy tại cutoff i.
- `penalty(m)` ≥ 0: mức trừ hao (điểm phần trăm) cho m học kỳ thiếu.
- `P_display(i) = clip(P_raw(i) − penalty(m), 0, 100)`.

### 9.6.2 Cách suy ra confidence và penalty (bắt buộc từ validation)

Với mỗi cutoff i, trên validation/test:
1. Tính `MAE_i`, `RMSE_i`, `R²_i` của GPA.
2. `confidence(i) = clip(100 × R²_i, 0, 100)`. Sau đó **enforce đơn điệu không giảm** theo i (cumulative max hoặc isotonic) để phản ánh "nhiều dữ liệu hơn không thể kém tin cậy hơn".
3. `penalty(m)` được fit từ đường cong sai số/độ tin cậy:
   - Cách 1 (bám sát ý tưởng `result − m′`): `penalty(m) = k × m`, với `k` chọn trên validation sao cho `P_display` tối thiểu hoá ECE và không làm Brier xấu hơn `P_raw` quá một ngưỡng (ví dụ +0.01).
   - Cách 2 (bảo thủ, an toàn hơn): `penalty(m) = P_raw(i) − P_low(i)`, trong đó `P_low(i)` là phân vị thấp (ví dụ 10%) của phân bố dự đoán từ residual/bootstrap. Khi đó `P_display` chính là **cận dưới tin cậy**.

Khuyến nghị: dùng Cách 2 làm mặc định (an toàn, có cơ sở thống kê), hiển thị thêm Cách 1 như "adjusted theo m′" nếu hội đồng muốn thấy trực tiếp công thức trừ.

### 9.6.3 Quy tắc hiển thị

- Luôn hiển thị **cả ba**: `P_raw`, `P_display`, `confidence`, kèm `i` và `m`.
- Không hiển thị `P_display` như thể là xác suất đã biết chắc; phải kèm nhãn "đã điều chỉnh do thiếu m học kỳ".
- Nếu `m` lớn (ví dụ ≥ 5) → cảnh báo "độ tin cậy thấp, chỉ nên tham khảo".
- Nếu `i < 2` → có thể từ chối hoặc cảnh báo mạnh (quá ít dữ liệu).

### 9.6.4 Giới hạn cần nêu trong báo cáo

- GPA trong dataset xấp xỉ trung bình điểm các môn (corr ~0.994). Vì vậy cutoff càng cao (i gần 8) dự đoán càng gần "tính toán" hơn là "dự báo"; giá trị cảnh báo sớm nằm ở cutoff thấp (i = 2–4).
- Không được choose `penalty(m)` chỉ để "trông đẹp"; phải chứng minh bằng calibration trên tập holdout.

---

# 10. API Requirements (tóm tắt)

## 10.1 Auth

- `POST /api/auth/login`
- `POST /api/auth/logout`

## 10.2 Profile

- `GET /api/profile/me` → profile + transcript + GPA tích luỹ.
- `GET /api/admin/profiles`
- `PUT /api/admin/profiles/{id}` → thông tin cá nhân.
- `PUT /api/admin/profiles/{id}/transcript` → upsert bảng điểm.
- `GET /api/admin/courses` → course catalog.

## 10.3 Prediction

- `POST /api/predictions` → `{target_gpa}`; cutoff `i` suy ra từ transcript/`current_semester`.
- Response có thêm `semesters_completed`, `missing_semesters`, `confidence`, `adjusted_probability`.
- `GET /api/predictions/today`.
- `GET /api/predictions/history`.

## 10.4 Model Lab (developer page)

- `GET /api/dev/model-lab/models`
- `GET /api/dev/model-lab/models/{id}`
- `POST /api/dev/model-lab/predict`
- `POST /api/dev/model-lab/sweep`
- `POST /api/dev/model-lab/cutoff-sweep`
- `POST /api/dev/model-lab/compare`
- `POST /api/dev/model-lab/benchmark`

## 10.5 Admin User

- `POST /api/admin/users`
- `GET /api/admin/users`
- `PUT /api/admin/users/{id}/lock`
- `PUT /api/admin/users/{id}/unlock`

---

# 11. UI Requirements (tóm tắt)

## 11.1 Student

- Dashboard: personal info, transcript summary, GPA tích luỹ, prediction form.
- History: bảng kết quả.
- Không hiển thị các trường habits cũ.

## 11.2 Admin

- Dashboard: thống kê user/profile/transcript completeness/model info.
- Users: danh sách, lock/unlock, create.
- Profiles: danh sách, setup/edit.
- Edit Profile: thông tin cá nhân + bảng điểm theo học kỳ (grid hoặc import CSV).
- Course Catalog: danh mục môn.
- Model Lab là **trang riêng cho developer** (`/dev/model-lab`), không nằm trong sidebar Admin.

## 11.3 Model Lab UI (trang developer)

- Model selector + metadata + calibration.
- Profile/transcript input + cutoff selector `i = 1..7`.
- Target GPA.
- Result cards (GPA, P_raw, P_display, confidence).
- Confidence panel (`i`, `m`, `penalty`).
- Probability curve.
- Cutoff sweep chart.
- Sensitivity chart.
- Compare table.
- Neighbor inspector.
- Export JSON/CSV.

---

# 12. Acceptance Criteria

- [ ] Dataset cũ bị loại bỏ khỏi code/config/README/artifacts.
- [ ] Dataset mới được dùng thống nhất trong training, evaluation, inference.
- [ ] SRS v2, SDD v2, README được cập nhật.
- [ ] DB schema có StudentProfile mới + CourseCatalog + CourseResult; không còn habits fields.
- [ ] DB được tạo mới; dữ liệu cũ bị bỏ (không migrate).
- [ ] Admin nhập được bảng điểm; student xem được transcript.
- [ ] Prediction API giữ contract `{target_gpa}`; kết quả có model version.
- [ ] Hỗ trợ cutoff i = 1..7; kết quả trả `i`, `m`, `confidence`, `P_raw`, `P_display`.
- [ ] Confidence đơn điệu không giảm khi i tăng; được suy ra từ validation.
- [ ] `P_display` được hiệu chỉnh bằng penalty(m) lấy từ validation và không làm calibration xấu đi.
- [ ] Model Lab (trang developer `/dev/model-lab`) hoạt động, chỉ admin truy cập, không ghi history.
- [ ] Model Lab có cutoff sweep i = 1..7 và confidence panel.
- [ ] Có cả model đơn và model kết hợp/tuần tự/hybrid được so sánh trên cùng protocol (≥ 5 phương án).
- [ ] Có Model Selection Report + ADR.
- [ ] NFR pass: p95 < 100ms, RAM < 500MB, cold start < 3s, CPU only.
- [ ] Test tự động pass.
- [ ] Docker build/run thành công.

---

# 13. Future Enhancements (Out of Scope)

- Real-time data integration.
- Cloud deployment.
- Mobile application.
- Student self-registration.
- Explainable AI nâng cao (SHAP UI).
- Tự động retrain theo lịch.
- Multi-model runtime auto-switch (chỉ so sánh offline trong V2).
- Historical analytics dashboard nâng cao.
- Dự đoán GPA theo từng học kỳ kế tiếp với mô hình chuyên biệt cho từng bước (V2 đã hỗ trợ cutoff 1..7 nhưng chưa tối ưu riêng từng bước).

---

# 14. Appendix — Data Quality Notes

Các điểm cần chốt trong Phase 0 (data audit):

1. **File canonical:** dùng `02_processed_dataset_harmonized_coded.xlsx` cho ML; `01_processed_dataset_labeled.xlsx` cho hiển thị/đối chiếu.
2. **Missing vs zero:** cần xác minh 0 trong coded file là điểm 0 hay "chưa học". Nếu 0 là missing, phải chuyển thành NULL + missing indicator.
3. **Số biến:** README ghi 56, file có 57 cột — cần ghi rõ.
4. **Trùng lặp:** có 1 dòng trùng hoàn toàn — cần quyết định giữ/loại.
5. **Sex imbalance:** 1.652 nam / 4 nữ — không dùng làm feature chính.
6. **BirthPlace (28 giá trị):** nhóm tỉnh + Other hoặc bỏ.
7. **GPA computation:** GPA ~ trung bình cộng điểm các môn (corr 0.994) — xác nhận công thức và credit weighting nếu có.
8. **Leakage:** không dùng môn HK5–8/Capstone/Internship/outcome.

---

*END OF SRS v2*
