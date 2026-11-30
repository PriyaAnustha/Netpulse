"""FastAPI application entry point."""

from fastapi import FastAPI

from app.routes.devices import alerts_router, health_router, router as devices_router

app = FastAPI(title="Device Management API", version="1.0.0")
app.include_router(devices_router)
app.include_router(alerts_router)
app.include_router(health_router)
