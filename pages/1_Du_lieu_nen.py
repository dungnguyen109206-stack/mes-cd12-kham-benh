import streamlit as st
from db import database as db
from services import master_data as M
from ui import require_role, show_error

st.set_page_config(page_title="Dữ liệu nền", layout="wide")
require_role("Quản trị hệ thống")
st.title("M1 Dữ liệu nền")

table = st.selectbox("Bảng dữ liệu", db.MASTER_TABLES)
df = db.list_rows(table)
st.caption(f"Số dòng hiện có trong bảng `{table}`: {len(df)}")
st.dataframe(df, width="stretch", hide_index=True)

with st.expander("Thêm một dòng"):
    with st.form("them"):
        values = {c: st.text_input(c, key=f"add_{table}_{c}") for c in df.columns}
        if st.form_submit_button("Lưu"):
            data = {k: (v if v != "" else None) for k, v in values.items()}
            if show_error(db.insert_row, table, data) is not None:
                st.success("Đã thêm bản ghi mới")
                st.rerun()

with st.expander("Sửa một dòng"):
    if not df.empty:
        key_col = df.columns[0]
        keys = df[key_col].astype(str).unique().tolist()
        sel_key = st.selectbox(f"Chọn {key_col} cần sửa", keys, key=f"edit_key_{table}")
        row = df[df[key_col].astype(str) == sel_key].iloc[0]
        with st.form("sua"):
            upd = {}
            for c in df.columns[1:]:
                cur_val = "" if row[c] is None or (row[c] != row[c]) else str(row[c])
                upd[c] = st.text_input(c, value=cur_val, key=f"upd_{table}_{c}")
            if st.form_submit_button("Cập nhật"):
                data = {k: (v if v != "" else None) for k, v in upd.items()}
                if show_error(db.update_row, table, key_col, sel_key, data) is not None:
                    st.success("Đã cập nhật")
                    st.rerun()
    else:
        st.info("Bảng chưa có dữ liệu để sửa.")

with st.expander("Xóa một dòng"):
    key_col = df.columns[0]
    key = st.selectbox(
        f"Chọn {key_col}",
        df[key_col].astype(str).unique().tolist() if not df.empty else [],
        key=f"del_key_{table}",
    )
    if st.button("Xóa") and key:
        if show_error(db.delete_row, table, key_col, key) is not None:
            st.success("Đã xóa")
            st.rerun()

st.subheader("Kiểm tra dữ liệu nền")
issues = M.validate_master_data()
if issues.empty:
    st.success("Dữ liệu nền hợp lệ, không có cảnh báo.")
else:
    st.dataframe(issues, width="stretch", hide_index=True)

st.subheader("Tồn kho vật tư")
st.dataframe(M.get_stock(), width="stretch", hide_index=True)
