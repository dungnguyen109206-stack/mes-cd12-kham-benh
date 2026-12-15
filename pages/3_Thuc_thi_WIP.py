import streamlit as st
from db.database import query_df, fetch_one
from services import execution as X
from simulator import station_sim as S
from ui import require_role, show_error

st.set_page_config(page_title="Thực thi, WIP", layout="wide")
require_role("Tổ trưởng ca", "Công nhân vận hành")
st.title("M3 Theo dõi WIP, truy xuất và M4 Thu thập dữ liệu")

# Khối 1: Bộ mô phỏng trạm
st.subheader("Bộ mô phỏng trạm")
col1, col2 = st.columns(2)
sim_start = col1.text_input("Thời điểm bắt đầu mô phỏng", "2026-11-10 06:00:00")
seed = col2.number_input("Hạt giống ngẫu nhiên", min_value=1, value=1, step=1)
if st.button("Chạy mô phỏng mọi lệnh đã phát"):
    ev = show_error(S.simulate_released, sim_start, int(seed))
    if ev is not None:
        if ev:
            st.success(f"Đã mô phỏng xong {len(ev)} lệnh.")
            st.rerun()
        else:
            st.info("Không có lệnh nào ở trạng thái 'Đã phát lệnh' để mô phỏng.")

# Khối 2: Báo cáo thủ công tại trạm & bảng WIP
st.subheader("Báo cáo thủ công tại trạm")
wip = X.wip_status()
st.dataframe(wip, width="stretch", hide_index=True)

if not wip.empty:
    ma_lsx = st.selectbox("Lệnh", wip.ma_lsx)
    nxt = X.next_station(ma_lsx)
    if nxt:
        qty_in = X.input_quantity(ma_lsx, nxt)
        st.markdown(f"**Trạm kế tiếp:** `{nxt}`, **số lượng vào:** `{qty_in}`")
        open_log = fetch_one(
            """SELECT * FROM nhat_ky_cong_doan
               WHERE ma_lsx = ? AND ma_tram = ? AND thoi_diem_ket_thuc IS NULL""",
            (ma_lsx, nxt),
        )
        if open_log is None:
            if st.button("Bắt đầu công đoạn"):
                if show_error(X.start_operation, ma_lsx, nxt) is not None:
                    st.rerun()
        else:
            st.info(f"Đang thực hiện tại trạm {nxt} từ {open_log['thoi_diem_bat_dau']}")
            so_dat = st.number_input("Số đạt", min_value=0, max_value=qty_in, value=qty_in, step=1)
            so_loi = st.number_input("Số lỗi", min_value=0, max_value=qty_in, value=0, step=1)
            if st.button("Kết thúc"):
                if show_error(X.finish_operation, open_log["id"], int(so_dat), int(so_loi)) is not None:
                    st.rerun()

# Khối 3: Truy xuất nguồn gốc xuôi & ngược
st.subheader("Truy xuất nguồn gốc")
tab1, tab2 = st.tabs(["Theo lệnh", "Theo lô vật tư"])

with tab1:
    lsx_list = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ma_lsx")["ma_lsx"].tolist()
    if lsx_list:
        sel_lsx = st.selectbox("Mã lệnh", lsx_list, key="trace_lsx")
        trace = X.trace_order(sel_lsx)
        for name, tbl in trace.items():
            st.caption(name)
            st.dataframe(tbl, width="stretch", hide_index=True)
    else:
        st.info("Chưa có lệnh sản xuất.")

with tab2:
    lot_list = query_df("SELECT ma_lo FROM lo_vat_tu ORDER BY ma_lo")["ma_lo"].tolist()
    if lot_list:
        sel_lot = st.selectbox("Mã lô vật tư", lot_list, key="trace_lot")
        st.dataframe(X.trace_lot(sel_lot), width="stretch", hide_index=True)
    else:
        st.info("Chưa có lô vật tư.")
