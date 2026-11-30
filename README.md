# Device Management API

A small FastAPI modular monolith with route, service, repository, and event
responsibilities. Device records and alerts are stored in memory and reset
when the application restarts.

Install dependencies with `pip install -r requirements.txt`, then start the
API from the project root:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API documentation.

FastAPI builds `/openapi.json` from route declarations and their request and
response Pydantic models. The models provide field schemas and examples, while
the routes contribute paths, methods, response models, and documented status
codes.

Run the API tests with `pytest`.
