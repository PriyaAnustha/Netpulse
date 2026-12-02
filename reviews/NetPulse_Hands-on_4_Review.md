# NetPulse - Capstone Hands-on 4 Review

## Overview

This hands-on extends the completed Hands-on 3 application with structured JSON logging and request tracing. One safe request ID must connect middleware, route, service, and request-completion events without changing the existing API or SQLite behavior.

- **Duration:** 90-120 minutes
- **Level:** Beginner; incremental capstone
- **Tools:** Python 3.11+, FastAPI, structlog, SQLAlchemy, SQLite, pytest, HTTPX, Uvicorn, Swagger UI, and Git
- **Starting point:** The completed Hands-on 3 project in this same folder; do not create another application
- **Data safety:** Preserve `netpulse.db`; never log request bodies, credentials, tokens, or personal data

## Business Scenario

An engineer needs to investigate a failed device update across the HTTP request, route, service, and database workflow. Add searchable application events and a request ID that appears in both logs and the response. The ID must be validated before use, and logging must not expose sensitive information.

## Before You Begin

Confirm Hands-on 3 is working from the project root:

```bash
python -m pytest -q
```

Confirm these endpoints and behaviors remain available:

- `POST /devices`
- `GET /devices`
- `GET /devices/{device_id}`
- `PATCH /devices/{device_id}/status`
- `GET /alerts`
- `GET /health`
- `GET /devices/summary`
- `GET /devices/{device_id}/probe`

Keep the `DeviceRepository` protocol, SQLAlchemy persistence, `get_session()` transaction boundary, 201/404/409/422 responses, and online-to-offline alert rule unchanged. Do not add a new database, cloud monitoring, or OpenTelemetry. Use fresh device IDs during the walkthrough.

## Implementation Review

### 1. Preserve the Baseline and Add Standard Logging

- Inspect the current application, dependencies, exception handlers, and tests. Run the existing test suite and preserve the working state in Git before changing it.
- Add `app/logging_config.py` to configure named standard-library loggers once, with `INFO` as the application default.
- Keep Uvicorn's handlers. Do not repeatedly call `logging.basicConfig()` or add duplicate handlers.
- Add one safe `INFO` event when a device is registered and one `WARNING` when an unknown device is requested. Log only the event and safe `device_id`, not request bodies or secrets.
- Preserve response bodies, status codes, and exception handling.

Verify with `python -m pytest -q`, then register a fresh device and request an unknown ID. Expect the existing 201 and 404 responses alongside the corresponding log levels.

### 2. Configure Structlog JSON Events

- Add `structlog` to the existing `requirements.txt` and install the project dependencies.
- Configure structlog in `app/logging_config.py` to integrate with standard Python logging and render one JSON object per application event.
- Include `merge_contextvars`, `add_log_level`, an ISO timestamp processor, and `JSONRenderer` as the final renderer.
- Avoid duplicate handlers and duplicate log lines. Uvicorn startup and access messages may remain plain text.
- Use stable fields such as `event`, `level`, `timestamp`, and `device_id`. Replace free-form messages with events such as `device_registered` and `device_not_found`.

Verify a registration event is valid JSON and includes the event, level, timestamp, and safe device ID. Run the tests again.

### 3. Add Request-ID Middleware

- Add HTTP middleware in `app/main.py` or a dedicated request-ID middleware module.
- At request start, call `structlog.contextvars.clear_contextvars()`.
- Accept `X-Request-ID` only when it is a short safe value: 1-64 characters containing letters, digits, underscores, or hyphens. Otherwise generate `uuid.uuid4().hex`.
- Never log an unvalidated client-provided header. Bind the validated or generated ID with `structlog.contextvars.bind_contextvars(request_id=request_id)` before calling the next handler.
- Add the same value to the response's `X-Request-ID` header. Clear context in a `finally` block after the request.
- Preserve existing middleware ordering and API behavior.

Verify `/health` returns an `X-Request-ID`. Send a request with `X-Request-ID: lab-trace-101` and confirm the same safe value is returned.

### 4. Trace the Device Workflow

Use `structlog.get_logger()` in the existing device route and service modules. Add meaningful events at the workflow points:

- `device_registration_requested`
- `device_registered`
- `device_status_changed`
- `offline_alert_created`

Rely on `merge_contextvars` to attach the middleware-bound `request_id`. Do not generate IDs in routes, services, or repositories, and do not pass IDs through function parameters. Avoid logging every function call or emitting duplicate events for the same action.

Verify a fresh device registration and online-to-offline PATCH produce events with the same request ID. Confirm the transition creates one persisted alert, and repeating the offline PATCH does not add another.

### 5. Log Request Completion and Errors Safely

- Measure elapsed time with `time.perf_counter()` in the existing request middleware.
- Emit exactly one `request_completed` event with `request_id`, method, route path template when available (otherwise the path without its query string), status code, and `duration_ms`.
- In existing 404/409 exception handlers, emit exactly one `WARNING` with `error_type` and safe `device_id`. Remove any earlier duplicate `device_not_found` warning.
- For unexpected exceptions, log the exception type and stack trace, then re-raise so FastAPI keeps handling the error.
- Never log query strings, request bodies, credentials, connection URLs, raw exception strings that may contain secrets, or sensitive values as explicit fields.
- Ensure handled and unexpected paths do not emit `request_completed` twice.

Verify an unknown device request returns 404, emits one warning, and produces a `request_completed` event with status 404 and a duration.

### 6. Add a Redaction Safety Net

- Add a structlog processor before `JSONRenderer` that masks values for exact case-insensitive field names `password`, `token`, `api_key`, `authorization`, and `secret` with `***`.
- Keep safe values, such as `device_id`, unchanged.
- Add an isolated test or demonstration using only a fake value such as `token="DEMO-DO-NOT-USE"`; assert the fake token is masked and a safe device ID remains visible.
- Do not add a public debug or failure endpoint. Do not use real credentials in tests or screenshots.
- Document that redaction is only a last-resort safety net. Developers must still avoid logging whole request bodies, personal data, and nested sensitive structures.

Verify the captured JSON output contains `***` for the fake token and never contains `DEMO-DO-NOT-USE`.

### 7. Test Tracing with Isolated SQLite Data

- Add `httpx` to `requirements.txt` for FastAPI `TestClient` and install the declared dependencies.
- Use a temporary SQLite database for TestClient tests. Override the same `get_session` dependency used by application routes, preserve its commit/rollback behavior, and clear dependency overrides during teardown.
- Never point tests at the learner's regular `netpulse.db`.
- Test generated, valid supplied, and invalid `X-Request-ID` values; confirm response headers and log context.
- Capture rendered JSON output to check event, level, timestamp, and request ID. Test redaction by calling its processor or capturing rendered output; `structlog.testing.capture_logs()` bypasses configured processors and is not suitable for verifying redaction.
- Verify online-to-offline creates exactly one persisted alert. Keep existing API, domain-error, and persistence tests passing.

Run the full suite:

```bash
python -m pytest -q
```

Compare `GET /devices` before and after the tests to confirm the regular database was not changed.

## Request-ID Walkthrough

Start the application from the project root:

```bash
python -m uvicorn app.main:app --reload
```

Use `/docs` for normal request bodies. Swagger UI may not expose arbitrary headers, so use a terminal to verify custom request IDs.

For Bash, check an existing device and inspect the response header:

```bash
curl -i "http://127.0.0.1:8000/devices/RTR-201" \
  -H "X-Request-ID: lab-trace-201"
```

Then transition a fresh online device to offline:

```bash
curl -i -X PATCH "http://127.0.0.1:8000/devices/RTR-201/status" \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: lab-trace-201" \
  -d '{"status":"offline"}'
```

Confirm the response header is `lab-trace-201`, the `device_status_changed` and `offline_alert_created` events share that ID, and exactly one alert is persisted. Repeating the PATCH should not create another alert.

For PowerShell, inspect the response header with:

```powershell
$r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/devices/RTR-201" -Headers @{"X-Request-ID"="lab-trace-201"} -Method Get
$r.Headers["X-Request-ID"]
```

## Common Problems

- **Application events are not JSON:** Ensure the structlog processors include `merge_contextvars`, `add_log_level`, the timestamp processor, and a final `JSONRenderer`.
- **Duplicate log lines:** Remove duplicate handlers and avoid configuring standard logging and structlog to print the same event twice.
- **Request ID is missing or differs between layers:** Bind it once in middleware before `call_next`; do not generate IDs in routes or services.
- **Invalid client IDs appear in logs:** Validate the header before binding or logging it; generate a new ID when the value is invalid.
- **Tests modify `netpulse.db`:** Override the exact `get_session` dependency used by the app and use a temporary SQLite file.
- **A fake secret appears in captured output:** Check that redaction runs before `JSONRenderer`; the processor only masks configured field names.
- **PowerShell header check fails:** Use `Invoke-WebRequest` and inspect `$r.Headers["X-Request-ID"]`.

## Submission Evidence

Capture:

1. `/docs` showing the existing API endpoints.
2. A response containing `X-Request-ID`.
3. JSON events from one PATCH sharing the same request ID.
4. One persisted offline alert and confirmation that a repeated PATCH adds none.
5. A redaction test showing a fake token is masked.
6. Passing `python -m pytest -q` output.
7. The final Git commit.

Do not include real credentials or personal data in screenshots. Preserve the existing SQLite database and do not submit it as evidence.

## Completion Checklist

- [x] Existing APIs, SQLite persistence, summary, probe, and domain errors are preserved.
- [x] Python logging and structlog JSON events are configured once without duplicate output.
- [x] Each HTTP request has one safe request ID in logs and the response header.
- [x] Route and service events share the middleware-bound request ID without manual propagation.
- [x] Completion events include outcome and duration; handled and unexpected failures remain traceable.
- [x] Sensitive fields are masked; request bodies and real secrets are never logged.
- [x] Tests use isolated SQLite databases and the full existing test suite passes.
- [x] The online-to-offline alert rule remains unchanged.
- [ ] Required screenshots, test output, and Git commit are recorded.

## Next Capstone

Continue hardening NetPulse without replacing its architecture or losing persistent data.