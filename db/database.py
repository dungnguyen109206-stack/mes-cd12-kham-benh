import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_DB = ROOT_DIR / "data" / "mes.db"
DEFAULT_CSV_DIR = ROOT_DIR / "data" / "csv"

MASTER_TABLES = [
    "san_pham",
    "tram",
    "thiet_bi",
    "nha_cung_cap",
    "vat_tu",
    "lo_vat_tu",
    "bom",
    "sop",
    "quy_trinh",
    "tieu_chuan_kiem_tra",
    "khach_hang",
    "don_hang",
    "ca_lam_viec",
    "nhan_vien",
    "ky_nang",
    "ma_loi",
    "nguyen_nhan_dung",
]

TRANSACTION_TABLES = [
    "lenh_san_xuat",
    "lich_su_trang_thai",
    "phan_cong",
    "nhat_ky_cong_doan",
    "kiem_tra_chat_luong",
    "dung_may",
    "phieu_bao_tri",
    "giao_dich_kho",
]

ALL_TABLES = MASTER_TABLES + TRANSACTION_TABLES


def _check_table(table: str):
    if table not in ALL_TABLES:
        raise ValueError(f"Bảng không hợp lệ: {table}")


def db_file() -> str:
    """Trả về đường dẫn CSDL SQLite (ưu tiên biến môi trường MES_DB)."""
    return os.environ.get("MES_DB", str(DEFAULT_DB))


def get_conn(db_path=None):
    """Mở kết nối SQLite, bật khóa ngoại, trả về hàng dạng dict."""
    path = str(db_path or db_file())
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(db_path=None):
    """Dùng: with transaction() as conn: ... Tự commit khi thành công, rollback khi lỗi."""
    conn = get_conn(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None):
    """Khởi tạo 25 bảng từ schema.sql."""
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with transaction(db_path) as conn:
        conn.executescript(sql)
        conn.execute("PRAGMA foreign_keys = ON")


def load_csv_folder(csv_dir=None, db_path=None) -> dict:
    """Nạp 17 tệp CSV dữ liệu nền theo đúng thứ tự MASTER_TABLES."""
    folder = Path(csv_dir or DEFAULT_CSV_DIR)
    counts = {}
    with transaction(db_path) as conn:
        for table in MASTER_TABLES:
            csv_path = folder / f"{table}.csv"
            if not csv_path.exists():
                counts[table] = 0
                continue
            df = pd.read_csv(csv_path, dtype=object)
            df = df.where(pd.notnull(df), None)
            cols = list(df.columns)
            col_str = ", ".join(cols)
            marks = ", ".join("?" for _ in cols)
            sql = f"INSERT INTO {table} ({col_str}) VALUES ({marks})"
            rows = [tuple(r) for r in df.itertuples(index=False, name=None)]
            if rows:
                conn.executemany(sql, rows)
            counts[table] = len(rows)
    return counts


def reset_db(csv_dir=None, db_path=None) -> dict:
    """Xóa sạch CSDL, tạo lại bảng từ schema.sql và nạp lại 17 tệp CSV."""
    path = Path(db_path or db_file())
    if path.exists():
        path.unlink()
    init_db(db_path=path)
    return load_csv_folder(csv_dir=csv_dir, db_path=path)


def query_df(sql: str, params=(), db_path=None) -> pd.DataFrame:
    """Chạy câu SELECT, trả về pandas DataFrame."""
    conn = get_conn(db_path)
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


def fetch_one(sql: str, params=(), db_path=None):
    """Đọc một dòng duy nhất, trả về dict hoặc None."""
    conn = get_conn(db_path)
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def execute(sql: str, params=(), db_path=None):
    """Thực thi một câu INSERT/UPDATE/DELETE và trả về lastrowid."""
    with transaction(db_path) as conn:
        cur = conn.execute(sql, params)
        return cur.lastrowid


def list_rows(table: str, db_path=None) -> pd.DataFrame:
    """Đọc toàn bộ các dòng của một bảng hợp lệ."""
    _check_table(table)
    return query_df(f"SELECT * FROM {table}", db_path=db_path)


def insert_row(table: str, data: dict, db_path=None):
    """Thêm một bản ghi vào bảng hợp lệ bằng truy vấn tham số hóa."""
    _check_table(table)
    cols = ", ".join(data.keys())
    marks = ", ".join("?" for _ in data)
    return execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", tuple(data.values()), db_path=db_path)


def update_row(table: str, key_col: str, key, data: dict, db_path=None):
    """Cập nhật bản ghi theo cột khóa."""
    _check_table(table)
    sets = ", ".join(f"{k} = ?" for k in data.keys())
    params = tuple(data.values()) + (key,)
    return execute(f"UPDATE {table} SET {sets} WHERE {key_col} = ?", params, db_path=db_path)


def delete_row(table: str, key_col: str, key, db_path=None):
    """Xóa bản ghi theo cột khóa."""
    _check_table(table)
    return execute(f"DELETE FROM {table} WHERE {key_col} = ?", (key,), db_path=db_path)
