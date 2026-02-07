from fastapi import APIRouter

from src.api.v1.health import router as health_router

v1_router = APIRouter(prefix="/v1" if False else "", tags=["v1"])

# Health endpoints are mounted at root level (no /v1 prefix)
v1_router.include_router(health_router, tags=["health"])
