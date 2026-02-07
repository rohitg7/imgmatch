from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.session import get_db_session
from src.models.schemas import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", database=False, version="0.1.0")


@router.get("/ready", response_model=HealthResponse)
async def ready(db: AsyncSession = Depends(get_db_session)) -> HealthResponse:
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    if not db_ok:
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail="Database not available")

    return HealthResponse(status="ok", database=db_ok, version="0.1.0")
