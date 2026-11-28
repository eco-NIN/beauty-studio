from os import environ
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.auth import router as auth_router
from app.access import router as access_router
from app.bookings import router as bookings_router
from app.catalog import router as catalog_router
from app.manager_login import router as manager_login_router
from app.media import router as media_router


class HealthResponse(BaseModel):
    status: Literal["ok"]


app = FastAPI(title="Beauty Studio API", version="0.1.0")
app.include_router(auth_router)
app.include_router(access_router)
app.include_router(catalog_router)
app.include_router(bookings_router)
app.include_router(manager_login_router)
app.include_router(media_router)


@app.get("/api/health", tags=["system"])
def get_health() -> HealthResponse:
    return HealthResponse(status="ok")


if manager_dir := environ.get("MANAGER_DIST_DIR"):
    app.mount("/manager", StaticFiles(directory=manager_dir, html=True), name="manager")
