import plotly.express as px
import streamlit as st
from db.database import query_df
from services import equipment as E
from ui import require_role, show_error

st.set_page_config(page_title="Thiết bị, OEE", layout="wide")
require_role("Tổ trưởng ca")
st.title("M6 Thiết bị, dừng máy và OEE")

with st.expander("Ghi dừng máy"):
    tb_list = query_df("SELECT ma_tb, ten_tb FROM thiet_bi ORDER BY ma_tb")
    nn_list = query_df("SELECT ma_nguyen_nhan, ten FROM nguyen_nhan_dung ORDER BY ma_nguyen_nhan")
    lsx_opts = [None] + query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ma_lsx")["ma_lsx"].tolist()
    with st.form("dm_form"):
        ma_tb = st.selectbox("Thiết bị", tb_list["ma_tb"].tolist())
        ma_lsx = st.selectbox("Lệnh (tùy chọn)", lsx_opts)
        bat_dau = st.text_input("Bắt đầu (YYYY-MM-DD HH:MM:SS)", "2026-11-10 07:00:00")
        ket_thuc = st.text_input("Kết thúc (YYYY-MM-DD HH:MM:SS)", "2026-11-10 07:30:00")
        ma_nn = st.selectbox(
            "Nguyên nhân dừng",
            nn_list["ma_nguyen_nhan"].tolist(),
            format_func=lambda x: f"{x} – {nn_list.set_index('ma_nguyen_nhan').loc[x, 'ten']}",
        )
        ghi_chu = st.text_input("Ghi chú", "")
        if st.form_submit_button("Lưu sự cố"):
            if show_error(E.record_downtime, ma_tb, bat_dau, ket_thuc, ma_nn, ma_lsx, ghi_chu or None) is not None:
                st.success("Đã ghi nhận sự cố dừng máy")
                st.rerun()

tu_def, den_def = E.production_window()
c1, c2 = st.columns(2)
tu = c1.text_input("Từ", tu_def or "2026-11-10 06:00:00")
den = c2.text_input("Đến", den_def or "2026-11-10 22:00:00")

oee_df = E.oee_all(tu, den)
if not oee_df.empty:
    melted = oee_df.melt(id_vars="ma_tram", value_vars=["A", "P", "Q", "OEE"])
    fig = px.bar(melted, x="ma_tram", y="value", color="variable", barmode="group", range_y=[0, 1.05])
    st.plotly_chart(fig, width="stretch")
    st.dataframe(oee_df, width="stretch", hide_index=True)

st.subheader("Thời gian dừng theo nguyên nhân")
st.dataframe(E.downtime_summary(), width="stretch", hide_index=True)
