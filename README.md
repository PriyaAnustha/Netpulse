# Device Management API

A small FastAPI modular monolith with route, service, repository, and event
responsibilities. Device records and alerts are stored in the local SQLite
database `netpulse.db` and persist across application restarts. Tables are
created on startup; each request uses a managed database session.

Install dependencies with `pip install -r requirements.txt`, then start the
API from the project root:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API documentation.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports
async endpoints such as the simulated probe, unlike the older synchronous WSGI
interface. The probe currently performs its synchronous SQLAlchemy lookup in
its async route, which can block the event loop; this is a small-lab trade-off.
For production, offload that lookup to a worker thread or use an async driver.

FastAPI builds `/openapi.json` from route declarations and their request and
response Pydantic models. The models provide field schemas and examples, while
the routes contribute paths, methods, response models, and documented status
codes.

Run the API tests with `pytest`.

Run `python -m examples.sqlite_crud_demo` to see CRUD operations against a
temporary SQLite database without affecting `netpulse.db`.
