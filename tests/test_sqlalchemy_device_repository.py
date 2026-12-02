from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session

from app.dependencies import get_device_service
from app.db import database
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def repository_context(
    tmp_path: Path,
) -> Iterator[tuple[SQLAlchemyDeviceRepository, Session, Engine]]:
    database_path = tmp_path / "repository-test.db"
    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    session = Session(engine)
    try:
        yield SQLAlchemyDeviceRepository(session), session, engine
    finally:
        session.close()
        engine.dispose()


def make_device(
    device_id: str = "RTR-101",
    device_type: str = "router",
    status: str = "online",
) -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name="Branch Router",
        device_type=device_type,
        ip_address="192.168.10.1",
        status=status,
    )


def test_add_list_and_get_device(repository_context) -> None:
    repository, session, engine = repository_context
    added = repository.add_device(make_device())

    with Session(engine) as observer:
        assert observer.scalar(select(DeviceRow)) is None

    session.commit()
    found = repository.get_device("RTR-101")
    devices = repository.list_devices()

    assert added.device_id == "RTR-101"
    assert found == added
    assert devices == [added]


def test_update_status_and_missing_device(repository_context) -> None:
    repository, _, _ = repository_context
    repository.add_device(make_device())

    updated = repository.update_status("RTR-101", "offline")

    assert updated is not None
    assert updated.status == "offline"
    assert repository.update_status("missing", "offline") is None


def test_service_dependency_uses_sqlalchemy_repository(repository_context) -> None:
    _, session, _ = repository_context
    service = get_device_service(session)

    service.register(make_device())

    assert session.scalar(select(DeviceRow)).device_id == "RTR-101"


def test_sqlite_summary_duplicate_and_missing_device_rules(
    repository_context,
) -> None:
    repository, _, _ = repository_context
    service = DeviceService(repository)

    empty_summary = service.get_device_summary()
    assert empty_summary.total_devices == 0
    assert empty_summary.device_types == []

    service.register(make_device("RTR-101", "router", "online"))
    service.register(make_device("SW-102", "switch", "offline"))
    summary = service.get_device_summary()

    assert summary.total_devices == 2
    assert summary.online_count == 1
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device("RTR-101"))
    with pytest.raises(DeviceNotFoundError):
        service.get_device("missing")


def test_sqlite_alert_rule_creates_only_one_transition_alert(
    repository_context,
) -> None:
    repository, _, _ = repository_context
    service = DeviceService(repository)
    service.register(make_device("OFF-101", status="offline"))
    assert service.list_alerts() == []

    service.register(make_device("RTR-101"))
    service.update_status("RTR-101", "offline")
    service.update_status("RTR-101", "offline")

    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"
    assert alerts[0].timestamp.tzinfo is not None


def test_device_and_alert_persist_across_sessions(repository_context) -> None:
    repository, session, engine = repository_context
    repository.add_device(make_device())
    repository.save_alert(
        AlertResponse(
            device_id="RTR-101",
            message="Persisted test alert",
            timestamp=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
        )
    )
    session.commit()

    with Session(engine) as new_session:
        new_repository = SQLAlchemyDeviceRepository(new_session)
        assert new_repository.get_device("RTR-101") is not None
        assert len(new_repository.list_alerts()) == 1


def test_failed_request_rolls_back_status_and_alert_together(
    repository_context, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository, setup_session, engine = repository_context
    repository.add_device(make_device())
    setup_session.commit()

    monkeypatch.setattr(database, "SessionLocal", lambda: Session(engine))
    unit_of_work = database.get_session()
    session = next(unit_of_work)
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    service.update_status("RTR-101", "offline")
    session.flush()

    assert service.get_device("RTR-101").status == "offline"
    assert len(service.list_alerts()) == 1
    with pytest.raises(RuntimeError, match="injected failure"):
        unit_of_work.throw(RuntimeError("injected failure"))

    with Session(engine) as verify_session:
        persisted_device = verify_session.get(DeviceRow, "RTR-101")
        persisted_alerts = verify_session.scalars(select(AlertRow)).all()
        assert persisted_device is not None
        assert persisted_device.status == "online"
        assert persisted_alerts == []


def test_save_and_list_alerts_preserves_utc_timestamp(repository_context) -> None:
    repository, _, _ = repository_context
    alert = AlertResponse(
        device_id="RTR-101",
        message="Device RTR-101 transitioned from online to offline.",
        timestamp=datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc),
    )

    saved = repository.save_alert(alert)
    listed = repository.list_alerts()

    assert saved == alert
    assert listed == [alert]
    assert listed[0].timestamp.tzinfo is not None