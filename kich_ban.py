"""Phân tích và so sánh 5 kịch bản KB0–KB4 (Bảng 6.34) trên dữ liệu hiện hành."""
import pandas as pd
from db import database as db
from services import planning as P
from services import quality as Q
from services import equipment as E
from services import kpi as K
from simulator import station_sim as S


def run_scenario(name: str, rule: str = "EDD", breakdown_prob: float = 0.25,
                 defect_overrides: dict = None, csv_dir=None) -> dict:
    db.reset_db(csv_dir=csv_dir)
    T0 = "2026-11-09 08:00:00"
    for d in db.query_df("SELECT ma_dh FROM don_hang ORDER BY ma_dh").ma_dh:
        P.create_work_order(d, T0)
    plan, _ = P.schedule_orders(rule, "2026-11-10")
    P.save_schedule(plan)
    for m in db.query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY uu_tien").ma_lsx:
        P.auto_assign(m, "CA1", "2026-11-10")
        P.release_order(m, T0)

    old_bp = S.BREAKDOWN_PROB
    old_dp = dict(S.DEFECT_PROB)
    try:
        S.BREAKDOWN_PROB = breakdown_prob
        if defect_overrides:
            S.DEFECT_PROB.update(defect_overrides)
        S.simulate_released("2026-11-10 06:00:00", seed=1)
    finally:
        S.BREAKDOWN_PROB = old_bp
        S.DEFECT_PROB = old_dp

    k = K.kpi_summary()
    tu, den = E.production_window()
    oee_df = E.oee_all(tu, den).set_index("ma_tram")
    dm = E.downtime_summary()
    alerts = Q.quality_alerts(0.05)
    return {
        "kich_ban": name,
        "ket_thuc_cuoi": den,
        "thanh_pham_dat": k["thanh_pham_dat"],
        "ty_le_loi_pct": round(k["ty_le_loi"] * 100, 2),
        "giao_dung_han_pct": round((k["ty_le_dung_han"] or 0) * 100, 1),
        "lead_time_tb_phut": k["lead_time_tb_phut"],
        "tong_dung_may_phut": round(float(dm["phut"].sum()), 1) if not dm.empty else 0.0,
        "oee_T2": oee_df.loc["T2", "OEE"],
        "oee_T4": oee_df.loc["T4", "OEE"],
        "canh_bao_cl": ", ".join(alerts["ma_tram"].tolist()) if not alerts.empty else "không",
    }


def main(csv_dir=None):
    rows = [
        run_scenario("KB0 (EDD)", rule="EDD", csv_dir=csv_dir),
        run_scenario("KB1 (FIFO)", rule="FIFO", csv_dir=csv_dir),
        run_scenario("KB2 (SPT)", rule="SPT", csv_dir=csv_dir),
        run_scenario("KB3 (hỏng 75%)", rule="EDD", breakdown_prob=0.75, csv_dir=csv_dir),
        run_scenario("KB4 (lỗi nút cổ chai 8%)", rule="EDD", defect_overrides={"T4": 0.08, "T2": 0.08}, csv_dir=csv_dir),
    ]
    df = pd.DataFrame(rows)
    print(df.to_string(index=False))
    return df


if __name__ == "__main__":
    main()
