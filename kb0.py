"""Chạy kịch bản chuẩn KB0 (EDD, 2026-11-10 06:00:00, seed=1) trên bộ dữ liệu hiện hành."""
from db import database as db
from services import planning as P
from services import kpi as K
from services import quality as Q
from services import equipment as E
from simulator import station_sim as S


def run_kb0(csv_dir=None):
    db.reset_db(csv_dir=csv_dir)
    T0 = "2026-11-09 08:00:00"
    for d in db.query_df("SELECT ma_dh FROM don_hang ORDER BY ma_dh").ma_dh:
        P.create_work_order(d, T0)
    plan, _ = P.schedule_orders("EDD", "2026-11-10")
    P.save_schedule(plan)
    for m in db.query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY uu_tien").ma_lsx:
        P.auto_assign(m, "CA1", "2026-11-10")
        P.release_order(m, T0)
    ev = S.simulate_released("2026-11-10 06:00:00", seed=1)
    first_lsx = db.query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY uu_tien LIMIT 1")["ma_lsx"].iloc[0]
    print(f"Lệnh đầu tiên ({first_lsx}):", ev[first_lsx])
    print("KPI:", K.kpi_summary())
    print("\nPareto lỗi:\n", Q.pareto_defects())
    tu, den = E.production_window()
    print("\nOEE 5 trạm:\n", E.oee_all(tu, den))


if __name__ == "__main__":
    run_kb0()
