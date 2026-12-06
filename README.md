# Target GPA Achievement Prediction System — V2

Hệ thống dự đoán GPA tốt nghiệp theo cutoff học kỳ bằng ML. Phiên bản V2 sử dụng bộ dữ liệu coded 1.656 sinh viên, giới hạn cutoff i = 1..7 và không dùng dữ liệu học kỳ sau.

## Tính năng

- Đăng nhập với cookie session (admin / student)
- Quản lý người dùng và hồ sơ sinh viên (role ADMIN)
- Dự đoán GPA + xác suất đạt mục tiêu theo cutoff i
- Confidence và xác suất điều chỉnh dựa trên kết quả validation
- Cooldown 60 giây giữa các lượt dự đoán của sinh viên
- Quản lý transcript theo course catalog
- Model Lab bảo vệ bởi ADMIN và biến `ENABLE_MODEL_LAB`
- Lịch sử dự đoán
- Khóa/mở khóa tài khoản

## Công nghệ

- Backend: FastAPI + SQLAlchemy (SQLite)
- ML: LightGBM dự đoán GPA + KNN tìm sinh viên tương đồng, huấn luyện riêng cho từng cutoff
- Frontend: HTML + CSS + Vanilla JS

## Chuẩn bị dữ liệu và chạy

```powershell
python -m pip install -r requirements.txt
python scripts/audit_dataset_v2.py
python scripts/reset_database_v2.py
python train_model.py
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

`reset_database_v2.py` sao lưu database hiện có vào `data/backups/` trước khi tạo schema V2. Chạy lệnh này chỉ khi chủ động thay database; backup chứa dữ liệu cũ và không được commit.

Truy cập `http://localhost:8000`. Tài khoản admin mặc định là `admin` / `admin123`; hãy đổi mật khẩu trước khi sử dụng ngoài môi trường demo.

## Luồng sử dụng

1. Admin tạo tài khoản `STUDENT` ở trang Users.
2. Admin mở Profiles, cập nhật thông tin cơ bản và nhập điểm các môn theo học kỳ.
3. Student đăng nhập, xem transcript/GPA đến cutoff, nhập GPA mục tiêu và dự đoán.
4. Prediction dùng cutoff 1–7, không dùng môn ở học kỳ sau cutoff; mỗi prediction của student có cooldown 60 giây.
5. Admin có thể mở `/dev/model-lab` để thử model, cutoff sweep và xuất kết quả. Model Lab không ghi lịch sử prediction.

## Cấu hình

| Biến môi trường | Mặc định | Mô tả |
|---|---|---|
| `DATA_DIR` | `data` | Thư mục SQLite và artifact |
| `DATASET_PATH` | Dataset coded V2 | Đường dẫn dataset dùng để huấn luyện |
| `ENABLE_MODEL_LAB` | `true` | Bật/tắt trang và API Model Lab |
| `DEFAULT_CUTOFF` | `4` | Cutoff mặc định |
| `PRODUCTION_MODEL_ID` | `lgbm_knn_v2` | Model ID được cấu hình |

Model artifact được sinh bằng `python train_model.py` và bị loại khỏi Git; cần huấn luyện lại sau khi clone trước khi chạy prediction.
Chạy `python scripts/run_model_selection_v2.py` để tạo comparison report, metrics và predictions cho các candidate trên cùng split/cutoff.

## Kiểm thử

```powershell
pytest -q
```

## Docker

```powershell
docker-compose up --build
```

SQLite database được lưu persistent qua volume `./data:/app/data`.

## Model selection status

Model Lab và cutoff-aware LightGBM + KNN baseline đã được triển khai. Bảy candidate có kết quả trên cùng holdout split tại cutoff 1–7; đánh giá NFR cho từng candidate, kiểm định calibration đầy đủ và quyết định model cuối cùng vẫn cần hoàn thiện trước khi xem baseline là winner.
