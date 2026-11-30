# Device Management API

A small FastAPI modular monolith with route, service, repository, and event
responsibilities. Device records and alerts are stored in the local SQLite
database `netpulse.db` and persist across application restarts. Tables are
created on startup; each request uses a managed database session.

Install dependencies and start the API from the project root:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API documentation.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports
async endpoints such as the simulated probe, unlike the older synchronous WSGI
interface. The probe currently performs its synchronous SQLAlchemy lookup in
its async route, which can block the event loop; this is a small-lab trade-off.
For production, offload that lookup to a worker thread or use an async driver.

Application events are emitted as JSON with `event`, `level`, `timestamp`, and
`request_id` fields, plus event-specific fields. For example, a status change
emits `device_status_changed` with a `device_id`, while `request_completed`
includes `method`, route-template `path` (or path if unmatched), `status_code`,
and `duration_ms`.

The `request_id` identifies a single request and correlates its events; it is
returned in the `X-Request-ID` response header. Supplied IDs must be 1-64 ASCII
letters, digits, underscores, or hyphens; otherwise a new ID is generated.
The `device_id` identifies a device across requests; application logs use its
SHA-256 fingerprint rather than the raw ID. Status and alert events indicate
that changes were staged; the request transaction can still fail before commit.

INFO records normal workflow and request completion, WARNING records handled
domain errors such as missing or duplicate devices, and ERROR records
unexpected request failures. Unexpected errors include traceback frame
metadata without exception messages or source lines.

Redaction of known top-level sensitive field names is a last-resort safety net.
Developers must still avoid logging whole request bodies, personal data, and
nested sensitive structures; those are not covered by this redaction. Never
log passwords, tokens, credentials, or connection URLs. Application request
events exclude query strings. Uvicorn's separate access logs have their own
format and should be configured appropriately for production.

FastAPI builds `/openapi.json` from route declarations and their request and
response Pydantic models. The models provide field schemas and examples, while
the routes contribute paths, methods, response models, and documented status
codes.

Run the API tests with `pytest`.

Run `python -m examples.sqlite_crud_demo` to see CRUD operations against a
temporary SQLite database without affecting `netpulse.db`.
