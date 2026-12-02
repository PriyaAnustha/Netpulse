# NetPulse - Capstone Hands-on 5 Review

## Overview

This hands-on connects the completed Hands-on 1-4 NetPulse backend to a React dashboard. It verifies advanced FastAPI list behavior, adds repeatable SQLite demo records, and presents live inventory data through an existing React + Vite application.

- **Duration:** 90-120 minutes
- **Level:** Intermediate; incremental capstone
- **Tools:** Python 3.11+, FastAPI, SQLAlchemy, SQLite, pytest, Node.js, npm, React, TypeScript, Vite, Swagger UI
- **Starting point:** The existing NetPulse project with `app/`, `tests/`, `netpulse.db`, and its completed backend
- **Frontend starting point:** Use the existing `frontend/` application if present. This lab does not create a second frontend.
- **Data safety:** Preserve existing records and `netpulse.db`; seed data must be idempotent

## Business Scenario

An IT administrator needs a searchable backend and a simple web dashboard for device inventory. The dashboard must show total, online, and offline counts, plus the current device table. This lab focuses on the existing API contract and a basic React connection, not advanced React search controls or backend authentication.

## Before You Begin

Run the existing backend verification from the project root:

```bash
python -m pytest -q
python -m uvicorn app.main:app --reload
```

Open Swagger at `http://127.0.0.1:8000/docs` and the direct device endpoint at `http://127.0.0.1:8000/devices`.

The current implementation should continue to preserve:

- `POST /devices`
- `GET /devices`
- `GET /devices/{device_id}`
- `PATCH /devices/{device_id}/status`
- `GET /alerts`
- `GET /health`
- `GET /devices/summary`
- Request IDs and structured JSON logging
- SQLAlchemy persistence and request-session commit/rollback behavior

Do not recreate the application, reset SQLite, change existing API paths, weaken tests, or replace the repository architecture.

## Implementation Review

### 1. Verify Advanced `GET /devices` Behavior

Inspect the route, service, repository, Pydantic models, and tests. Verify or add these optional query parameters:

- `status`: filter by `online` or `offline`
- `device_type`: filter by `router`, `switch`, or `server`
- `search`: match the device name, case-insensitively if practical
- `limit`: integer from 1 through 100
- `offset`: integer at least 0

Use these rules:

- No `limit` and no `offset` returns all matching records.
- An `offset` without a `limit` uses `DEFAULT_PAGE_SIZE`.
- Sort matching records by `device_id` before pagination.
- `limit=0`, `limit=101`, and `offset=-1` return HTTP 422.
- Preserve the existing JSON list response and FastAPI logging behavior.

If the feature is already complete, leave it unchanged. In the current baseline, [app/routes/devices.py](app/routes/devices.py) currently calls `service.list()` without query parameters, and [app/services/device_service.py](app/services/device_service.py) returns the repository's unfiltered list. Repair only the missing or failing behavior.

Verify:

```bash
curl "http://127.0.0.1:8000/devices?status=offline"
curl "http://127.0.0.1:8000/devices?device_type=router"
curl "http://127.0.0.1:8000/devices?search=Cisco"
curl "http://127.0.0.1:8000/devices?limit=5&offset=5"
```

Expect 422 for `limit=0`, `limit=101`, and `offset=-1`.

### 2. Add the 15-Device Seed Script

Create `scripts/seed_devices.py` using the actual `DeviceCreate` and SQLAlchemy conventions. Use the exact dataset below.

| Name | Type | IP address | Status |
| --- | --- | --- | --- |
| Cisco-Core-Router-01 | router | 192.168.60.11 | online |
| Branch-Router-02 | router | 192.168.60.12 | offline |
| Office-Router-03 | router | 192.168.60.13 | online |
| Edge-Router-04 | router | 192.168.60.14 | online |
| Lab-Router-05 | router | 192.168.60.15 | offline |
| Cisco-Edge-Switch-01 | switch | 10.20.60.21 | online |
| Floor-Switch-02 | switch | 10.20.60.22 | online |
| Branch-Switch-03 | switch | 10.20.60.23 | offline |
| Lab-Switch-04 | switch | 10.20.60.24 | online |
| Access-Switch-05 | switch | 10.20.60.25 | online |
| App-Server-01 | server | 172.16.60.31 | online |
| Database-Server-02 | server | 172.16.60.32 | online |
| Backup-Server-03 | server | 172.16.60.33 | offline |
| File-Server-04 | server | 172.16.60.34 | online |
| Monitoring-Server-05 | server | 172.16.60.35 | online |

The current create model requires `device_id`, `name`, `device_type`, `ip_address`, and optional `status`. Existing IDs may be generated or UUID-style. Do not assume that POST accepts a learner-supplied ID. Inspect the OpenAPI schema before deciding how to insert the seed rows.

For each row:

- Preserve the existing name and IP address as stable attributes.
- Skip an existing demo record identified by name or IP address.
- Never delete or overwrite unrelated devices.
- If status must be supplied through a separate workflow, use `PATCH /devices/{device_id}/status` or the existing service/repository method.
- Report inserted and skipped counts for each run.
- Use the existing database/session convention, not a separate database.

Make the script idempotent. Repeated execution must add no duplicate rows.

### 3. Run and Verify the Seed

Stop Uvicorn, run the seed twice, rerun tests, and restart the server:

```bash
python scripts/seed_devices.py
python scripts/seed_devices.py
python -m pytest -q
python -m uvicorn app.main:app --reload
```

The first run should insert missing demo devices. The second run should insert none and report skipped records.

If one preexisting device is present, the dashboard may show 16 total devices and 12 online / 4 offline, depending on existing data. If the existing database has other records, counts will differ.

Check Swagger and use the direct endpoint:

- `GET /devices`: all matching records
- `GET /devices?status=offline`: offline records only
- `GET /devices?device_type=router`: router records only
- `GET /devices?search=Cisco`: matching Cisco names
- `GET /devices?limit=5&offset=5`: five records starting at offset 5
- `GET /devices?limit=101`: HTTP 422

### 4. Connect the React Dashboard

Inspect the existing `frontend/` React + TypeScript + Vite application and the actual JSON shape from `GET /devices`. Do not recreate `frontend/`, hardcode the sample dataset, or change backend paths for frontend convenience.

Configure or repair the Vite proxy so requests reach `http://127.0.0.1:8000`. Typical behavior is for the frontend to call a relative path such as `/devices`, with Vite forwarding that path to FastAPI.

The dashboard must:

1. Fetch `GET /devices` when the page loads.
2. Show loading, empty, and error states.
3. Calculate Total Devices, Online Devices, and Offline Devices from the returned array.
4. Render an inventory table with ID, name, type, IP address, and status.
5. Handle existing string or UUID-style IDs without changing the backend.
6. Use typed React code and accessible markup.

Do not add fake API data, registration forms, authentication, new pages, advanced search/filter controls, or new backend endpoints for this level. Preserve the current NetPulse design.

Verify the frontend:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL shown in the terminal, normally `http://localhost:5173/`, while FastAPI remains at `http://127.0.0.1:8000/`.

## Verification Checklist

- [ ] Existing backend tests pass.
- [ ] `GET /devices` supports valid filters, sorting, limits, offsets, and 422 validation.
- [ ] Sorting by `device_id` occurs before pagination.
- [ ] The seed script is idempotent.
- [ ] A second seed run reports zero duplicates.
- [ ] Existing data and unrelated devices remain unchanged.
- [ ] The Vite proxy reaches FastAPI without a `/devices` 404.
- [ ] The dashboard displays loading, empty, and error states.
- [ ] Three summary cards show counts from returned records.
- [ ] The device table shows ID, name, type, IP address, and status.
- [ ] UUID-style IDs render without backend changes.
- [ ] `npm run build` succeeds.
- [ ] Structured logs and `X-Request-ID` remain working.
- [ ] Required screenshots and Git commit are recorded.

## Common Problems

- **The dashboard returns a proxy 404:** Confirm the Vite proxy targets port 8000 and the frontend calls `/devices`, not a hardcoded or malformed URL.
- **The seed creates duplicates:** Identify devices by stable name or IP, not by a newly generated UUID.
- **Existing device IDs are overwritten:** Do not assume the API accepts supplied IDs or rewrite existing identifiers.
- **Pagination does not use database sorting:** Sort by `device_id` before applying offset and limit.
- **The offline count is wrong:** Count records by the returned `status` field; do not calculate only from known demo rows.
- **Frontend data never loads:** Keep FastAPI running and verify `/devices` directly before debugging React rendering.
- **Backend tests fail after filtering changes:** Keep all existing status, ID, alert, and persistence behavior intact.
- **A repeated seed changes existing devices:** Use insert-or-skip logic only; never update or delete existing records.

## Submission Evidence

Capture:

1. Swagger showing the existing device endpoints.
2. Results for status, type, search, limit, and offset requests.
3. One seed run showing inserted records and a repeated run showing skipped records.
4. Passing `python -m pytest -q` output.
5. The React dashboard URL showing the summary cards and device table.
6. Browser network evidence that `/devices` succeeds through Vite.
7. `npm run build` output.
8. The final Git commit.

Do not include real credentials, personal data, or the SQLite database as evidence.

## Implementation Completed

- Advanced `GET /devices` filtering, sorting, pagination, and 422 validation are implemented in [app/routes/devices.py](app/routes/devices.py), [app/services/device_service.py](app/services/device_service.py), and [tests/test_api.py](tests/test_api.py).
- The exact 15-row idempotent seed is implemented in [scripts/seed_devices.py](scripts/seed_devices.py). It identifies rows by name or IP and does not delete or overwrite unrelated devices.
- The React dashboard is implemented in [frontend/src/App.tsx](frontend/src/App.tsx) with styling in [frontend/src/App.css](frontend/src/App.css).
- Vite proxies `/devices` to `http://127.0.0.1:8000` through [frontend/vite.config.ts](frontend/vite.config.ts).
- Proof screenshots and terminal output are stored in [screenshots/hands-on-5](../screenshots/hands-on-5).

## Verified Results

- Initial seed run: 15 inserted, 0 skipped.
- Repeated seed run: 0 inserted, 15 skipped.
- Backend: 30 tests passed with one Starlette deprecation warning.
- Frontend: `npm run build` succeeded.
- Live dashboard: 17 total, 12 online, 5 offline.
- Live filtered API: `GET /devices?status=offline&limit=5` returned 5 offline records.

## Completion Checklist

- [x] Advanced `GET /devices` behavior is verified or repaired.
- [x] The exact 15 demo rows are seeded idempotently.
- [x] Existing NetPulse data remains intact.
- [x] React displays live backend inventory and summary counts.
- [x] Loading, empty, and error states are handled.
- [x] Backend tests and frontend build pass.
- [x] Required screenshots and terminal evidence are recorded.
