import pandas as pd
from db.database import query_df


def get_stock() -> pd.DataFrame:
    """Tồn kho hiện tại của từng vật tư = tổng so_luong_con các lô; đánh dấu dưới mức tối thiểu."""
    df = query_df("""
        SELECT v.ma_vat_tu, v.ten_vat_tu, v.don_vi, v.ton_toi_thieu,
               COALESCE(SUM(l.so_luong_con), 0) AS ton_hien_tai
        FROM vat_tu v
        LEFT JOIN lo_vat_tu l ON l.ma_vat_tu = v.ma_vat_tu
        GROUP BY v.ma_vat_tu
        ORDER BY v.ma_vat_tu
    """)
    df["duoi_muc_toi_thieu"] = df["ton_hien_tai"] < df["ton_toi_thieu"]
    return df


def get_stock_pandas() -> pd.DataFrame:
    """Tính tồn kho bằng pandas (Bài tập thực hành 4) cho kết quả tương đương get_stock()."""
    vt = query_df("SELECT ma_vat_tu, ten_vat_tu, don_vi, ton_toi_thieu FROM vat_tu")
    lo = query_df("SELECT ma_vat_tu, so_luong_con FROM lo_vat_tu")
    ton = lo.groupby("ma_vat_tu", as_index=False)["so_luong_con"].sum().rename(
        columns={"so_luong_con": "ton_hien_tai"}
    )
    df = vt.merge(ton, on="ma_vat_tu", how="left")
    df["ton_hien_tai"] = df["ton_hien_tai"].fillna(0.0)
    df["duoi_muc_toi_thieu"] = df["ton_hien_tai"] < df["ton_toi_thieu"]
    return df.sort_values("ma_vat_tu").reset_index(drop=True)


def validate_master_data() -> pd.DataFrame:
    """Kiểm tra logic nghiệp vụ mà khóa ngoại không bắt được. Trả về DataFrame các vấn đề."""
    issues = []
    n_tram = int(query_df("SELECT COUNT(*) AS n FROM tram")["n"][0])

    # (1) Quy trình: mỗi sản phẩm có đủ số công đoạn bằng số trạm
    for r in query_df("""
        SELECT s.ma_san_pham, COUNT(q.thu_tu) AS n
        FROM san_pham s
        LEFT JOIN quy_trinh q ON q.ma_san_pham = s.ma_san_pham
        GROUP BY s.ma_san_pham
        ORDER BY s.ma_san_pham
    """).itertuples():
        if r.n == 0:
            issues.append(("Quy trình", r.ma_san_pham, "Sản phẩm chưa có quy trình công nghệ"))
        elif r.n != n_tram:
            issues.append(("Quy trình", r.ma_san_pham, f"Quy trình có {r.n} công đoạn, dây chuyền có {n_tram} trạm"))

    # (2) BOM: sản phẩm có ít nhất 1 dòng định mức vật tư
    for r in query_df("""
        SELECT s.ma_san_pham
        FROM san_pham s
        WHERE NOT EXISTS (SELECT 1 FROM bom b WHERE b.ma_san_pham = s.ma_san_pham)
        ORDER BY s.ma_san_pham
    """).itertuples():
        issues.append(("BOM", r.ma_san_pham, "Sản phẩm chưa có định mức vật tư"))

    # (3) Nhân lực: mỗi trạm có ít nhất 1 công nhân thành thạo mức >= 2
    for r in query_df("""
        SELECT t.ma_tram
        FROM tram t
        WHERE NOT EXISTS (
            SELECT 1 FROM ky_nang k
            WHERE k.ma_tram = t.ma_tram AND k.muc_thanh_thao >= 2
        )
        ORDER BY t.ma_tram
    """).itertuples():
        issues.append(("Nhân lực", r.ma_tram, "Không có công nhân thành thạo (mức 2 trở lên)"))

    # (4) Tồn kho: tồn hiện tại >= tồn tối thiểu
    for r in get_stock().itertuples():
        if r.duoi_muc_toi_thieu:
            issues.append((
                "Tồn kho",
                r.ma_vat_tu,
                f"Tồn {r.ton_hien_tai:g} dưới mức tối thiểu {r.ton_toi_thieu:g}",
            ))

    # (5) Thiết bị (mở rộng Bài tập 5): cảnh báo nếu thiếu chu kỳ bảo trì
    for r in query_df("""
        SELECT ma_tb FROM thiet_bi
        WHERE chu_ky_bao_tri_gio IS NULL OR chu_ky_bao_tri_gio <= 0
        ORDER BY ma_tb
    """).itertuples():
        issues.append(("Thiết bị", r.ma_tb, "Thiếu chu kỳ bảo trì giờ"))

    return pd.DataFrame(issues, columns=["nhom", "doi_tuong", "van_de"])
