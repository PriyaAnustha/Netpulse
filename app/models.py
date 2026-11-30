"""Pydantic models for device API requests and responses."""

import ipaddress
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


class DeviceFields(BaseModel):
    """Fields shared by device creation and response models."""

    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    device_type: DeviceType
    ip_address: str
    status: DeviceStatus = "online"

    @field_validator("ip_address")
    @classmethod
    def validate_ipv4(cls, value: str) -> str:
        """Reject values that are not valid IPv4 addresses."""
        ipaddress.IPv4Address(value)
        return value


class DeviceCreate(DeviceFields):
    """Request body used to register a device."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "device_id": "DEV-101",
                    "name": "blr-router-01",
                    "device_type": "router",
                    "ip_address": "192.0.2.10",
                    "status": "online",
                }
            ]
        },
    )


class DeviceResponse(DeviceFields):
    """Device representation returned by the API."""


class DeviceSummaryResponse(BaseModel):
    """Aggregated counts and device types."""

    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[DeviceType]


class StatusUpdate(BaseModel):
    """Request body for updating a device's online status."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"status": "offline"}]},
    )

    status: DeviceStatus


class AlertResponse(BaseModel):
    """Alert associated with a device."""

    device_id: str
    message: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class HealthResponse(BaseModel):
    """Health-check response."""

    status: Literal["ok"]
