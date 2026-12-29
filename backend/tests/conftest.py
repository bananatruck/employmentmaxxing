import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def fresh_database(tmp_path, monkeypatch):
    """Every test gets its own empty database, never the one with your jobs in it."""
    import database

    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "jobs.db"))
    database.init_db()
