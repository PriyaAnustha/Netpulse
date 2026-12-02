# NetPulse - Capstone Hands-on 6 Review

## Overview

This hands-on continues the completed Hands-on 1-5 NetPulse application by adding dashboard device registration and React search/filter controls. It uses the existing FastAPI `POST /devices` and `GET /devices` APIs, SQLite persistence, and Vite proxy.

- **Duration:** 90-120 minutes
- **Level:** Intermediate; incremental React and FastAPI capstone
- **Tools:** Python 3.11+, FastAPI, Pydantic, SQLAlchemy, SQLite, pytest, Node.js, npm, React, TypeScript, Vite, Swagger UI
- **Starting point:** Existing `app/`, `tests/`, `frontend/`, `scripts/`, and `netpulse.db`
- **Preserved behavior:** Structured logging, `X-Request-ID`, backend pagination, seed data, offline alerts, and existing devices
- **Out of scope:** Pagination UI, status editing, authentication, Docker, and cloud deployment

## Business Scenario

An IT administrator needs to register devices from the NetPulse dashboard and locate devices quickly using name or IP search, status, and device type. Add-device success must refresh inventory and summary counts. Search and filters must execute against FastAPI while summary cards remain based on all inventory.

## Before You Begin

Run the backend baseline from the project root:

```bash
python -m pytest tests/ -q
python -m uvicorn app.main:app --reload
```

Open Swagger at `http://127.0.0.1:8000/docs` and verify `GET /devices` before frontend work.

Preserve:

- Existing API paths and SQLite database records
- Hands-on 5 pagination behavior
- Existing seed records
- Structured JSON logging and request IDs
- Duplicate registration handling and 409 responses
- Existing online/offline and alert behavior

Do not recreate the frontend or backend project.

## Implementation Review

### 1. Verify Device Registration

Inspect [app/models.py](app/models.py) and [app/routes/devices.py](app/routes/devices.py).

The live `POST /devices` request model requires:

- `device_id`: string
- `name`: string
- `device_type`: `router`, `switch`, or `server`
- `ip_address`: valid IPv4 address
- `status`: `online` or `offline`; defaults to `online`

The route returns 201 with the registered device and 409 when the device ID already exists. Pydantic returns 422 for invalid fields or IP addresses.

Successful registration stages the SQLAlchemy row in the request session and the existing session dependency commits it. Preserve exception handling and request tracing.

Use Swagger `POST /devices` with a fresh ID, then call `GET /devices`. Registering the same ID again should return a useful duplicate error.

Verification example:

```bash
curl -i -X POST "http://127.0.0.1:8000/devices" \
  -H "Content-Type: application/json" \
  -d '{"device_id":"RTR-106","name":"Chennai-Edge-Router","device_type":"router","ip_address":"192.168.80.10","status":"online"}'
```

### 2. Add the React Registration Form

The dashboard in [frontend/src/App.tsx](frontend/src/App.tsx) now provides an **Add Device** button and registration dialog.

The form uses the actual backend fields:

- Device ID
- Device name
- Device type
- IPv4 address
- Initial status

Before submission, HTML required validation prevents incomplete values. During submission, the button shows `Registering...`. On success, the dialog closes, a success message appears, and both full inventory and filtered inventory are refreshed.

Error handling preserves FastAPI detail messages for duplicate IDs and validation failures. Network failures display a useful form error.

The form remains usable on desktop and mobile and does not introduce extra dependencies.

### 3. Verify Search and Filters

The existing `GET /devices` query parameters remain:

- `search`: device name or IP address
- `status`: `online` or `offline`
- `device_type`: `router`, `switch`, or `server`
- `limit` and `offset`: existing pagination behavior

Search matching is case-insensitive. Results are sorted by `device_id` before existing pagination is applied.

Search and filter verification:

```bash
curl "http://127.0.0.1:8000/devices?search=Chennai"
curl "http://127.0.0.1:8000/devices?status=offline"
curl "http://127.0.0.1:8000/devices?device_type=router"
curl "http://127.0.0.1:8000/devices?status=online&device_type=router"
curl "http://127.0.0.1:8000/devices?search=NoSuchDevice"
```

A no-match search returns `[]`. Combined search and filters must satisfy all selected conditions.

### 4. Add React Search and Filter Controls

The inventory section now includes:

- A search input for name or IP address
- Status: All, Online, Offline
- Device Type: All, Router, Switch, Server
- A Clear Filters action

The React state sends selected values as URL query parameters. Filtering is performed by FastAPI, not duplicated by React. Search updates are debounced briefly for a more responsive interface.

Loading and API error states remain visible. An empty result set displays `No devices match the selected filters.`

Summary cards use a separate full-inventory response. Filtering rows does not change total, online, or offline counts.

### 5. Run the React Dashboard

Terminal 1:

```bash
python -m uvicorn app.main:app --reload
```

Terminal 2:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL shown in the terminal, normally `http://localhost:5173/`.

Verify:

1. **Add Device** opens the registration form.
2. Required fields and IPv4 validation prevent incomplete submissions.
3. A fresh `RTR-106`-style ID registers successfully.
4. The dialog closes and the inventory refreshes.
5. Repeating the ID shows a duplicate error.
6. Search for the registered name or IP.
7. Search for `NoSuchDevice` and confirm the empty state.
8. Filter by offline and router separately.
9. Combine status/type/search filters.
10. Clear Filters restores the full list.

## Automated Verification

### Backend

Run:

```bash
python -m pytest tests/ -q
```

Hands-on 6 coverage includes:

- Existing registration and duplicate behavior
- Pydantic device validation
- Name and IP search
- Status and device-type filters
- Combined filtering
- Pagination validation and deterministic sorting
- SQLite persistence and alert behavior
- Structured logging and request tracing

### Frontend

Run:

```bash
cd frontend
npm run build
npm run lint
```

Both commands must complete without errors.

## Common Problems

- **Device ID is not accepted:** Confirm the live POST schema; this project accepts a learner-supplied string ID unless it is changed in the application.
- **Duplicate registration:** A 409 response is expected for an existing ID.
- **Invalid IP address:** Pydantic rejects malformed IPv4 values with 422.
- **No filtered rows:** `search` is matched against name and IP; use the exact filter combination intentionally.
- **Summary cards change with filters:** Keep summary cards connected to unfiltered `/devices` data.
- **Proxy 404:** Confirm Vite forwards `/devices` to `127.0.0.1:8000`.
- **Form does not close:** Only close after a successful 2xx response.
- **Old inventory remains:** Refresh both full and filtered inventory after POST.

## Proof Evidence

Capture only new Hands-on 6 results:

1. Swagger showing the POST `/devices` schema and successful registration response.
2. React Add Device dialog and successful registration feedback.
3. Registered device in the refreshed inventory.
4. Search result for a name or IP.
5. Status filter result.
6. Device-type filter result.
7. Combined filter result and no-match empty state.
8. Clear Filters restoring inventory.
9. Passing `python -m pytest tests/ -q` output.
10. Successful `npm run build` and `npm run lint` output.

## Verified Implementation Status

- [x] Existing POST `/devices` schema was verified.
- [x] The backend accepts the four required form fields and optional default status.
- [x] React Add Device form uses POST `/devices`.
- [x] Success closes the form and refreshes inventory.
- [x] Duplicate, validation, and network errors are handled.
- [x] Search matches device name or IP address.
- [x] Status and device-type query parameters are available.
- [x] React passes filters to the backend.
- [x] Summary cards use full inventory.
- [x] Clear Filters restores full inventory.
- [x] No pagination UI or status-editing controls were added.
- [x] Swagger and final dashboard proof are recorded in [screenshots/hands-on-6](../screenshots/hands-on-6).
- [x] Backend suite passed 31 tests with one non-blocking HTTPX/TestClient warning.
- [x] React production build and ESLint passed.
- [x] Live registration verified: `RTR-106 / Chennai-Edge-Router` increased the dashboard from 17 to 18 total, 12 to 13 online, with 5 offline unchanged.
- [ ] Final Git commit and merge are recorded.
