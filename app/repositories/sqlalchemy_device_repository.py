"""SQLAlchemy data access for devices and alerts."""

from sqlalchemy import literal_column, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate


class SQLAlchemyDeviceRepository:
    """Store devices and alerts in the caller's database transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def _find_device(self, device_id: str) -> DeviceRow | None:
        return self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )

    @staticmethod
    def _device_response(row: DeviceRow) -> DeviceResponse:
        return DeviceResponse.model_validate(row, from_attributes=True)

    def add_device(self, device: DeviceCreate) -> DeviceResponse:
        row = self._find_device(device.device_id)
        if row is None:
            row = DeviceRow(**device.model_dump())
            self._session.add(row)
        else:
            row.name = device.name
            row.device_type = device.device_type
            row.ip_address = device.ip_address
            row.status = device.status
        return self._device_response(row)

    def list_devices(self) -> list[DeviceResponse]:
        rows = self._session.scalars(select(DeviceRow).order_by(literal_column("rowid")))
        return [self._device_response(row) for row in rows]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        row = self._find_device(device_id)
        return self._device_response(row) if row is not None else None

    def update_status(
        self, device_id: str, update: StatusUpdate
    ) -> DeviceResponse | None:
        row = self._find_device(device_id)
        if row is None:
            return None
        row.status = update.status
        return self._device_response(row)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        self._session.add(AlertRow(**alert.model_dump()))
        return alert.model_copy(deep=True)

    def list_alerts(self) -> list[AlertResponse]:
        rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id))
        return [AlertResponse.model_validate(row, from_attributes=True) for row in rows]

    def replace_device(
        self, device_id: str, device: DeviceCreate
    ) -> DeviceResponse | None:
        row = self._find_device(device_id)
        if row is None:
            return None
        if device.device_id != device_id:
            raise ValueError("device_id in request must match the path")
        row.name = device.name
        row.device_type = device.device_type
        row.ip_address = device.ip_address
        row.status = device.status
        return self._device_response(row)

    def delete_device(self, device_id: str) -> bool:
        row = self._find_device(device_id)
        if row is None:
            return False
        self._session.delete(row)
        return True
