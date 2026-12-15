from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.models import HealthResponse
from app.dependencies import get_db

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/health/db", response_model=HealthResponse)
def health_db(db: Session = Depends(get_db)) -> HealthResponse:
    """Also touches the database (one `SELECT 1`, no data read). The keep-awake ping uses it:
    the free Neon database falls asleep too, and the first visitor would wait for it."""
    db.execute(text("SELECT 1"))
    return HealthResponse(status="ok")
