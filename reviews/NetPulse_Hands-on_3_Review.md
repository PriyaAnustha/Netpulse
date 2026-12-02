# NetPulse - Capstone Hands-on 3 Review

## Overview

This hands-on extends the completed Hands-on 2 application with **SQLite persistence using SQLAlchemy 2.x**. It replaces only the storage implementation while preserving the repository contract, service rules, API routes, and simulated probe.

- **Duration:** 90-120 minutes
- **Level:** Beginner
- **Tools:** Python 3.11+, FastAPI, SQLAlchemy 2.x, SQLite, pytest, Uvicorn, and Git
- **Starting point:** The completed NetPulse Hands-on 2 project; do not create another application
- **Storage:** One local SQLite database. No cloud database, Alembic migrations, manual SQL migrations, authentication, or structured logging

## Business Scenario

Hands-on 2 keeps device and alert state in memory, so a server restart loses the data. In this lab, device and alert records must survive restarts. Device status changes and their resulting alerts must be committed together or rolled back together.

Keep domain rules in `DeviceService`. Keep SQLAlchemy operations in the database and repository modules, not in routes or the service.

## Before You Begin

Confirm Hands-on 2 works from the project root and run:

```bash
python -m pytest -q
```

The existing API contract to preserve includes:

- `POST /devices`
- `GET /devices`
- `GET /devices/{device_id}`
- `PATCH /devices/{device_id}/status`
- `GET /alerts`
- `GET /health`
- `GET /devices/summary`
- `GET /devices/{device_id}/probe`

The offline alert rule remains unchanged: only an existing online-to-offline transition creates an alert. The simulated probe must remain non-mutating and must not contact a real device.

## Implementation Review

### 1. Preserve the Baseline

Before changing storage:

- Inspect the `DeviceRepository` protocol, in-memory repository, service, dependency wiring, event model, and tests.
- Record the current repository method signatures and online-to-offline alert rule.
- Run the existing tests and commit the working Hands-on 2 baseline.
- Add `fastapi>=0.121` and SQLAlchemy 2.x (`SQLAlchemy>=2,<3`) to the existing environment and requirements file.

#### Hands-on 2 Baseline Record

The inspected `DeviceRepository` protocol exposes these methods:

```python
add_device(self, device: DeviceCreate) -> DeviceResponse
list_devices(self) -> list[DeviceResponse]
get_device(self, device_id: str) -> DeviceResponse | None
update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse | None
save_alert(self, alert: AlertResponse) -> AlertResponse
list_alerts(self) -> list[AlertResponse]
```

`InMemoryDeviceRepository` stores devices in an instance dictionary and alerts in an instance list, returning model copies. `DeviceService.update_status()` creates an alert only when an existing device changes from `online` to `offline`; an initially offline registration and a repeated offline update create no alert. The event creates a UTC timestamp and saves through `repository.save_alert()`.

The Hands-on 2 baseline is committed at `a30d612`. Before dependency preparation, `python -m pytest -q` passed with 13 tests; SQLAlchemy was not installed in the active environment.

Verify the dependency and baseline with:

```bash
python -m pip show SQLAlchemy
python -m pytest -q
```

Do not recreate the project or change the public API models.

### 2. Add the SQLite Database Layer

Create `app/db/database.py` with:

- A SQLAlchemy 2.x `DeclarativeBase`.
- An engine for `sqlite:///./netpulse.db`.
- A session factory and `get_session()` dependency.
- A request-scoped session that commits once on successful completion, rolls back on exceptions, and always closes.
- `connect_args={"check_same_thread": False}` for the synchronous SQLite setup.

Use `Depends(get_session, scope="function")` for handlers that receive the yield dependency. FastAPI 0.121 or newer is required for function-scoped yield dependencies.

Create `app/db/models.py` with:

- `DeviceRow`: `device_id` primary key, `name`, `device_type`, `ip_address`, and `status`.
- `AlertRow`: integer primary key, `device_id`, `message`, and `timestamp` matching `AlertResponse`.

Import the ORM models before calling `Base.metadata.create_all(bind=engine)` once during application startup. Add `netpulse.db` to `.gitignore`. Do not add migrations or manual SQL.

### 3. Implement the SQLAlchemy Repository

Create `app/repositories/sqlalchemy_device_repository.py` implementing the existing `DeviceRepository` protocol. Preserve its method names and return types; do not add a competing repository interface.

Repository guidance:

- Use SQLAlchemy `Session` and `select()` for lookups and listings.
- Use `session.add()` to stage inserts and update ORM attributes for status changes.
- Save alerts through the existing repository contract, extending it minimally only if necessary.
- Convert ORM rows to the same Pydantic/domain values expected by `DeviceService`.
- Keep commits and rollbacks out of repository methods. `get_session()` owns the transaction.
- Keep SQLAlchemy imports and database access out of routes and `DeviceService`.

The in-memory repository should remain available for isolated unit tests if the implementation needs it, but the application must not silently fall back to in-memory storage.

### 4. Wire One Session Per Request

Update the existing FastAPI dependency wiring to provide a `SQLAlchemyDeviceRepository` built from the request-scoped session. All operations in a request must use that session and repository instance.

Keep `DeviceService`, routes, exception handlers, summary behavior, and probe behavior intact. Preserve:

- Registration: HTTP 201
- Duplicate device: HTTP 409
- Missing device: HTTP 404
- Invalid request values: HTTP 422
- One alert for an online-to-offline transition; no alert for initial offline registration or repeated offline updates

### 5. Keep Status and Alert Writes Atomic

`get_session()` owns the transaction boundary. The service and routes must not call `commit()`.

For an online-to-offline update, stage the device status change and exactly one alert in the same session. Commit once when the request succeeds. If the operation fails, propagate the exception so the session dependency rolls back both writes.

Add a focused rollback test using a temporary SQLite database and the same unit-of-work dependency. Inject the failure only in the test after the status and alert writes are staged but before commit; a new session must see neither change. Do not add a production failure endpoint.

### 6. Demonstrate CRUD Without a Public Delete Route

Use the existing API to demonstrate Create, Read, and Update:

- Create with `POST /devices`.
- Read with `GET /devices` and `GET /devices/{device_id}`.
- Update with `PATCH /devices/{device_id}/status`.

Add `examples/sqlite_crud_demo.py` using a temporary SQLite database and `session.delete()` to demonstrate Delete for a sample row. Explain all four CRUD actions in its output. Do not add a public `DELETE` endpoint or delete production NetPulse data.

Restart Uvicorn without deleting `netpulse.db`. Confirm devices and alerts remain present, the summary still counts the records, and probing does not change saved state.

### 7. Test with Isolated SQLite Files

Use a fresh temporary SQLite database per test or test group. Create the schema in the fixture and dispose of the engine afterward. Tests must never point at the learner's regular `netpulse.db`.

Cover:

- Create, read, and update behavior.
- Summary counts and device types.
- Duplicate and missing domain errors.
- One alert after an online-to-offline transition, and no duplicate alert after another offline update.
- Transaction rollback atomicity.
- Persistence across separate sessions or a simulated application restart.
- The existing async probe behavior and the full Hands-on 2 suite.

Run:

```bash
python -m pytest -q
```

After the tests, confirm the normal `netpulse.db` still contains the same records. Ensure tests do not mutate it.

### 8. Explain the Runtime and Walk Through the API

Add a short README explanation:

- Uvicorn is the ASGI server; FastAPI is the ASGI application.
- ASGI supports async endpoints such as the simulated probe.
- A synchronous SQLAlchemy lookup should not block an async event loop. Prefer a synchronous route for synchronous database access, or explicitly document the lab trade-off.
- Briefly contrast ASGI with the older synchronous WSGI interface.
- State that data persists in the local SQLite database.

Start the application from the project root:

```bash
python -m uvicorn app.main:app --reload
```

Open `/docs`. Start the walkthrough with an empty lab database, or use fresh IDs and adjust expected counts. Only delete `netpulse.db` if it contains disposable lab data.

1. Register `RTR-101` as an online router at `192.168.10.1`.
2. Register `SW-102` as an online switch at `192.168.10.2`.
3. Confirm `GET /devices/summary` returns two devices, two online, zero offline, and `device_types` equal to `["router", "switch"]`.
4. Patch `RTR-101` to offline. Confirm `GET /alerts` contains exactly one alert. Repeat the patch and confirm the alert count remains one.
5. Probe `RTR-101`. Confirm `simulated` and `reachable` are true, while saved status and alert count remain unchanged.
6. Restart Uvicorn without deleting `netpulse.db`. Confirm both devices and the alert are still present.

Run the CRUD demo from the project root:

```bash
python -m examples.sqlite_crud_demo
```

Commit the completed work with:

```bash
git add .gitignore README.md requirements.txt app tests examples reviews/NetPulse_Hands-on_3_Review.md screenshots/hands-on-3
git commit -m "Capstone Hands-on 3: SQLite persistence and runtime"
```

Check that neither `netpulse.db` nor `__pycache__` is tracked.

## Common Problems

- **`ModuleNotFoundError: sqlalchemy`:** Activate the project environment and install `SQLAlchemy>=2,<3`.
- **`no such table: devices`:** Import ORM models before `Base.metadata.create_all()` and verify the app and tests use the intended database URLs.
- **SQLite thread error:** Set `connect_args={"check_same_thread": False}` and use a request-scoped session.
- **Database appears empty after restart:** Check the SQLite URL and working directory; do not create a new temporary database on each startup.
- **Duplicate alerts or partial status changes:** Keep status and alert writes in one transaction; commit once and roll back on failure.
- **Tests modify the live database:** Use isolated temporary SQLite files and dispose of their engines.

## Submission Evidence

Capture:

1. `/docs` showing the original endpoints.
2. Two persisted devices and their summary.
3. One offline alert after a status update.
4. Data still present after a Uvicorn restart.
5. Passing `python -m pytest -q` output.
6. The Git commit ID (`4d7e24c`).

Include the README ASGI note. Do not submit `netpulse.db`.

## Completion Checklist

- [x] Existing Hands-on 1 and 2 API contracts remain unchanged.
- [x] SQLAlchemy models, engine, and request-scoped sessions are implemented.
- [x] SQLite-backed repository satisfies `DeviceRepository`.
- [x] Device status and alert are saved together or rolled back together.
- [x] Create, Read, Update, and Delete are demonstrated; no public DELETE endpoint was added.
- [x] Data persists across restarts; summary and probe behavior remain correct.
- [x] Tests use isolated SQLite databases; Git ignores `netpulse.db`.
- [x] README explains FastAPI, Uvicorn, ASGI, and WSGI at a basic level.
- [x] Screenshots, test output, and README note are included as evidence; the commit ID will be recorded after commit.
- [x] Hands-on 3 changes are committed.

## Next Hands-on

Hands-on 4 adds structured logging and request tracing. Do not add logging middleware or correlation IDs in Hands-on 3.