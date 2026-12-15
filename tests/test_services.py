import pytest
from db.database import query_df, fetch_one
from services import planning as P
from services import execution as X
from services import quality as Q
from services import equipment as E

T0 = "2026-11-09 08:00:00"


def released_order(ma_dh="DH-2611-001"):
    m = P.create_work_order(ma_dh, T0)
    plan, _ = P.schedule_orders("EDD", "2026-11-10")
    P.save_schedule(plan)
    P.auto_assign(m, "CA1", "2026-11-10")
    P.release_order(m, T0)
    return m


# KT-01: Tạo lệnh sản xuất từ đơn hàng; đơn đổi trạng thái; không lập lệnh hai lần
def test_create_work_order(db):
    m = P.create_work_order("DH-2611-001", T0)
    assert m == "LSX-261109-01"
    dh = fetch_one("SELECT trang_thai FROM don_hang WHERE ma_dh = 'DH-2611-001'")
    assert dh["trang_thai"] == "đã lập lệnh"
    with pytest.raises(ValueError):
        P.create_work_order("DH-2611-001", T0)


# KT-02: Chặn chuyển trạng thái không hợp lệ (Mới tạo -> Hoàn thành)
def test_invalid_transition(db):
    m = P.create_work_order("DH-2611-001", T0)
    with pytest.raises(ValueError):
        P.change_status(m, P.HOAN_THANH, T0)


# KT-03: Nhu cầu vật tư VT-001 = 2.47 * 1.03 * 60 = 152.646 kg
def test_material_requirements(db):
    m = P.create_work_order("DH-2611-001", T0)
    req = P.material_requirements(m).set_index("ma_vat_tu")
    assert req.loc["VT-001", "can"] == pytest.approx(2.47 * 1.03 * 60, abs=1e-3)
    assert req.loc["VT-001", "thieu"] == 0


# KT-04: Quy tắc EDD không trễ hơn FIFO trên dữ liệu mẫu
def test_edd_vs_fifo(db):
    for d in query_df("SELECT ma_dh FROM don_hang ORDER BY ma_dh").ma_dh:
        P.create_work_order(d, T0)
    cmp = P.compare_rules("2026-11-10").set_index("quy_tac")
    assert cmp.loc["EDD", "tong_tre_phut"] <= cmp.loc["FIFO", "tong_tre_phut"]
    assert cmp.loc["EDD", "makespan_phut"] == pytest.approx(3670.0)
    assert cmp.loc["FIFO", "makespan_phut"] == pytest.approx(3750.0)


# KT-05: Một trạm không làm hai lệnh cùng lúc (không chồng lấn)
def test_no_overlap(db):
    for d in query_df("SELECT ma_dh FROM don_hang ORDER BY ma_dh").ma_dh:
        P.create_work_order(d, T0)
    plan, _ = P.schedule_orders("EDD", "2026-11-10")
    for _, g in plan.groupby("ma_tram"):
        g = g.sort_values("start_min")
        starts = g["start_min"].iloc[1:].values
        prev_ends = g["end_min"].iloc[:-1].values
        assert all(s >= e for s, e in zip(starts, prev_ends))


# KT-06: Không phân công công nhân thiếu kỹ năng ở trạm
def test_assign_skill(db):
    m = P.create_work_order("DH-2611-001", T0)
    with pytest.raises(ValueError):
        P.assign_worker(m, "T3", "NV-001", "CA1", "2026-11-10")


# KT-07: Phải làm đúng thứ tự trạm T1 -> T5
def test_station_order(db):
    m = released_order()
    with pytest.raises(ValueError):
        X.start_operation(m, "T2", "2026-11-10 06:00:00")


# KT-08: Xuất vật tư lô nhập sớm nhất (FIFO) và truy xuất ngược thấy lệnh
def test_issue_fifo_and_trace(db):
    m = released_order()
    X.start_operation(m, "T1", "2026-11-10 06:00:00")
    traced = X.trace_lot("LOT-261101-01")
    assert m in traced["ma_lsx"].values
    lot = fetch_one("SELECT so_luong_con FROM lo_vat_tu WHERE ma_lo = 'LOT-261101-01'")
    assert lot["so_luong_con"] == pytest.approx(1000.0 - 152.646, abs=1e-3)


# KT-09: Đạt + lỗi <= số lượng vào; trạm cuối hoàn thành lệnh (đạt 55, lỗi 5)
def test_finish_and_complete(db):
    m = released_order()
    ts_list = [
        ("T1", "2026-11-10 06:00:00", "2026-11-10 08:05:00", 59, 1),
        ("T2", "2026-11-10 08:05:00", "2026-11-10 14:25:00", 58, 1),
        ("T3", "2026-11-10 14:25:00", "2026-11-10 19:30:00", 57, 1),
        ("T4", "2026-11-10 19:30:00", "2026-11-10 23:30:00", 56, 1),
        ("T5", "2026-11-10 23:30:00", "2026-11-11 02:30:00", 55, 1),
    ]
    # Kiểm tra chặn đạt + lỗi > vào ở T1
    log1 = X.start_operation(m, "T1", ts_list[0][1])
    with pytest.raises(ValueError):
        X.finish_operation(log1, 60, 1, ts_list[0][2])
    X.finish_operation(log1, ts_list[0][3], ts_list[0][4], ts_list[0][2])

    for s, t_start, t_end, dat, loi in ts_list[1:]:
        lid = X.start_operation(m, s, t_start)
        X.finish_operation(lid, dat, loi, t_end)

    lsx = fetch_one("SELECT trang_thai, so_luong_dat, so_luong_loi FROM lenh_san_xuat WHERE ma_lsx = ?", (m,))
    assert lsx["trang_thai"] == P.HOAN_THANH
    assert lsx["so_luong_dat"] == 55
    assert lsx["so_luong_loi"] == 5


# KT-10: Có lỗi bắt buộc phải có mã lỗi; Pareto cộng đúng
def test_inspection_rules(db):
    m = released_order()
    with pytest.raises(ValueError):
        Q.record_inspection(m, "T2", 10, 9, ma_loi=None, so_luong_loi=1)
    Q.record_inspection(m, "T2", 10, 8, ma_loi="L-03", so_luong_loi=2)
    Q.record_inspection(m, "T2", 10, 9, ma_loi="L-03", so_luong_loi=1)
    Q.record_inspection(m, "T3", 10, 9, ma_loi="L-04", so_luong_loi=1)
    p = Q.pareto_defects().set_index("ma_loi")
    assert p.loc["L-03", "so_luong"] == 3
    assert p.loc["L-04", "so_luong"] == 1
    assert p.loc["L-04", "ty_le_tich_luy"] == pytest.approx(1.0)


# KT-11: OEE tính tay khớp với hàm calc_oee (Bảng 6.29)
def test_oee(db):
    m = released_order()
    log = X.start_operation(m, "T1", "2026-11-10 06:00:00")
    X.finish_operation(log, 59, 1, "2026-11-10 08:30:00")  # 150 phút
    E.record_downtime("TB-01", "2026-11-10 07:00:00", "2026-11-10 07:30:00", "D-01", m)
    o = E.calc_oee("T1", "2026-11-10 06:00:00", "2026-11-10 08:30:00")
    assert o["A"] == pytest.approx(0.8)          # 120 / 150
    assert o["P"] == pytest.approx(1.0)          # 60 * 2 / 120
    assert o["OEE"] == pytest.approx(0.8 * 59 / 60, abs=1e-4)
