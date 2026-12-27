"""System health check router."""

from fastapi import APIRouter

from app.core.config import settings
from app.core.database import check_db_connection
from app.schemas.common import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Verify API and database connectivity")
def health_check() -> HealthResponse:
    db_ok = False
    try:
        db_ok = check_db_connection()
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_connected=db_ok,
        scheduler_enabled=settings.enable_scheduler,
    )
