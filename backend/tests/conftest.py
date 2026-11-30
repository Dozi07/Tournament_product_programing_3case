from __future__ import annotations

import os
from pathlib import Path

import pytest

TEST_DB = Path(__file__).resolve().parent / ".pytest.db"
os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{TEST_DB}"

from app.config import get_settings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import engine


@pytest.fixture(autouse=True)
def clean_database(tmp_path: Path):
    engine.dispose()
    TEST_DB.unlink(missing_ok=True)
    Base.metadata.create_all(engine)
    settings = get_settings()
    original_upload_dir = settings.upload_dir
    settings.upload_dir = tmp_path / "uploads"
    yield
    settings.upload_dir = original_upload_dir
    engine.dispose()
    TEST_DB.unlink(missing_ok=True)
