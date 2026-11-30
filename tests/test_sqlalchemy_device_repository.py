"""Tests for the SQLAlchemy implementation of the device repository."""

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base
from app.models import AlertResponse, DeviceCreate, StatusUpdate
from app.repositories.contracts import DeviceRepository
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    engine = create_engine(f"sqlite:///{tmp_path / 'repository.db'}")
    Base.metadata.create_all(engine)
    try:
        yield sessionmaker(bind=engine)
    finally:
        engine.dispose()


def device(device_id: str, name: str = "Router") -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name=name,
        device_type="router",
        ip_address="192.0.2.1",
    )


def test_device_operations_and_persistence(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        repository: DeviceRepository = SQLAlchemyDeviceRepository(session)
        first = repository.add_device(device("z"))
        first.name = "Changed returned copy"
        repository.add_device(device("a"))
        assert [row.device_id for row in repository.list_devices()] == ["z", "a"]
        fetched = repository.get_device("z")
        assert fetched is not None
        assert fetched.name == "Router"
        updated = repository.update_status("z", StatusUpdate(status="offline"))
        assert updated is not None
        assert updated.status == "offline"
        assert repository.update_status("missing", StatusUpdate(status="offline")) is None
        assert repository.replace_device("missing", device("other")) is None
        with pytest.raises(ValueError, match="device_id in request must match"):
            repository.replace_device("z", device("other"))
        replacement = repository.replace_device("z", device("z", "Replacement"))
        assert replacement is not None
        assert replacement.name == "Replacement"
        repository.add_device(device("z", "Overwrite"))
        assert [row.device_id for row in repository.list_devices()] == ["z", "a"]

    with sessions.begin() as session:
        repository = SQLAlchemyDeviceRepository(session)
        stored_device = repository.get_device("z")
        assert stored_device is not None
        assert stored_device.name == "Overwrite"
        assert repository.delete_device("a") is True
        assert repository.delete_device("missing") is False
        assert repository.get_device("a") is None

    with sessions() as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert [row.device_id for row in repository.list_devices()] == ["z"]


@pytest.mark.parametrize(
    "timestamp",
    [
        datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
        datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone(timedelta(hours=5, minutes=30))),
        datetime(2026, 1, 2, 3, 4, 5),
    ],
)
def test_alert_round_trip_preserves_timestamp_and_copy(
    sessions: sessionmaker[Session], timestamp: datetime
) -> None:
    alert = AlertResponse(device_id="z", message="Offline", timestamp=timestamp)
    with sessions.begin() as session:
        repository = SQLAlchemyDeviceRepository(session)
        saved = repository.save_alert(alert)
        saved.message = "Changed"
        assert repository.list_alerts() == [alert]

    with sessions() as session:
        stored = SQLAlchemyDeviceRepository(session).list_alerts()
        assert stored == [alert]
        assert stored[0].timestamp.isoformat() == timestamp.isoformat()


def test_service_alert_and_rollback_use_same_transaction(
    sessions: sessionmaker[Session],
) -> None:
    with sessions() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device("rollback"))
        service.update_status("rollback", StatusUpdate(status="offline"))
        assert len(service.list_alerts()) == 1
        session.rollback()

    with sessions() as session:
        repository = SQLAlchemyDeviceRepository(session)
        assert repository.list_devices() == []
        assert repository.list_alerts() == []

    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device("persist"))
        service.update_status("persist", StatusUpdate(status="offline"))
        service.update_status("persist", StatusUpdate(status="offline"))

    with sessions() as session:
        repository = SQLAlchemyDeviceRepository(session)
        stored_device = repository.get_device("persist")
        assert stored_device is not None
        assert stored_device.status == "offline"
        assert [alert.device_id for alert in repository.list_alerts()] == ["persist"]
