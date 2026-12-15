import plotly.express as px
import streamlit as st
from services import kpi as K
from services import equipment as E
from services import quality as Q
from ui import require_role

st.set_page_config(page_title="Dashboard", layout="wide")
require_role("Quản đốc")
st.title("M7 Dashboard KPI")

k = K.kpi_summary()
c = st.columns(4)
c[0].metric("Thành phẩm đạt (lượt)", k["thanh_pham_dat"])
c[1].metric("Tỷ lệ lỗi", f"{k['ty_le_loi']:.1%}")
c[2].metric("Giao đúng hạn", "-" if k["ty_le_dung_han"] is None else f"{k['ty_le_dung_han']:.0%}")
c[3].metric("Lead time TB (giờ)", "-" if k["lead_time_tb_phut"] is None else f"{k['lead_time_tb_phut'] / 60:.1f}")

if k["lenh_theo_trang_thai"]:
    st.bar_chart(k["lenh_theo_trang_thai"])

tu, den = E.production_window()
if tu and den:
    st.subheader("OEE theo trạm")
    st.plotly_chart(
        px.bar(E.oee_all(tu, den), x="ma_tram", y="OEE", range_y=[0, 1]),
        width="stretch",
    )

st.subheader("Tỷ lệ lỗi theo trạm")
st.dataframe(Q.defect_rate_by_station(), width="stretch", hide_index=True)

st.subheader("Kết quả từng lệnh")
res = K.order_results()
st.dataframe(res, width="stretch", hide_index=True)

if st.button("Xuất báo cáo về ERP (CSV)"):
    out_df = K.export_erp_report("data/bao_cao_erp.csv", encoding="utf-8-sig")
    st.success(f"Đã xuất data/bao_cao_erp.csv ({len(out_df)} lệnh)")
    csv_bytes = out_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Tải xuống bao_cao_erp.csv",
        data=csv_bytes,
        file_name="bao_cao_erp.csv",
        mime="text/csv",
    )
