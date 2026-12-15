import pandas as pd
from db.database import query_df, fetch_one, transaction
from services.common import now_str
from services import planning as P


def stations_in_order() -> list:
    return list(query_df("SELECT ma_tram FROM tram ORDER BY thu_tu_tren_day_chuyen")["ma_tram"])


def next_station(ma_lsx: str):
    """Trạm kế tiếp chưa hoàn thành của lệnh, hoặc None nếu đã xong tất cả trạm."""
    done = set(
        query_df(
            "SELECT ma_tram FROM nhat_ky_cong_doan WHERE ma_lsx = ? AND thoi_diem_ket_thuc IS NOT NULL",
            (ma_lsx,),
        )["ma_tram"]
    )
    for s in stations_in_order():
        if s not in done:
            return s
    return None


def input_quantity(ma_lsx: str, ma_tram: str) -> int:
    """Số lượng vào trạm đầu là số lượng kế hoạch; trạm sau là số lượng đạt của trạm trước."""
    stations = stations_in_order()
    idx = stations.index(ma_tram)
    if idx == 0:
        row = fetch_one("SELECT so_luong_ke_hoach FROM lenh_san_xuat WHERE ma_lsx = ?", (ma_lsx,))
        return int(row["so_luong_ke_hoach"])
    prev_station = stations[idx - 1]
    row = fetch_one(
        """SELECT so_luong_dat FROM nhat_ky_cong_doan
           WHERE ma_lsx = ? AND ma_tram = ? AND thoi_diem_ket_thuc IS NOT NULL
           ORDER BY id DESC LIMIT 1""",
        (ma_lsx, prev_station),
    )
    return int(row["so_luong_dat"]) if row else 0


def issue_material(ma_lsx: str, ts: str, conn):
    """Xuất vật tư theo BOM, lấy lô nhập trước xuất trước (FIFO). Trả về mã lô nguyên liệu chính."""
    need = P.material_requirements(ma_lsx)
    main_lot = None
    for r in need.itertuples():
        remain = float(r.can)
        lots = conn.execute(
            """SELECT ma_lo, so_luong_con FROM lo_vat_tu
               WHERE ma_vat_tu = ? AND so_luong_con > 0
               ORDER BY ngay_nhap, ma_lo""",
            (r.ma_vat_tu,),
        ).fetchall()
        for lot in lots:
            if remain <= 1e-9:
                break
            take = min(remain, float(lot["so_luong_con"]))
            conn.execute(
                "UPDATE lo_vat_tu SET so_luong_con = ROUND(so_luong_con - ?, 6) WHERE ma_lo = ?",
                (take, lot["ma_lo"]),
            )
            conn.execute(
                "INSERT INTO giao_dich_kho (ma_lo, loai, so_luong, ma_lsx, thoi_diem) "
                "VALUES (?, 'xuất', ?, ?, ?)",
                (lot["ma_lo"], take, ma_lsx, ts),
            )
            remain -= take
            if main_lot is None:
                main_lot = lot["ma_lo"]
        if remain > 1e-9:
            raise ValueError(f"Không đủ tồn kho {r.ma_vat_tu} cho lệnh {ma_lsx}")
    return main_lot


def start_operation(ma_lsx: str, ma_tram: str, ts=None, ma_nv=None) -> int:
    """Bắt đầu công đoạn tại trạm. Kiểm tra trạng thái lệnh và thứ tự trạm."""
    ts = ts or now_str()
    lsx = fetch_one("SELECT * FROM lenh_san_xuat WHERE ma_lsx = ?", (ma_lsx,))
    if lsx is None:
        raise ValueError(f"Không có lệnh {ma_lsx}")
    if lsx["trang_thai"] not in (P.DA_PHAT_LENH, P.DANG_SX):
        raise ValueError(f"Lệnh {ma_lsx} đang '{lsx['trang_thai']}', chưa được sản xuất")
    nxt = next_station(ma_lsx)
    if nxt != ma_tram:
        raise ValueError(f"Lệnh {ma_lsx} phải làm ở trạm {nxt} trước")
    if fetch_one(
        "SELECT 1 FROM nhat_ky_cong_doan WHERE ma_lsx = ? AND ma_tram = ? AND thoi_diem_ket_thuc IS NULL",
        (ma_lsx, ma_tram),
    ):
        raise ValueError(f"Trạm {ma_tram} đang làm lệnh {ma_lsx}")
    if ma_nv is None:
        pc = fetch_one(
            "SELECT ma_nv FROM phan_cong WHERE ma_lsx = ? AND ma_tram = ?",
            (ma_lsx, ma_tram),
        )
        ma_nv = pc["ma_nv"] if pc else None

    with transaction() as c:
        lot = None
        if lsx["trang_thai"] == P.DA_PHAT_LENH:
            lot = issue_material(ma_lsx, ts, c)
            P.change_status(ma_lsx, P.DANG_SX, ts, conn=c)
        cur = c.execute(
            """INSERT INTO nhat_ky_cong_doan
               (ma_lsx, ma_tram, ma_nv, ma_lo_vat_tu, thoi_diem_bat_dau)
               VALUES (?, ?, ?, ?, ?)""",
            (ma_lsx, ma_tram, ma_nv, lot, ts),
        )
        return cur.lastrowid


def finish_operation(log_id: int, so_dat: int, so_loi: int, ts=None):
    """Báo kết thúc công đoạn; trạm cuối cập nhật kết quả lệnh và chuyển Hoàn thành."""
    ts = ts or now_str()
    log = fetch_one("SELECT * FROM nhat_ky_cong_doan WHERE id = ?", (log_id,))
    if log is None or log["thoi_diem_ket_thuc"] is not None:
        raise ValueError("Nhật ký không tồn tại hoặc đã kết thúc")
    if ts < log["thoi_diem_bat_dau"]:
        raise ValueError("Thời điểm kết thúc trước thời điểm bắt đầu")
    qty_in = input_quantity(log["ma_lsx"], log["ma_tram"])
    if so_dat < 0 or so_loi < 0 or so_dat + so_loi > qty_in:
        raise ValueError(f"Số đạt + số lỗi phải từ 0 đến {qty_in}")

    with transaction() as c:
        c.execute(
            "UPDATE nhat_ky_cong_doan SET thoi_diem_ket_thuc = ?, so_luong_dat = ?, so_luong_loi = ? "
            "WHERE id = ?",
            (ts, int(so_dat), int(so_loi), log_id),
        )

    if next_station(log["ma_lsx"]) is None:
        with transaction() as c:
            tot_loi = c.execute(
                "SELECT COALESCE(SUM(so_luong_loi), 0) FROM nhat_ky_cong_doan WHERE ma_lsx = ?",
                (log["ma_lsx"],),
            ).fetchone()[0]
            c.execute(
                "UPDATE lenh_san_xuat SET so_luong_dat = ?, so_luong_loi = ? WHERE ma_lsx = ?",
                (int(so_dat), int(tot_loi), log["ma_lsx"]),
            )
            P.change_status(log["ma_lsx"], P.HOAN_THANH, ts, conn=c)


def wip_status() -> pd.DataFrame:
    """Bảng WIP: lệnh đã phát / đang sản xuất / tạm dừng, số trạm đã qua và trạm hiện tại."""
    df = query_df(
        """SELECT l.ma_lsx, l.ma_san_pham, l.so_luong_ke_hoach, l.trang_thai,
                  (SELECT COUNT(*) FROM nhat_ky_cong_doan n
                   WHERE n.ma_lsx = l.ma_lsx AND n.thoi_diem_ket_thuc IS NOT NULL) AS so_tram_da_qua
           FROM lenh_san_xuat l
           WHERE l.trang_thai IN (?, ?, ?)
           ORDER BY l.uu_tien, l.ma_lsx""",
        (P.DA_PHAT_LENH, P.DANG_SX, P.TAM_DUNG),
    )
    df["tram_hien_tai"] = [next_station(m) for m in df.ma_lsx] if not df.empty else []
    return df


def trace_order(ma_lsx: str) -> dict:
    """Truy xuất xuôi: hồ sơ phả hệ một lệnh gồm 5 bảng."""
    return {
        "cong_doan": query_df(
            "SELECT * FROM nhat_ky_cong_doan WHERE ma_lsx = ? ORDER BY id",
            (ma_lsx,),
        ),
        "vat_tu": query_df(
            """SELECT g.ma_lo, l.ma_vat_tu, l.ma_ncc, g.so_luong, g.thoi_diem
               FROM giao_dich_kho g
               JOIN lo_vat_tu l ON l.ma_lo = g.ma_lo
               WHERE g.ma_lsx = ?
               ORDER BY g.id""",
            (ma_lsx,),
        ),
        "kiem_tra": query_df(
            "SELECT * FROM kiem_tra_chat_luong WHERE ma_lsx = ? ORDER BY id",
            (ma_lsx,),
        ),
        "dung_may": query_df(
            "SELECT * FROM dung_may WHERE ma_lsx = ? ORDER BY id",
            (ma_lsx,),
        ),
        "trang_thai": query_df(
            "SELECT * FROM lich_su_trang_thai WHERE ma_lsx = ? ORDER BY id",
            (ma_lsx,),
        ),
    }


def trace_lot(ma_lo: str) -> pd.DataFrame:
    """Truy xuất ngược: lô vật tư đã dùng cho những lệnh, đơn hàng, khách hàng nào."""
    return query_df(
        """SELECT DISTINCT g.ma_lsx, l.ma_dh, d.ma_kh, k.ten_kh, l.trang_thai
           FROM giao_dich_kho g
           JOIN lenh_san_xuat l ON l.ma_lsx = g.ma_lsx
           JOIN don_hang d ON d.ma_dh = l.ma_dh
           JOIN khach_hang k ON k.ma_kh = d.ma_kh
           WHERE g.ma_lo = ?
           ORDER BY g.ma_lsx""",
        (ma_lo,),
    )
