"""Fixtures for isolated SQLite-backed tests."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

import app.db.database as database
import app.main as main_module
from app.db.database import Base


@pytest.fixture
def sqlite_engine(tmp_path: Path) -> Iterator[Engine]:
    """Create and dispose a fresh database for one test."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    try:
        Base.metadata.create_all(bind=engine)
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def sqlite_sessions(sqlite_engine: Engine) -> sessionmaker[Session]:
    """Provide independent sessions against the test database."""
    return sessionmaker(bind=sqlite_engine)


@pytest.fixture(autouse=True)
def isolate_app_database(
    sqlite_engine: Engine,
    sqlite_sessions: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Prevent app startup and request dependencies from using the normal database."""
    monkeypatch.setattr(main_module, "engine", sqlite_engine)
    monkeypatch.setattr(database, "SessionLocal", sqlite_sessions)
