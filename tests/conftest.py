import os
import pytest


@pytest.fixture
def db(tmp_path, monkeypatch):
    """Mỗi ca kiểm thử dùng một CSDL mới nạp từ bộ CSV mẫu cố định tests/csv_mau."""
    monkeypatch.setenv("MES_DB", str(tmp_path / "test.db"))
    from db.database import reset_db
    reset_db(csv_dir=os.path.join(os.path.dirname(os.path.abspath(__file__)), "csv_mau"))
    return tmp_path
