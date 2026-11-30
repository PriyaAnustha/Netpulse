"""Tests for database setup and request transaction handling."""

from pathlib import Path
from typing import Annotated
from unittest.mock import Mock

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session, sessionmaker

import app.db.database as database
import app.main as main_module
from app.db.database import Base, get_session
from app.db.models import DeviceRow


def test_get_session_commits_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    session = Mock()
    monkeypatch.setattr(database, "SessionLocal", Mock(return_value=session))

    dependency = get_session()
    assert next(dependency) is session
    with pytest.raises(StopIteration):
        next(dependency)

    session.commit.assert_called_once_with()
    session.rollback.assert_not_called()
    session.close.assert_called_once_with()


@pytest.mark.parametrize("during_commit", [False, True])
def test_get_session_rolls_back_and_closes_on_exception(
    monkeypatch: pytest.MonkeyPatch, during_commit: bool
) -> None:
    session = Mock()
    monkeypatch.setattr(database, "SessionLocal", Mock(return_value=session))
    error = RuntimeError("transaction failed")
    dependency = get_session()
    next(dependency)

    if during_commit:
        session.commit.side_effect = error
        with pytest.raises(RuntimeError, match="transaction failed"):
            next(dependency)
        session.commit.assert_called_once_with()
    else:
        with pytest.raises(RuntimeError, match="transaction failed"):
            dependency.throw(error)
        session.commit.assert_not_called()

    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_startup_creates_expected_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'startup.db'}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(main_module, "engine", engine)
    session_factory = Mock(wraps=sessionmaker(bind=engine))
    monkeypatch.setattr(database, "SessionLocal", session_factory)

    try:
        with TestClient(main_module.app) as client:
            assert client.get("/health").json() == {"status": "ok"}
            inspector = inspect(engine)
            assert set(inspector.get_table_names()) == {"devices", "alerts"}
            assert {column["name"] for column in inspector.get_columns("devices")} == {
                "device_id", "name", "device_type", "ip_address", "status"
            }
            assert {column["name"] for column in inspector.get_columns("alerts")} == {
                "id", "device_id", "message", "timestamp"
            }
            session_factory.assert_called_once_with()
    finally:
        engine.dispose()


def test_app_session_commit_failure_prevents_success_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = Mock()
    session.commit.side_effect = RuntimeError("commit failed")
    monkeypatch.setattr(database, "SessionLocal", Mock(return_value=session))

    client = TestClient(main_module.app, raise_server_exceptions=False)
    assert client.get("/health").status_code == 500
    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_function_scoped_session_commits_before_response(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'transactions.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", session_factory)
    test_app = FastAPI()

    @test_app.post("/devices/{device_id}")
    def add_device(
        device_id: str,
        session: Annotated[Session, Depends(get_session, scope="function")],
    ) -> dict[str, str]:
        session.add(
            DeviceRow(
                device_id=device_id,
                name="Router",
                device_type="router",
                ip_address="192.0.2.1",
                status="online",
            )
        )
        return {"device_id": device_id}

    try:
        with TestClient(test_app, raise_server_exceptions=False) as client:
            assert client.post("/devices/one").status_code == 200
            assert client.post("/devices/one").status_code == 500
        with session_factory() as session:
            assert len(session.scalars(select(DeviceRow)).all()) == 1
    finally:
        engine.dispose()
