"""Fixtures for isolated SQLite-backed tests."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

import app.db.database as database
import app.main as main_module
from app.db.database import Base, get_session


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


@pytest.fixture
def overridden_client(
    sqlite_sessions: sessionmaker[Session],
) -> Iterator[TestClient]:
    """Run requests with the route dependency overridden to use test sessions."""
    def override_get_session() -> Iterator[Session]:
        session = sqlite_sessions()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    main_module.app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(main_module.app) as client:
            yield client
    finally:
        main_module.app.dependency_overrides.clear()
