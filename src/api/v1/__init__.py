from fastapi import APIRouter

from src.api.v1.backdrops import router as backdrops_router
from src.api.v1.match import router as match_router

v1_router = APIRouter(prefix="/api/v1", tags=["v1"])

# Backdrop endpoints
v1_router.include_router(backdrops_router, prefix="/backdrops", tags=["backdrops"])

# Match endpoints
v1_router.include_router(match_router, prefix="/match", tags=["matching"])
