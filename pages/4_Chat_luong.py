import plotly.graph_objects as go
import streamlit as st
from db.database import query_df
from services import quality as Q
from ui import require_role, show_error

st.set_page_config(page_title="Chất lượng", layout="wide")
require_role("Nhân viên QC")
st.title("M5 Quản lý chất lượng")

lsx_list = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ma_lsx")["ma_lsx"].tolist()
tram_list = query_df("SELECT ma_tram FROM tram ORDER BY thu_tu_tren_day_chuyen")["ma_tram"].tolist()

if lsx_list and tram_list:
    sel_tram = st.selectbox("Trạm", tram_list)
    loi_df = query_df("SELECT ma_loi, ten_loi FROM ma_loi WHERE ma_tram_phat_sinh = ? ORDER BY ma_loi", (sel_tram,))
    loi_opts = [None] + loi_df["ma_loi"].tolist()
    loi_labels = {r.ma_loi: f"{r.ma_loi} – {r.ten_loi}" for r in loi_df.itertuples()}

    with st.form("qc_form"):
        ma_lsx = st.selectbox("Lệnh", lsx_list)
        so_mau = st.number_input("Số mẫu", min_value=1, value=1, step=1)
        so_dat = st.number_input("Số đạt", min_value=0, value=0, step=1)
        ma_loi = st.selectbox("Mã lỗi", loi_opts, format_func=lambda x: "None" if x is None else loi_labels[x])
        so_loi = st.number_input("Số lỗi", min_value=0, value=0, step=1)
        if st.form_submit_button("Ghi kết quả"):
            if show_error(Q.record_inspection, ma_lsx, sel_tram, int(so_mau), int(so_dat), ma_loi, int(so_loi)) is not None:
                st.success("Đã ghi phiếu kiểm tra chất lượng")
                st.rerun()
else:
    st.info("Cần có ít nhất một lệnh sản xuất để ghi phiếu kiểm tra.")

# Cảnh báo chất lượng
alerts = Q.quality_alerts(0.05)
if not alerts.empty:
    st.warning("Cảnh báo chất lượng: có trạm vượt ngưỡng tỷ lệ lỗi 5%!")
    st.dataframe(alerts, width="stretch", hide_index=True)

# Biểu đồ Pareto lỗi
st.subheader("Pareto lỗi")
pareto = Q.pareto_defects()
if pareto.empty:
    st.info("Chưa có dữ liệu lỗi để vẽ Pareto.")
else:
    fig = go.Figure()
    fig.add_bar(x=pareto["ma_loi"], y=pareto["so_luong"], name="Số lỗi")
    fig.add_scatter(
        x=pareto["ma_loi"],
        y=(pareto["ty_le_tich_luy"] * 100).round(1),
        name="Tích lũy (%)",
        yaxis="y2",
        mode="lines+markers",
    )
    fig.add_hline(y=80, line_dash="dash", line_color="gray", yref="y2")
    fig.update_layout(
        yaxis=dict(title="Số lượt lỗi"),
        yaxis2=dict(title="Tích lũy (%)", overlaying="y", side="right", range=[0, 105]),
    )
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pareto, width="stretch", hide_index=True)

# Tỷ lệ lỗi theo trạm
st.subheader("Tỷ lệ lỗi theo trạm")
st.dataframe(Q.defect_rate_by_station(), width="stretch", hide_index=True)
