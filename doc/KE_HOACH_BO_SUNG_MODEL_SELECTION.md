# KẾ HOẠCH BỔ SUNG BẰNG CHỨNG — CHỌN MODEL (V2)

**Dự án:** Target GPA Achievement Prediction System
**Phiên bản:** 1.1 (Phương án A đã duyệt)
**Ngày lập:** 2026-12-06
**Trạng thái:** Phương án A đã được duyệt và triển khai; P_display chưa đạt đủ ngưỡng, chưa promote model
**Tài liệu liên quan:**
- `doc/MODEL_SELECTION_REPORT.md` — report repeated CV, NFR, scorecard và giới hạn
- `doc/KE_HOACH_V2_MODEL_LAB.md` — kế hoạch Model Lab & Model Selection
- `doc/DACN SRS v2.md` — SRS v2
- Code: `backend/ml/model_selection_cv.py`, `backend/ml/nfr_benchmark.py`, `scripts/run_model_selection_v2_cv.py`
- Artifact: `data/experiments/model_selection_v2_cv/`

---

## 0. Tóm tắt điều hành

Report hiện tại (`MODEL_SELECTION_REPORT.md`) đã trả lời được câu hỏi **"7 phương án chạy ra sao trên một split"**, nhưng **chưa đủ để chốt model**. Report tự ghi rõ (dòng 12, 26, 69–70, 74):

- Chỉ là **một holdout split, seed 42** — không phải 5-fold CV hay multi-seed.
- **Chưa có** bootstrap CI, `mean ± std`, kiểm định ý nghĩa.
- **Chưa có** NFR theo từng candidate (RAM, cold start, latency, size, deployability).
- **Chưa có** bằng chứng reproducibility và khả năng xử lý nhiều request.
- **Chưa có** scorecard có trọng số, Pareto, ADR.
- Chưa validate `P_display` (xác suất đã trừ hao) theo từng cutoff/target.

Vì chênh lệch giữa các candidate rất nhỏ (ví dụ tại `i = 1..3`, H2 chỉ hơn H1 khoảng **0.004 MAE**), rất có thể đó là **nhiễu của split**, không phải khác biệt thật. Muốn kết luận đáng tin, phải đo **độ ổn định** qua nhiều seed/fold và đo **NFR + tái lập**.

Tài liệu này đề xuất **3 phương án** để lấp các khoảng trống đó. Với mục tiêu **học tập, không production, không nghiên cứu nghiêm ngặt**, khuyến nghị **Phương án A (Gọn)**; nếu muốn thuyết phục hơn thì **Phương án B (Cân bằng)**.

> **Đổi trọng tâm so với kế hoạch cũ:** thay vì lấy "GPA accuracy 40%" làm tiêu chí áp đảo, tài liệu này đề xuất **ưu tiên độ tin cậy/độ ổn định/calibration của model hơn là tối thiểu MAE của điểm GPA dự đoán**. GPA vẫn được đo, nhưng không còn là tiêu chí số 1 duy nhất.

---

## 1. Bối cảnh & mục tiêu

### 1.1 Bối cảnh
- Đây là **đồ án học tập**, không phải hệ thống production và không phải nghiên cứu nghiêm ngặt.
- Vấn đề trung tâm: **"Dùng regression rồi qua KNN có phải là model tốt nhất không?"**
- Cách giải quyết: thử nghiệm thêm nhiều model, **so sánh công bằng**, rồi **kết luận**.
- Kết luận cuối **có thể có nhiều model tốt theo các tiêu chí riêng** (ví dụ: model chính xác nhất, model calibration tốt nhất, model nhẹ/triển khai dễ nhất). Không cần ép về một "nhà vô địch" duy nhất.

### 1.2 Mục tiêu của kế hoạch này
1. Chỉ ra **chính xác** report còn thiếu gì và thiếu đó ảnh hưởng thế nào tới quyết định.
2. Định nghĩa lại **"model tốt"** theo hướng **tin cậy/ổn định** thay vì chỉ MAE GPA.
3. Đưa ra **các phương án** (A/B/C) với phạm vi, công sức, đầu ra rõ ràng để người đọc chọn.
4. Với phương án được chọn, có **kế hoạch thực hiện chi tiết** + **tiêu chí nghiệm thu**.
5. Nêu **cách ra quyết định** để kết luận cuối có cơ sở, không cảm tính.

### 1.3 Nguyên tắc
- **Đo trước, kết luận sau.** Không chọn model vì "nghe hợp lý".
- **So sánh công bằng:** cùng split/fold, cùng cutoff, cùng target grid, cùng cách fit (train-only).
- **Không overclaim:** dataset nhỏ (1.655 dòng sau khi bỏ trùng, 1 trường/1 ngành) → mọi kết luận phải kèm CI và giới hạn.
- **Đủ dùng cho học tập:** tránh biến đồ án thành nghiên cứu nặng; mỗi bước phải trả lời một câu hỏi cụ thể.

---

## 2. Đánh giá report hiện tại (gap analysis)

### 2.1 Những gì report đã có
- 7 candidate: H1, S1–S4, H2, H3.
- Chạy per-cutoff `i = 1..7`, train-only fit cho imputer/scaler/KNN.
- Có MAE theo cutoff, Brier theo cutoff, bảng summary (MAE/RMSE/R²/Brier/LogLoss/ECE/AUC).
- Có `metrics.json`, `predictions.csv`.

### 2.2 Những gì còn thiếu và ảnh hưởng

| # | Hạng mục | Report hiện có | Còn thiếu | Ảnh hưởng tới quyết định |
|---|---|---|---|---|
| G1 | Số seed / split | 1 seed (42), 1 split 70/15/15 | Nhiều seed, repeated K-fold | Không biết chênh lệch nhỏ (0.004) là thật hay nhiễu |
| G2 | Độ bất định | Không | `mean ± std`, bootstrap 95% CI | Không xếp hạng được "hơn kém có ý nghĩa" |
| G3 | Kiểm định ý nghĩa | Không | Wilcoxon / paired t-test qua fold | Dễ kết luận sai khi model gần nhau |
| G4 | Probability | 3 kiểu: KNN empirical, RF leaf, residual-normal | Chưa so đủ họ calibration (isotonic/Platt), chưa validate per target | Chưa biết phương án xác suất nào đáng tin nhất |
| G5 | Calibration `P_display` | Mô tả "residual-derived penalty" | Chưa chứng minh Brier/ECE không tệ hơn `P_raw` theo cutoff/target | Không biết phần "trừ hao" có thực sự cải thiện độ tin cậy |
| G6 | Confidence | Nói "monotonic" | Chưa đo tương quan `confidence(i)` ↔ sai số thực tế | Chưa chứng minh confidence phản ánh đúng độ tin cậy |
| G7 | NFR latency | Chỉ có `fit_time` | p50/p95/p99, cold start, load time | Không so được chi phí vận hành |
| G8 | NFR RAM | Không | RSS trước/sau load/sau 1.000 request | Không biết model nào nhẹ |
| G9 | Size / deployability | Không | Artifact size, số file, phụ thuộc, Docker build/start | Không đánh giá được khả năng triển khai |
| G10 | Reproducibility | Không | Seed cố định, hash dataset/artifact, rerun-diff | Không biết kết quả có tái lập được |
| G11 | Nhiều request | Không | Throughput + latency dưới concurrency (20/50/100) | Không biết model chịu tải ra sao |
| G12 | Scorecard / Pareto | Không | Bảng điểm có trọng số, Pareto, ADR | Không có cơ sở chọn cuối |
| G13 | Hyperparameter | Giữ baseline | Chưa benchmark HP tối thiểu | Có thể model yếu do thiếu tinh chỉnh |

### 2.3 Nhận định nhanh từ số liệu report
- **H1/S1 trùng GPA** vì cùng regressor LightGBM → khác nhau chỉ ở lớp xác suất.
- **S2/H3** có Brier/LogLoss/ECE tốt nhất ở split này, nhưng **MAE GPA cao hơn** H1 (0.1464 vs 0.1312).
- **S3 (KNN-only)** kém nhất rõ rệt về GPA (MAE 0.1921) → đóng vai trò **negative control**.
- Chênh lệch giữa các candidate top thường **rất nhỏ** → **phải có CI** mới kết luận được.

---

## 3. Định nghĩa "model tốt" theo hướng tin cậy

Thay vì chỉ "MAE thấp nhất", ta đánh giá model theo các trục sau.

### 3.1 Độ ổn định (stability)
- Kết quả có **lặp lại** qua nhiều seed và nhiều fold không?
- Đo: `mean ± std` của MAE/RMSE/R²/Brier/ECE qua các fold/seed; **thứ hạng** của model có đổi khi đổi seed không.
- Ý nghĩa: model tốt phải **ổn định**, không phải ăn may một split.

### 3.2 Khả năng tổng quát hóa (generalization)
- Khoảng cách train vs validation/test (overfitting).
- Đo: learning curve (nếu chọn B), gap train–test.
- Ý nghĩa: model không được "học thuộc" 1.655 dòng.

### 3.3 Calibration / độ tin cậy xác suất
- Xác suất dự đoán có khớp tần suất thực tế không?
- Đo: Brier, LogLoss, ECE, reliability curve (predicted vs observed), theo cutoff và target.
- Ý nghĩa: người dùng tin vào con số xác suất; đây là **trục quan trọng ngang GPA**.

### 3.4 Confidence / penalty đúng đắn
- `confidence(i)` đơn điệu không giảm khi `i` tăng.
- `confidence(i)` **tương quan âm** với sai số thực tế (confidence cao → MAE thấp).
- `P_display = clip(P_raw − penalty(m), 0, 100)` không làm Brier/ECE **tệ hơn** `P_raw` quá ngưỡng cho phép.

### 3.5 Reproducibility
- Cùng seed + cùng môi trường → **cùng kết quả** (rerun-diff = 0).
- Lưu hash dataset + artifact; ghi phiên bản Python/sklearn/lightgbm.

### 3.6 NFR
- Latency p50/p95/p99; cold start; RAM RSS; artifact size; model load time.
- Deployability: số file, phụ thuộc, có tích hợp được `ml_service`/registry không.

### 3.7 Khả năng xử lý nhiều request (throughput/concurrency)
- Throughput (req/s) và latency dưới tải đồng thời (20/50/100 request song song).
- Ý nghĩa: model nhẹ nhưng chậm dưới tải thì không "tốt" cho demo.

### 3.8 Đơn giản / bảo trì
- Ít model hơn, ít thư viện hơn, dễ giải thích hơn → điểm cộng (không phải tiêu chí áp đảo).

### 3.9 Scorecard "reliability-first" (đề xuất thay bản GPA-40%)

| Tiêu chí | Trọng số | Cách chấm 1–5 |
|---|---:|---|
| **Độ ổn định của model** (std/CI qua seed-fold, thứ hạng ổn định) | **25%** | 5 nếu std nhỏ + hạng không đổi; giảm dần |
| **Độ chính xác GPA** (MAE/RMSE/R² trung bình qua cutoff, có CI) | 20% | 5 nếu tốt nhất; 3 nếu CI chồng lấp |
| **Calibration / probability** (Brier/LogLoss/ECE + reliability) | 20% | 5 nếu tốt nhất + hiệu chỉnh đúng |
| **Confidence/penalty đúng** (đơn điệu + tương quan sai số + `P_display`) | 10% | 5 nếu đạt cả ba |
| **NFR** (latency p95, RAM, cold start, size) | 10% | 5 nếu dư margin |
| **Reproducibility + deployability** (rerun-diff=0, hash, tích hợp registry) | 5% | 5 nếu tái lập + triển khai sạch |
| **Throughput/concurrency** (req/s, p95 dưới tải) | 5% | 5 nếu ổn định dưới tải mục tiêu |
| **Đơn giản/bảo trì** | 5% | 5 nếu ít model/thư viện, dễ giải thích |

> Tổng 100%. Nhóm "ổn định + calibration + confidence/penalty + NFR + tái lập + tải" chiếm **75%**, GPA thô chiếm **20%**, đơn giản/bảo trì **5%** — đúng tinh thần "ưu tiên độ tin cậy của model hơn điểm GPA dự đoán".
>
> Nếu bạn muốn giữ bản cũ (GPA 40%), chỉ cần đổi cột trọng số; phần còn lại của kế hoạch không đổi.

---

## 4. Ba đề xuất (chọn 1)

### Phương án A — "Gọn, đủ để kết luận học tập" ⭐ khuyến nghị

**Mục tiêu:** đủ bằng chứng để chọn model cho đồ án học tập, không dư thừa.

**Phạm vi:**
- **3 seed × 5-fold stratified CV** cho từng candidate × từng cutoff (fit train-only mỗi fold).
- Báo cáo `mean ± std`; **bootstrap 95% CI** trên dự đoán gộp các fold.
- Probability: giữ 3 kiểu hiện có + **thêm 1 kiểu calibration (isotonic)** để so.
- **NFR gọn nhưng đầy đủ các mục bạn nêu:** latency p50/p95/p99 (1.000 request tuần tự), RAM RSS (baseline/after load/after 1.000), cold start, artifact size, **concurrency 20 × 50 request**.
- **Reproducibility:** seed cố định, hash dataset/artifact, chạy lại xác nhận diff = 0.
- **Scorecard reliability-first + Pareto + ADR ngắn.**

**Đầu ra:**
- `data/experiments/model_selection_v2_cv/` (metrics, predictions, per-fold).
- `doc/MODEL_SELECTION_REPORT.md` bản cập nhật (mean±std, CI, NFR, scorecard).
- `doc/MODEL_SELECTION_ADR.md` (quyết định + trade-off).

**Công sức:** ~2–3 ngày.
**Ưu:** đủ trả lời "model nào ổn định/tin cậy", có NFR + tái lập + tải; gọn.
**Nhược:** chưa có kiểm định ý nghĩa thống kê đầy đủ; chưa quét hyperparameter sâu.
**Mức đủ:** **đủ để kết luận cho đồ án học tập**, có thể nêu nhiều winner theo tiêu chí.

---

### Phương án B — "Cân bằng, thuyết phục hơn"

**Mục tiêu:** so sánh chắc chắn hơn, có kiểm định ý nghĩa và calibration đầy đủ.

**Phạm vi:** toàn bộ A, nâng cấp:
- **5 seed × 5-fold** (thay vì 3×5).
- **Kiểm định ý nghĩa:** Wilcoxon signed-rank / paired t-test qua fold cho các cặp model sát nhau.
- **Bộ probability đầy đủ:** empirical KNN, RF leaf, residual-normal, isotonic, Platt — so trên toàn target grid.
- **Validate `P_display`** theo từng cutoff/target: Brier/ECE trước–sau, reliability curve.
- **Learning curve** (train size 25/50/75/100%) để thấy overfitting.
- **NFR đầy đủ:** thêm Docker build/start, load time, concurrency 50/100, throughput.
- **Scorecard + sensitivity analysis** (đổi trọng số có làm đổi winner không).

**Đầu ra:** như A + `docs` phân tích ý nghĩa, reliability diagrams, bảng sensitivity.
**Công sức:** ~4–6 ngày.
**Ưu:** kết luận vững, chịu được phản biện; thể hiện rõ "giải quyết vấn đề thế nào".
**Nhược:** lâu hơn; một số phần (Docker, Platt) có thể dư với đồ án.
**Mức đủ:** **rất đủ**, gần mức báo cáo kỹ thuật tốt.

---

### Phương án C — "Sâu, gần nghiên cứu" (tùy chọn)

**Mục tiêu:** đào sâu, nhưng có nguy cơ vượt phạm vi đồ án học tập.

**Phạm vi:** toàn bộ B, thêm:
- Quét **hyperparameter** có kiểm soát (grid nhỏ) cho từng họ model.
- **Feature ablation** (bỏ nhóm môn/derived) + ổn định feature importance.
- **Nested CV** để tách chọn HP và đánh giá.
- Phân tích lỗi theo GPA bin, theo số môn đã nhập, theo học kỳ.
- Reliability diagram chi tiết, error decomposition.

**Công sức:** ~1.5–2 tuần.
**Ưu:** rất sâu, nhiều insight.
**Nhược:** **quá mức cần thiết** cho mục tiêu học tập; dễ sa đà, tốn thời gian.
**Mức đủ:** thừa cho đồ án; chỉ chọn nếu bạn muốn học thêm phương pháp.

---

### 4.4 So sánh nhanh

| Hạng mục | A (Gọn) | B (Cân bằng) | C (Sâu) |
|---|:---:|:---:|:---:|
| Multi-seed CV | 3×5 | 5×5 | 5×5 + nested |
| CI / mean±std | ✓ | ✓ | ✓ |
| Kiểm định ý nghĩa | – | ✓ | ✓ |
| Calibration đầy đủ | 1 kiểu thêm | Đầy đủ | Đầy đủ |
| Validate `P_display` | Cơ bản | Đầy đủ | Đầy đủ |
| NFR (latency/RAM/cold/size) | ✓ | ✓ | ✓ |
| Reproducibility | ✓ | ✓ | ✓ |
| Concurrency | 20×50 | 50/100 | 50/100 |
| Docker | – | ✓ | ✓ |
| Hyperparameter | – | – | ✓ |
| Feature ablation | – | – | ✓ |
| Scorecard + Pareto + ADR | ✓ | ✓ + sensitivity | ✓ + sensitivity |
| Công sức | 2–3 ngày | 4–6 ngày | 1.5–2 tuần |
| Phù hợp | ⭐ đồ án học tập | Báo cáo kỹ thuật tốt | Học thêm |

---

## 5. Kế hoạch chi tiết cho Phương án A (khuyến nghị)

> Nếu chọn B, giữ nguyên các bước dưới và bật thêm các mục đánh dấu **[B]**.

### 5.1 Cấu trúc code
- `backend/ml/model_selection_cv.py`: repeated stratified CV, leakage guard, isotonic calibration, paired bootstrap CI, reliability, confidence và `P_display`.
- `backend/ml/nfr_benchmark.py`: latency, RSS, cold start, artifact và concurrency benchmarks.
- `backend/ml/model_selection_reporting.py`: scorecard, Pareto, report và ADR.
- `scripts/run_model_selection_v2_cv.py`: runner cho các stage CV/NFR/reproducibility/finalization.
- Giữ nguyên API `/api/predictions`; chỉ thêm đường đo.

### 5.2 Các bước

| Bước | Việc làm | Nghiệm thu |
|---|---|---|
| P1 | Multi-seed repeated 5-fold per cutoff, fit train-only | Có metrics `mean±std` theo fold/seed; leakage test pass |
| P2 | Bootstrap 95% CI cho MAE/RMSE/R²/Brier/ECE | Mỗi metric có CI; bảng xếp hạng kèm CI |
| P3 | Probability: giữ 3 kiểu + isotonic; ECE + reliability | Bảng so probability; có reliability ít nhất 1 hình/bảng |
| P4 | Validate `P_display` per cutoff/target | Brier/ECE `P_display` không tệ hơn `P_raw` quá **+0.01** |
| P5 | NFR: latency p50/p95/p99, RAM, cold start, size, load | Bảng NFR từng candidate; có cold start đo process mới |
| P6 | Concurrency 20×50, throughput | Có p95 dưới tải + req/s; không lỗi |
| P7 | Reproducibility: seed + hash + rerun-diff | Rerun ra cùng số; lưu hash dataset/artifact |
| P8 | Scorecard reliability-first + Pareto + ADR | Bảng điểm, biểu đồ Pareto, ADR kết luận |

### 5.3 Protocol NFR (để số liệu nhất quán)
- **Latency:** 1.000 request tuần tự sau warm-up 50; báo p50/p95/p99.
- **RAM:** RSS tại baseline (sau import), sau load model, sau 1.000 request.
- **Cold start:** process mới → thời điểm model sẵn sàng; lặp 3 lần, lấy median.
- **Size:** tổng dung lượng artifact + số file; ghi dependency chính.
- **Concurrency:** 20 luồng × 50 request; báo throughput + p95; ghi lỗi/timeout.
- **Môi trường:** ghi CPU/RAM máy, phiên bản Python/sklearn/lightgbm, OS.
- **Phạm vi đo candidate:** một bundle đại diện cutoff 4; throughput là estimator-in-process, không phải HTTP server. Ghi rõ giới hạn khi diễn giải.

### 5.4 Artifact & báo cáo
```text
data/
  experiments/model_selection_v2_cv/
    metrics_summary.csv        # mean, std, ci_low, ci_high theo candidate×cutoff×metric
    per_fold_metrics.csv
    predictions.csv
    nfr_benchmark.json
    config.json                # seeds, folds, versions, dataset hash
  models/                      # artifact ứng viên (nếu cần)
doc/
  MODEL_SELECTION_REPORT.md    # cập nhật
  MODEL_SELECTION_ADR.md       # mới
```

### 5.5 Deltas khi chọn Phương án B **[B]**
- `seeds = 5`, thêm `scipy.stats.wilcoxon` / `ttest_rel`.
- Thêm `learning_curve` + Docker build/start.
- Thêm bảng sensitivity (đổi trọng số ±10% xem winner có đổi).

### 5.6 Tiêu chí nghiệm thu tổng (Definition of Done)
- [ ] Mỗi candidate × cutoff có MAE/RMSE/R²/Brier/LogLoss/ECE dạng `mean ± std` + CI.
- [ ] Có bảng NFR đầy đủ (latency/RAM/cold start/size/concurrency) cho từng candidate.
- [ ] Có bằng chứng reproducibility (rerun-diff = 0 + hash).
- [ ] Có scorecard reliability-first + Pareto.
- [ ] Có ADR nêu rõ model chính + fallback + lý do + trade-off.
- [ ] Report nêu **giới hạn** (dataset nhỏ, 1 ngành) và không overclaim.

---

## 6. Cách ra quyết định (để kết luận cuối có cơ sở)

### 6.1 Hard gates (loại trước khi chấm điểm)
1. Rò rỉ dữ liệu (dùng môn `> i`, fit trên test) → loại.
2. Không tái lập được (rerun khác số) → loại/ghi rõ.
3. Crash hoặc không tích hợp được registry → loại.
4. Fail ngưỡng NFR tối thiểu (ví dụ p95 > 100 ms hoặc RAM > 500 MB) → loại production, giữ trong báo cáo.

### 6.2 Quy tắc tie-break (khi các model sát nhau)
1. Nếu **CI chồng lấp** ở chỉ số chính → coi là **tương đương**, không tuyên bố hơn kém.
2. Ưu tiên **độ ổn định** (std nhỏ, hạng ổn định).
3. Sau đó **calibration/probability** (Brier/ECE).
4. Sau đó **NFR** (latency/RAM/cold start).
5. Cuối cùng **đơn giản** (ít model/thư viện).

### 6.3 Chấp nhận "nhiều winner theo tiêu chí"
Bảng kết luận mẫu (điền sau khi có số liệu):

| Danh hiệu | Model | Căn cứ |
|---|---|---|
| Ổn định/tin cậy nhất | ? | std nhỏ nhất + CI hẹp + hạng ổn định |
| Calibration tốt nhất | ? | Brier/ECE thấp nhất, `P_display` hợp lệ |
| GPA tốt nhất (tham khảo) | ? | MAE/R² trung bình tốt nhất (có CI) |
| Nhẹ/triển khai dễ nhất | ? | latency/RAM/size tốt, ít phụ thuộc |
| **Khuyến nghị chính** | ? | Cân bằng reliability-first scorecard |
| **Fallback** | ? | Phương án 2 nếu model chính lỗi |

> Kết luận mẫu: *"Không có model nào thắng mọi tiêu chí. S2 ổn định + calibration tốt nhất; H1 có MAE thấp nhất nhưng CI chồng lấp với S1; S4 nhẹ và ổn định dưới tải. Khuyến nghị S2 làm model chính vì độ tin cậy cao nhất; H1 làm fallback nếu ưu tiên MAE."*

### 6.4 Điều KHÔNG được làm
- Không chọn model chỉ vì một split đẹp.
- Không bỏ qua CI để tuyên bố "hơn 0.004 MAE".
- Không chọn penalty/calibration để "trông đẹp" mà không có bằng chứng validation.

---

## 7. Rủi ro & giới hạn

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Dataset nhỏ (1.655 dòng) → CI rộng | Cao | Báo CI, không overclaim; multi-seed |
| Chỉ 1 trường/1 ngành Ô tô | Cao | Ghi rõ giới hạn ngoại suy |
| GPA xấp xỉ trung bình môn (corr ~0.994) | Trung bình | Nêu rõ `i` càng cao càng giống "tính toán" hơn "dự báo" |
| Nhiễu split tạo winner giả | Cao | Repeated CV + CI + (B: kiểm định) |
| NFR đo trên máy cá nhân | Trung bình | Ghi cấu hình; so tương đối giữa model, không tuyệt đối |
| Sa đà sang nghiên cứu | Trung bình | Bám Phương án A; chỉ nâng B/C khi thực sự cần |

---

## 8. Quyết định đã chốt

| # | Hạng mục | Quyết định |
|---|---|---|
| 1 | Phương án | **A — Gọn** (3 seed × 5-fold; NFR đầy đủ; concurrency 20×50; reproducibility; scorecard + Pareto + ADR) |
| 2 | Scorecard | **Reliability-first** (GPA thô 20%; ổn định/calibration/NFR/tái lập/tải 75%; đơn giản 5%) |
| 3 | Candidate | **Giữ đủ 7**: H1, S1–S4, H2, H3 |
| 4 | Số seed × fold | **3 × 5** |
| 5 | Phạm vi NFR | latency p50/p95/p99; RAM; cold start; size; **concurrency 20×50** (Docker thuộc B, không bắt buộc ở A) |
| 6 | Trọng số Stability | **25%** (điều chỉnh từ 30% để tổng scorecard đúng 100%) |
| 7 | Ngưỡng P_display | Delta Brier và ECE tối đa **+0.01** theo từng cutoff/target |

> Phương án **B/C** được giữ trong tài liệu làm **phương án nâng cấp** nếu sau này cần thuyết phục hơn; **không triển khai** trong đợt này.
>
> **Trạng thái thực thi:** Đã chạy các bước P1–P8. P_display chỉ đạt ngưỡng ở 35/56 cutoff-target combinations; vì vậy nghiệm thu P4 chưa đạt và không promote candidate nào lên production. Kết quả và giới hạn nằm trong `doc/MODEL_SELECTION_REPORT.md` và `doc/MODEL_SELECTION_ADR.md`.

---

## 9. Phụ lục — định nghĩa metric & protocol

### 9.1 GPA
- MAE, RMSE, R² theo từng cutoff `i`; trung bình có trọng số qua cutoff.
- Báo `mean ± std` qua seed-fold + bootstrap 95% CI.

### 9.2 Probability (target grid 2.0–3.4, bước 0.2)
- Brier, LogLoss, AUC, ECE; reliability curve (predicted vs observed).
- `P_display` vs `P_raw`: chênh Brier/ECE theo cutoff/target.

### 9.3 Confidence/penalty
- `confidence(i)` đơn điệu không giảm.
- Tương quan `confidence(i)` với MAE thực tế (kỳ vọng âm).
- `P_display = clip(P_raw − penalty(m), 0, 100)`, `m = 8 − i`.

### 9.4 Reproducibility
- Cố định `random`, `numpy`, model seed; ghi `PYTHONHASHSEED`.
- Lưu SHA-256 dataset + artifact; rerun → diff = 0.

### 9.5 NFR
- Latency p50/p95/p99; RAM RSS; cold start; artifact size; throughput/concurrency.
- Ghi cấu hình máy + phiên bản thư viện.

---

## 10. Liên kết tới các tài liệu khác

- Kế hoạch Model Lab gốc: `doc/KE_HOACH_V2_MODEL_LAB.md` §4 (scorecard), §7 (thiết kế thí nghiệm).
- Report hiện tại: `doc/MODEL_SELECTION_REPORT.md`.
- SRS v2: `doc/DACN SRS v2.md` §9 (ML requirements).
