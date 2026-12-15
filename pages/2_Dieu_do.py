from datetime import date
import plotly.express as px
import streamlit as st
from db.database import query_df
from services import planning as P
from ui import require_role, show_error

st.set_page_config(page_title="Điều độ", layout="wide")
require_role("Kế hoạch viên", "Tổ trưởng ca")
st.title("M2 Lệnh sản xuất và điều độ")

# Khối 1: Đơn hàng chờ lập lệnh
st.subheader("1. Đơn hàng chờ lập lệnh")
new = query_df("SELECT * FROM don_hang WHERE trang_thai = 'mới' ORDER BY ngay_giao, ma_dh")
st.dataframe(new, width="stretch", hide_index=True)
if not new.empty and st.button("Tạo lệnh cho tất cả đơn mới"):
    ok = True
    for m in new.ma_dh:
        if show_error(P.create_work_order, m) is None:
            ok = False
    if ok:
        st.rerun()

# Khối 2: Lập lịch
st.subheader("2. Lập lịch")
start = st.date_input("Ngày bắt đầu sản xuất", date(2026, 11, 10))
cmp_df = P.compare_rules(str(start))
if not cmp_df.empty:
    st.dataframe(cmp_df, width="stretch", hide_index=True)
rule = st.radio(
    "Quy tắc điều độ",
    list(P.RULES),
    format_func=lambda r: f"{r}: {P.RULES[r]}",
    horizontal=True,
)
plan, summ = P.schedule_orders(rule, str(start))
if plan.empty:
    st.info("Không có lệnh cần lập lịch")
else:
    stations = list(query_df("SELECT ma_tram FROM tram ORDER BY thu_tu_tren_day_chuyen")["ma_tram"])
    fig = px.timeline(
        plan,
        x_start="bat_dau",
        x_end="ket_thuc",
        y="ma_tram",
        color="ma_lsx",
        category_orders={"ma_tram": stations},
    )
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(summ, width="stretch", hide_index=True)
    if st.button("Lưu lịch"):
        if show_error(P.save_schedule, plan) is not None:
            st.success("Đã lưu lịch điều độ")
            st.rerun()

# Khối 3: Phân công và phát lệnh
st.subheader("3. Phân công và phát lệnh")
sched = query_df(
    """SELECT ma_lsx, ma_san_pham, so_luong_ke_hoach, uu_tien, bat_dau_kh
       FROM lenh_san_xuat
       WHERE trang_thai = ?
       ORDER BY uu_tien, ma_lsx""",
    (P.DA_LAP_LICH,),
)
st.dataframe(sched, width="stretch", hide_index=True)
if not sched.empty:
    m = st.selectbox("Lệnh", sched.ma_lsx)
    st.dataframe(P.material_requirements(m), width="stretch", hide_index=True)
    ca = st.selectbox("Ca", ["CA1", "CA2"])
    c1, c2 = st.columns(2)
    if c1.button("Tự phân công"):
        if show_error(P.auto_assign, m, ca, str(start)) is not None:
            st.success(f"Đã phân công tự động ca {ca} cho {m}")
    if c2.button("Phát lệnh"):
        if show_error(P.release_order, m) is not None:
            st.rerun()
    st.dataframe(query_df("SELECT * FROM phan_cong WHERE ma_lsx = ? ORDER BY ma_tram", (m,)), width="stretch", hide_index=True)

# Mở rộng Bài tập 8: Quản lý chuyển trạng thái lệnh (Hủy / Tạm dừng / Tiếp tục / Đóng lệnh)
with st.expander("4. Quản lý trạng thái lệnh (Hủy / Tạm dừng / Tiếp tục / Đóng lệnh)"):
    all_orders = query_df("SELECT ma_lsx, trang_thai, ma_san_pham, so_luong_ke_hoach FROM lenh_san_xuat ORDER BY ma_lsx")
    if all_orders.empty:
        st.info("Chưa có lệnh sản xuất nào.")
    else:
        st.dataframe(all_orders, width="stretch", hide_index=True)
        sel_o = st.selectbox("Chọn lệnh cần chuyển trạng thái", all_orders.ma_lsx, key="status_lsx")
        b1, b2, b3, b4 = st.columns(4)
        if b1.button("Hủy lệnh"):
            if show_error(P.change_status, sel_o, P.DA_HUY) is not None:
                st.rerun()
        if b2.button("Tạm dừng"):
            if show_error(P.change_status, sel_o, P.TAM_DUNG) is not None:
                st.rerun()
        if b3.button("Tiếp tục"):
            if show_error(P.change_status, sel_o, P.DANG_SX) is not None:
                st.rerun()
        if b4.button("Đóng lệnh"):
            if show_error(P.change_status, sel_o, P.DA_DONG) is not None:
                st.rerun()
