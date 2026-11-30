"""Tests for the shared asynchronous probe simulation."""

import asyncio
from unittest.mock import AsyncMock

import pytest

from app.services.probe import simulate_device_probe


def test_simulated_probe_uses_async_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    sleep = AsyncMock()
    monkeypatch.setattr("app.services.probe.asyncio.sleep", sleep)

    result = asyncio.run(simulate_device_probe("PROBE-1"))

    assert result == {"device_id": "PROBE-1", "reachable": True, "simulated": True}
    sleep.assert_awaited_once_with(0.2)
