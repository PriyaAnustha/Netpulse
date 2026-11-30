"""Service contract tests against a temporary SQLite database."""

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.models import DeviceCreate, StatusUpdate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


def test_service_operations_persist_across_sessions(
    sqlite_sessions: sessionmaker[Session],
) -> None:
    with sqlite_sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device_summary().model_dump() == {
            "total_devices": 0,
            "online_count": 0,
            "offline_count": 0,
            "device_types": [],
        }
        for device_id, device_type in [
            ("switch-1", "switch"),
            ("router-1", "router"),
            ("router-2", "router"),
        ]:
            service.register(
                DeviceCreate.model_validate(
                    {
                        "device_id": device_id,
                        "name": device_id,
                        "device_type": device_type,
                        "ip_address": "192.0.2.10",
                    }
                )
            )
        with pytest.raises(DeviceAlreadyExistsError):
            service.register(
                DeviceCreate(
                    device_id="router-1",
                    name="Duplicate",
                    device_type="router",
                    ip_address="192.0.2.11",
                )
            )
        with pytest.raises(DeviceNotFoundError):
            service.get_device("missing")
        with pytest.raises(DeviceNotFoundError):
            service.update_status("missing", StatusUpdate(status="offline"))
        assert service.update_status(
            "router-1", StatusUpdate(status="offline")
        ).status == "offline"
        service.update_status("router-1", StatusUpdate(status="offline"))
        assert len(service.list_alerts()) == 1

    with sqlite_sessions() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get_device("router-1").status == "offline"
        assert len(service.list_devices()) == 3
        assert service.get_device_summary().model_dump() == {
            "total_devices": 3,
            "online_count": 2,
            "offline_count": 1,
            "device_types": ["router", "switch"],
        }
        alerts = service.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == "router-1"
