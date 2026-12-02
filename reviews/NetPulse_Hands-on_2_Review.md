# NetPulse - Capstone Hands-on 2 Review

## Overview

This hands-on extends the completed **NetPulse Hands-on 1** application with Python object-oriented programming, collections, centralized domain-error handling, and a safe asynchronous I/O demonstration.

- **Duration:** 75-90 minutes
- **Level:** Beginner
- **Tools:** VS Code, Python 3.11+, GitHub Copilot Chat (Agent mode), FastAPI, and pytest
- **Starting point:** Existing Hands-on 1 project; do not create a new application
- **Storage constraint:** Continue using one shared in-memory repository. SQL, SQLAlchemy, SQLite, migrations, and external services are out of scope.

## Objectives

The completed implementation should:

1. Preserve the existing NetPulse endpoints and behavior.
2. Define a typed repository contract using `typing.Protocol`.
3. Provide a device-summary endpoint using dictionaries, lists, and sets.
4. Map domain exceptions to predictable FastAPI HTTP responses.
5. Demonstrate non-blocking waiting with `asyncio` without accessing real devices or changing state.
6. Compare sequential and concurrent waiting for multiple independent probes.
7. Use focused, isolated pytest tests.
8. Preserve the Hands-on 1 baseline and commit Hands-on 2 separately.

## Existing Baseline to Preserve

Before making changes, confirm that these endpoints work:

- `POST /devices`
- `GET /devices`
- `GET /devices/{device_id}`
- `PATCH /devices/{device_id}/status`
- `GET /alerts`
- `GET /health`

The repository is expected to remain shared across service and route wiring. The existing online-to-offline alert rule must remain in place.

## Implementation Review

### 1. Repository contract

Create `app/repositories/contracts.py` and define a `DeviceRepository` protocol.

The protocol should describe only repository methods already used by `DeviceService` and alert handling. `InMemoryDeviceRepository` should implement the protocol structurally, retain dictionary/list storage, and keep its public method signatures and behavior unchanged.

`DeviceService` should receive `DeviceRepository` through its constructor instead of accepting the concrete in-memory class. The FastAPI shared repository wiring should remain unchanged.

### 2. Device summary

Add `get_device_summary()` to `DeviceService` using `repository.list_devices()` only. Do not expose or read the repository's internal dictionaries from the service.

The summary should contain:

- `total_devices`
- `online_count`
- `offline_count`
- `device_types`, containing unique device types sorted alphabetically

Add `GET /devices/summary` with a response model. Declare this static route before `GET /devices/{device_id}` so it is not interpreted as a device ID.

Example result for a router and switch:

```json
{
  "total_devices": 2,
  "online_count": 2,
  "offline_count": 0,
  "device_types": ["router", "switch"]
}
```

### 3. Centralized exception handling

Reuse `DeviceAlreadyExistsError` and `DeviceNotFoundError` from Hands-on 1.

Register exception handlers in `app/main.py`:

- Duplicate device: HTTP 409 with `{"detail": "..."}`
- Missing device: HTTP 404 with `{"detail": "..."}`
- Invalid Pydantic/FastAPI input: leave validation handling intact as HTTP 422

Remove duplicated try/except domain-error mapping from route functions. Business rules remain in `DeviceService`.

### 4. Simulated asynchronous probe

Create `app/services/probe.py` with:

```python
async def simulate_device_probe(device_id: str):
```

The function should await `asyncio.sleep(0.2)` and return:

```json
{
  "device_id": "RTR-101",
  "reachable": true,
  "simulated": true
}
```

Add `GET /devices/{device_id}/probe` after verifying that the device exists through `DeviceService.get_device()`. Reuse the shared probe function and return the existing 404 domain error for missing devices.

The probe must be deterministic and must not:

- call real network devices
- change the saved status
- create alerts
- write to persistence

### 5. Sequential and concurrent demonstration

Create:

- `examples/__init__.py`
- `examples/async_probe_demo.py`

The demo should:

- import `simulate_device_probe` from `app.services.probe`
- measure elapsed time with `time.perf_counter`
- run the three sample IDs sequentially
- run the same IDs concurrently with `asyncio.gather`
- print both result lists and elapsed seconds

Run it from the project root:

```bash
python -m examples.async_probe_demo
```

The concurrent run should usually complete faster because independent waits overlap.

### 6. Focused tests

Add pytest tests using a fresh `InMemoryDeviceRepository` and `DeviceService` for every test. Existing tests must continue to pass.

Required coverage includes:

- Empty summary
- Populated summary
- Sorted, unique device types
- Duplicate-device domain exception
- Missing-device domain exception
- Async probe result fields

Run:

```bash
python -m pytest -q
```

No database, `httpx`, or external HTTP call should be needed.

## Swagger Walkthrough

Register one router and one switch:

- `RTR-101`: Branch Router, `192.168.10.1`, online
- `SW-102`: Floor Switch, `192.168.10.2`, online

Then verify:

1. `GET /devices/summary` returns `total_devices=2`, `online_count=2`, `offline_count=0`, and `device_types=["router", "switch"]`.
2. Patching `RTR-101` to offline creates exactly one alert.
3. Repeating the same offline patch creates no additional alert.
4. `GET /devices/RTR-101/probe` returns a simulated result without changing status or alert count.
5. Registering the same device again returns 409.
6. Requesting an unknown device ID returns 404.
7. Submitting an invalid status returns 422.

## Common Pitfalls

- **Summary route returns 404:** Place `/devices/summary` before `/devices/{device_id}` and restart Uvicorn.
- **Probe route returns 404 for a registered device:** The probe route is probably using a different repository instance. Reuse the application's shared repository.
- **Async demo cannot import `app`:** Run `python -m examples.async_probe_demo` from the project root and ensure `examples/__init__.py` exists.
- **Git is not initialized:** Run `git init`, stage the project, and create the baseline commit.
- **Database code appears:** Remove it; Hands-on 2 intentionally has no SQL or ORM.

## Submission Evidence

1. Screenshot of `/docs` showing the new summary and probe endpoints.
2. Swagger results for:
   - two registered devices
   - one offline alert
   - the simulated probe
3. Terminal output from `python -m examples.async_probe_demo`.
4. Terminal output from `python -m pytest -q`.
5. Git commit ID for Hands-on 2.
6. README note explaining that restarting the app resets all in-memory data.

## Completion Checklist

- [ ] All six original Hands-on 1 endpoints still work.
- [ ] `GET /devices/summary` reports correct counts and sorted unique types.
- [ ] Duplicate devices return 409 and missing devices return 404.
- [ ] Invalid inputs continue to return 422.
- [ ] The simulated probe does not change status or alerts.
- [ ] Sequential and concurrent I/O waits are demonstrated in the separate script.
- [ ] Tests pass with isolated in-memory repositories.
- [ ] Restarting the application resets data.
- [ ] README documents the in-memory behavior.
- [ ] Hands-on 2 changes are committed.

## Next Hands-on

Hands-on 3 replaces the in-memory repository with SQLAlchemy and SQLite. Persistence must not be implemented in Hands-on 2.
