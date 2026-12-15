import os
from streamlit.testing.v1 import AppTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_page_dieu_do_chan_phat_lenh_som(db):
    at = AppTest.from_file(os.path.join(ROOT, "pages", "2_Dieu_do.py"), default_timeout=60)
    at.session_state["vai_tro"] = "Kế hoạch viên"
    at.run()
    at.button[0].click().run()  # tạo lệnh cho 8 đơn
    [b for b in at.button if b.label == "Lưu lịch"][0].click().run()
    [b for b in at.button if b.label == "Phát lệnh"][0].click().run()
    assert "Còn 5 trạm chưa phân công công nhân" in [e.value for e in at.error]


def test_vai_tro_sai_bi_chan(db):
    at = AppTest.from_file(os.path.join(ROOT, "pages", "1_Du_lieu_nen.py"), default_timeout=60)
    at.session_state["vai_tro"] = "Công nhân vận hành"
    at.run()
    assert at.warning and "Quản trị hệ thống" in at.warning[0].value


def test_page_chat_luong_chan_thieu_ma_loi(db):
    from services import planning as P
    P.create_work_order("DH-2611-001", "2026-11-09 08:00:00")
    at = AppTest.from_file(os.path.join(ROOT, "pages", "4_Chat_luong.py"), default_timeout=60)
    at.session_state["vai_tro"] = "Nhân viên QC"
    at.run()
    at.number_input[0].set_value(10)  # Số mẫu
    at.number_input[1].set_value(9)   # Số đạt
    at.number_input[2].set_value(1)   # Số lỗi (nhưng Mã lỗi vẫn là None)
    at.button[0].click().run()
    assert any("phải chọn mã lỗi" in e.value for e in at.error)
