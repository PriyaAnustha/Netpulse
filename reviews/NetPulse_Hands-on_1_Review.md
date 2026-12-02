# NetPulse - Capstone Hands-on 1 Review

## Overview

This hands-on builds a **layered FastAPI device-monitoring API** with in-memory storage, validated models, one offline-transition alert, and automated service tests.

- **Duration:** 75-90 minutes
- **Level:** Beginner
- **Tools:** VS Code, Python, GitHub Copilot Chat (Agent mode), FastAPI, and pytest
- **Starting point:** Create a new NetPulse folder; do not reuse or copy the CommerceHub project
- **Architecture:** Modular monolith with routes, models, services, repositories, and events
- **Storage constraint:** Python dictionaries and lists only. No database, SQLAlchemy, SQLite, Docker, or database driver

## Business Scenario

The IT operations team needs to register network devices, update their status, and record a simple alert when a device transitions from online to offline.

This is an architecture exercise rather than a real monitoring platform:

- it does not ping real devices
- it does not use a database
- it does not provide production monitoring behavior
- all device and alert data is lost when the application process restarts

## Project Setup

Create a Python virtual environment from the NetPulse project root:

```bash
python -m venv .venv
```

Activate the environment for the operating system, select it in VS Code, and run all commands from the project root.

The modular structure should include:

```text
app/
  main.py
  models.py
  events.py
  routes/
    devices.py
  services/
    device_service.py
  repositories/
    device_repository.py
__init__.py files
requirements.txt
README.md
```

Do not create `database.py` or persistence files.

Use:

- FastAPI
- Uvicorn
- Pydantic
- pytest

## Implementation Review

### 1. Define device models

Create `app/models.py` with:

- `DeviceCreate`
- `DeviceResponse`
- `StatusUpdate`
- `AlertResponse`

`DeviceCreate` and `DeviceResponse` should include:

- `device_id`
- `name`
- `device_type`
- `ip_address`
- `status`

Validation rules:

- `device_type` is limited to `router`, `switch`, or `server`
- `status` is limited to `online` or `offline`
- status defaults to `online`
- `ip_address` must be valid IPv4

`AlertResponse` should include:

- `device_id`
- `message`
- `timestamp`

Do not add Swagger examples until the API contract review step.

### 2. Implement in-memory storage

Create `InMemoryDeviceRepository` in `app/repositories/device_repository.py`.

Use:

- an instance-level dictionary for devices
- an instance-level list for alerts

Required repository methods:

- `add_device`
- `list_devices`
- `get_device`
- `update_status`
- `save_alert`
- `list_alerts`

Storage details remain inside the repository. Return copies where needed so callers cannot accidentally mutate stored objects. Routes and services should never modify the dictionary or alert list directly.

Data remains available across HTTP requests but resets when Uvicorn restarts.

### 3. Implement business rules

Create `DeviceService` accepting a repository instance in its constructor.

Implement:

- `register`
- `list`
- `get`
- `update_status`

Define domain exceptions:

- `DeviceAlreadyExistsError`
- `DeviceNotFoundError`

The service must remain free of FastAPI concerns:

- do not import `HTTPException`
- do not return HTTP status codes
- do not perform route-level response mapping

The service detects status transitions and owns the business rule:

- register a device initially as offline: no alert
- update an existing online device to offline: create one alert
- update an already offline device to offline: no additional alert

### 4. Implement the offline-alert event

Create `create_offline_alert(repository, device_id)` in `app/events.py`.

It should:

- create a clear offline-transition message
- generate a UTC timestamp
- save the alert only through `repository.save_alert()`

The event module should not access repository dictionaries or lists directly.

In Hands-on 1, the alert hook is first introduced as a stub and completed only after the basic service and routes are in place.

### 5. Expose REST endpoints

Use `APIRouter` and Pydantic response models to expose:

| Method | Endpoint | Success response |
|---|---|---|
| POST | `/devices` | 201 |
| GET | `/devices` | 200 |
| GET | `/devices/{device_id}` | 200 |
| PATCH | `/devices/{device_id}/status` | 200 |
| GET | `/alerts` | 200 |
| GET | `/health` | 200, `{"status":"ok"}` |

Use one shared repository instance for all routes.

Translate domain errors in the route layer:

- duplicate device ID: 409 Conflict
- missing device ID: 404 Not Found
- invalid field names, IPv4 addresses, status values, or other request values: 422 Validation Error

Start the app with:

```bash
uvicorn app.main:app --reload
```

Open `/docs` only after the six endpoints are exposed.

## Swagger Walkthrough

Register `RTR-101` with:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect HTTP 201.

Update status to offline:

```json
{
  "status": "offline"
}
```

Expect HTTP 200 and a device response with offline status.

Then:

1. Call `GET /alerts`.
2. Confirm exactly one offline alert exists for `RTR-101`.
3. Repeat the offline `PATCH` request.
4. Call `GET /alerts` again.
5. Confirm the alert count remains one.
6. Re-register `RTR-101` and confirm HTTP 409.

Restart the server before a clean walkthrough if `RTR-101` already exists in memory.

## API Contract Review

Add useful Swagger examples to `DeviceCreate` and `StatusUpdate` without changing validated field names.

Document HTTP 404 and 409 responses on the appropriate routes while preserving success codes.

FastAPI generates `/openapi.json` from:

- route definitions
- HTTP methods and paths
- Pydantic models
- response models
- documented status codes

Verify `/docs` and `/openapi.json` expose all six endpoints and the health response.

## Automated Tests

Create `tests/test_device_service.py`.

Instantiate a fresh `InMemoryDeviceRepository` and `DeviceService` for each test. Do not share module-level repository state between tests.

Required tests:

- successful registration
- duplicate device ID raises `DeviceAlreadyExistsError`
- missing device ID raises `DeviceNotFoundError`
- initial offline registration creates no alert
- online-to-offline transition creates one alert
- repeated offline updates do not create another alert

Run:

```bash
python -m pytest -q
```

A database implementation could replace `InMemoryDeviceRepository` later without changing the service business rules, provided it satisfies the repository interface and behavior.

## Architecture Responsibilities

- **Route layer:** translates HTTP requests and domain exceptions; exposes FastAPI endpoints
- **Model layer:** validates request and response data
- **Service layer:** implements business rules and coordinates repository/event behavior
- **Repository layer:** owns device and alert storage and copy behavior
- **Event layer:** constructs and records derived offline alerts
- **Main module:** creates the application and wires a shared repository through the routes

This is one deployable modular monolith. It uses separate responsibilities, but the application is not split into independent services or processes.

## Submission Evidence

Capture:

1. Screenshot or output showing all six Swagger endpoints
2. Successful `POST /devices` registration
3. Exactly one alert after two offline updates
4. Passing `python -m pytest -q` output
5. A short explanation of route, service, repository, and event responsibilities

## Common Problems

- **Import error:** Run pytest from the project root and verify `__init__.py` files and the selected virtual environment.
- **Server issue:** Stop old Uvicorn processes and restart the server to clear terminal or stale-process errors.
- **Test state leaks:** Create a new in-memory repository for every test.
- **HTTP 422:** Check exact field names, valid IPv4 format, allowed status values, and allowed device types.
- **Unexpected existing device:** Restart Uvicorn or use a new device ID for a clean walkthrough.
- **Two or more alerts:** Check that the event runs only for an online-to-offline transition.

## Completion Checklist

- [ ] A separate NetPulse project folder is created
- [ ] Virtual environment is selected and dependencies are documented
- [ ] FastAPI project uses route, service, repository, model, and event layers
- [ ] All device and alert fields are validated
- [ ] One shared in-memory repository serves all routes
- [ ] All six original endpoints work
- [ ] Device 409 and missing-device 404 errors are handled
- [ ] Invalid input returns 422
- [ ] Initial offline registration creates no alert
- [ ] First online-to-offline transition creates exactly one alert
- [ ] Repeated offline updates create no additional alerts
- [ ] In-memory state resets after restart
- [ ] Tests use a fresh repository per test
- [ ] The learner can explain each layer and the future database replacement path
