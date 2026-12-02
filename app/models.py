from datetime import datetime
from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict


DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


class DeviceCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "device_id": "RTR-101",
                    "name": "Branch Router",
                    "device_type": "router",
                    "ip_address": "192.168.10.1",
                    "status": "online",
                }
            ]
        },
    )

    device_id: str
    name: str
    device_type: DeviceType
    ip_address: IPv4Address
    status: DeviceStatus = "online"


class DeviceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str
    name: str
    device_type: DeviceType
    ip_address: IPv4Address
    status: DeviceStatus


class DeviceSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[DeviceType]


class DeviceProbeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str
    reachable: bool
    simulated: bool


class StatusUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"status": "offline"}]},
    )

    status: DeviceStatus


class AlertResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str
    message: str
    timestamp: datetime