"""Tests for request correlation and context cleanup."""

import asyncio
import json
import logging
import re

import pytest
import structlog
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import Response

from app.main import app, request_id_middleware


@pytest.mark.parametrize("request_id", ["id_123-ABC", "A" * 64])
def test_valid_request_id_is_returned_and_logged(
    request_id: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="app"):
        with TestClient(app) as client:
            response = client.get(
                "/devices/missing", headers={"X-Request-ID": request_id}
            )
    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == request_id
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name.startswith("app.")
    ]
    assert len(events) == 1
    assert events[0]["event"] == "domain_error"
    assert events[0]["error_type"] == "DeviceNotFoundError"
    assert events[0]["request_id"] == request_id


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-Request-ID": ""},
        {"X-Request-ID": "A" * 65},
        {"X-Request-ID": "invalid value"},
        {"X-Request-ID": "invalid.secret"},
        [("X-Request-ID", "first"), ("X-Request-ID", "second")],
    ],
)
def test_invalid_or_missing_request_id_is_replaced(
    headers: dict[str, str] | list[tuple[str, str]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="app"):
        with TestClient(app) as client:
            response = client.get("/devices/missing", headers=headers)
    request_id = response.headers["X-Request-ID"]
    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    event = next(
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name.startswith("app.")
    )
    assert event["request_id"] == request_id


def test_context_is_cleared_after_exception() -> None:
    async def run() -> None:
        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/",
                "headers": [(b"x-request-id", b"safe-id")],
            }
        )
        structlog.contextvars.bind_contextvars(stale="secret")

        async def fail(request: Request) -> Response:
            assert structlog.contextvars.get_contextvars() == {"request_id": "safe-id"}
            raise RuntimeError("request failed")

        with pytest.raises(RuntimeError, match="request failed"):
            await request_id_middleware(request, fail)
        assert structlog.contextvars.get_contextvars() == {}

    asyncio.run(run())
