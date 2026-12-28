import logging

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionDep
from app.schemas.health import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> HealthResponse:
    """The process is up. Does not touch the database."""
    return HealthResponse()


@router.get("/ready")
def ready(session: SessionDep) -> HealthResponse:
    """The API can serve traffic, which requires a reachable database."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        # Log only the type: driver messages can include connection details.
        logger.error("Readiness check failed: %s", type(exc).__name__)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database unavailable"
        ) from exc
    return HealthResponse()
