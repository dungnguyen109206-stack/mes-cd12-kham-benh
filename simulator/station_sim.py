import random
from datetime import timedelta
from db.database import query_df, fetch_one
from services.common import to_dt, to_str
from services import planning as P
from services import execution as X
from services import quality as Q
from services import equipment as E

BREAKDOWN_PROB = 0.25
DEFECT_PROB = {
    "T1": 0.01,
    "T2": 0.03,
    "T3": 0.02,
    "T4": 0.02,
    "T5": 0.01,
}
DOWNTIME_REASONS = ["D-01", "D-02", "D-03", "D-04"]


def simulate_released(start_ts: str, seed: int = 1) -> dict:
    """Mô phỏng tầng 1-2 ISA-95 cho toàn bộ các lệnh ở trạng thái Đã phát lệnh."""
    orders = query_df(
        """SELECT ma_lsx, ma_san_pham, so_luong_ke_hoach
           FROM lenh_san_xuat
           WHERE trang_thai = ?
           ORDER BY uu_tien, ma_lsx""",
        (P.DA_PHAT_LENH,),
    )
    if orders.empty:
        return {}

    stations = X.stations_in_order()
    base_dt = to_dt(start_ts)
    station_free = {s: base_dt for s in stations}
    tb_map = dict(query_df("SELECT ma_tram, ma_tb FROM thiet_bi").values)
    defects_by_station = {}
    for r in query_df("SELECT ma_loi, ma_tram_phat_sinh FROM ma_loi ORDER BY ma_loi").itertuples():
        defects_by_station.setdefault(r.ma_tram_phat_sinh, []).append(r.ma_loi)

    events = {}
    for idx, order in enumerate(orders.itertuples()):
        rng = random.Random(seed + idx)
        ma_lsx = order.ma_lsx
        route = P.get_routing(order.ma_san_pham).set_index("ma_tram")
        order_ready = base_dt
        log_events = []

        for s in stations:
            st_dt = max(order_ready, station_free[s])
            log_id = X.start_operation(ma_lsx, s, ts=to_str(st_dt))
            qty_in = X.input_quantity(ma_lsx, s)

            prep = route.loc[s, "thoi_gian_chuan_bi_phut"]
            prep = 0.0 if prep is None or (prep != prep) else float(prep)
            std = float(route.loc[s, "thoi_gian_chuan_phut"])
            factor = rng.uniform(1.00, 1.12)
            proc_min = prep + qty_in * std * factor

            downtime_min = 0
            if rng.random() < BREAKDOWN_PROB:
                downtime_min = rng.randint(10, 40)
                dm_start = st_dt + timedelta(minutes=proc_min * 0.4)
                dm_end = dm_start + timedelta(minutes=downtime_min)
                reason = rng.choice(DOWNTIME_REASONS)
                E.record_downtime(
                    tb_map[s],
                    to_str(dm_start),
                    to_str(dm_end),
                    reason,
                    ma_lsx=ma_lsx,
                    ghi_chu="Mô phỏng sự cố trạm",
                )

            end_dt = st_dt + timedelta(minutes=proc_min + downtime_min)
            p_def = DEFECT_PROB.get(s, 0.01)
            n_loi = sum(1 for _ in range(qty_in) if rng.random() < p_def)
            n_dat = qty_in - n_loi

            X.finish_operation(log_id, n_dat, n_loi, ts=to_str(end_dt))

            if n_loi > 0:
                codes = defects_by_station.get(s, [])
                ma_loi = rng.choice(codes) if codes else None
                if ma_loi:
                    Q.record_inspection(
                        ma_lsx, s, qty_in, n_dat,
                        ma_loi=ma_loi, so_luong_loi=n_loi,
                        ma_nv_qc="NV-013", ts=to_str(end_dt),
                    )

            station_free[s] = end_dt
            order_ready = end_dt
            if downtime_min > 0:
                log_events.append(f"{s} dừng máy {downtime_min} phút rồi xong {n_dat}/{n_loi}")
            else:
                log_events.append(f"{s} xong {n_dat} đạt {n_loi} lỗi")

        events[ma_lsx] = "; ".join(log_events)
    return events
