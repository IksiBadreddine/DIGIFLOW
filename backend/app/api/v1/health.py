from __future__ import annotations

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from app.core.database import check_database
from app.core.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health/live", response_model=HealthResponse)
def live(request: Request):
    settings = request.app.state.settings
    return HealthResponse(status="ok", checks={"application": "ok"}, version=settings.app_version)


@router.get("/health/ready", response_model=HealthResponse)
def ready(request: Request):
    settings = request.app.state.settings
    checks: dict[str, str] = {}
    try:
        check_database()
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unavailable"
    if checks["database"] != "ok":
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready", "checks": checks, "version": settings.app_version},
        )
    return HealthResponse(status="ready", checks=checks, version=settings.app_version)
