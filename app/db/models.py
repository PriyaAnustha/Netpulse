"""SQLAlchemy models for devices and alerts."""

from datetime import datetime, timezone

from sqlalchemy import String
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from app.db.database import Base


class ISODateTime(TypeDecorator[datetime]):
    """Preserve datetime offsets when storing timestamps in SQLite."""

    impl = String
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> str | None:
        return value.isoformat() if value is not None else None

    def process_result_value(
        self, value: str | None, dialect: Dialect
    ) -> datetime | None:
        return datetime.fromisoformat(value) if value is not None else None


class DeviceRow(Base):
    """Stored device fields."""

    __tablename__ = "devices"

    device_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    device_type: Mapped[str] = mapped_column(String)
    ip_address: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="online")


class AlertRow(Base):
    """Stored alert fields and database identifier."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String)
    message: Mapped[str] = mapped_column(String)
    timestamp: Mapped[datetime] = mapped_column(
        ISODateTime(), default=lambda: datetime.now(timezone.utc)
    )
