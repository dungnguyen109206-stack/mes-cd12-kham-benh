# Phần mềm MES giả định – CD12: Khám bệnh ngoại trú (ME6182)

Ứng dụng web **Streamlit + SQLite** xây dựng đúng chuẩn kiến trúc 4 lớp của học phần **ME6182 – Hệ thống vận hành sản xuất**, tích hợp bộ dữ liệu biến thể ngành **CD12 – Khám bệnh ngoại trú (đợt khám sức khỏe doanh nghiệp)** và đầy đủ bộ kiểm thử **pytest** (`KT-01…KT-11` + kiểm thử giao diện `AppTest`).

## Cài đặt & Chạy ứng dụng

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

## Chạy kiểm thử tự động

```bash
pytest -v
```

- `tests/test_services.py`: 11 ca kiểm thử nghiệp vụ bắt buộc (`KT-01…KT-11`) chạy độc lập trên `tests/csv_mau/` qua biến môi trường `MES_DB`.
- `tests/test_ui.py`: 3 ca kiểm thử giao diện bằng `streamlit.testing.v1.AppTest`.

## Chạy kịch bản chuẩn & phân tích kịch bản

```bash
python kb0.py
python kich_ban.py
```

## Cấu trúc dự án (Kiến trúc 4 lớp)
- `app.py`, `ui.py`, `pages/1_Du_lieu_nen.py` … `6_Dashboard.py`: Lớp giao diện Streamlit & phân quyền 6 vai trò.
- `services/`: Lớp nghiệp vụ `M1–M7` (`common.py`, `master_data.py`, `planning.py`, `execution.py`, `quality.py`, `equipment.py`, `kpi.py`).
- `db/`: Lược đồ 25 bảng (`schema.sql`) và lớp truy cập dữ liệu 13 hàm (`database.py`).
- `simulator/station_sim.py`: Bộ mô phỏng sự kiện trạm tầng 1–2 ISA-95.
- `data/csv/`: 17 tệp CSV của chủ đề **CD12 – Khám bệnh ngoại trú**.
- `data/csv_mau/` và `tests/csv_mau/`: 17 tệp CSV ca mẫu xưởng trục bậc gốc.
