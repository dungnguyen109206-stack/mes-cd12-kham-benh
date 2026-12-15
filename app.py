import pandas as pd
import streamlit as st
from services import kpi
from ui import sidebar

st.set_page_config(page_title="MES giả định – CD12 Khám bệnh ngoại trú", layout="wide")
sidebar()

st.title("Phần mềm MES giả định: CD12 – Khám bệnh ngoại trú (5 công đoạn)")
st.caption("Học phần ME6182 · Đợt khám sức khỏe doanh nghiệp · Chọn vai trò ở thanh bên, sau đó mở trang chức năng.")

try:
    k = kpi.kpi_summary()
    c1, c2, c3 = st.columns(3)
    c1.metric("Thành phẩm đạt (lượt)", k["thanh_pham_dat"])
    c2.metric("Tỷ lệ lỗi", f"{k['ty_le_loi']:.1%}")
    c3.metric("Số lệnh", sum(k["lenh_theo_trang_thai"].values()))
except NotImplementedError:
    st.info("Các chỉ số sẽ hiện khi nhóm hoàn thành kpi_summary (Buổi 5).")

st.subheader("Danh mục trang chức năng")
pages_df = pd.DataFrame([
    {"Trang": "1 Dữ liệu nền", "Module": "M1", "Vai trò chính": "Quản trị hệ thống"},
    {"Trang": "2 Điều độ", "Module": "M2", "Vai trò chính": "Kế hoạch viên, Tổ trưởng ca"},
    {"Trang": "3 Thực thi, WIP", "Module": "M3, M4", "Vai trò chính": "Tổ trưởng ca, Công nhân vận hành"},
    {"Trang": "4 Chất lượng", "Module": "M5", "Vai trò chính": "Nhân viên QC"},
    {"Trang": "5 Thiết bị, OEE", "Module": "M6", "Vai trò chính": "Tổ trưởng ca"},
    {"Trang": "6 Dashboard", "Module": "M7", "Vai trò chính": "Quản đốc"},
])
st.dataframe(pages_df, width="stretch", hide_index=True)
