from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.tenant import TenantContext
from src.db.session import get_db_session
from src.models.db import Tenant

api_key_header = APIKeyHeader(name=settings.API_KEY_HEADER, auto_error=False)


async def get_current_tenant(
    api_key: str | None = Security(api_key_header),
    db: AsyncSession = Depends(get_db_session),
) -> TenantContext:
    if api_key is None:
        raise HTTPException(status_code=401, detail="Missing API key")

    result = await db.execute(
        select(Tenant).where(Tenant.api_key == api_key, Tenant.is_active.is_(True))
    )
    tenant = result.scalar_one_or_none()

    if tenant is None:
        raise HTTPException(status_code=401, detail="Invalid or inactive API key")

    return TenantContext(
        tenant_id=tenant.id,
        tenant_name=tenant.name,
        api_key=tenant.api_key,
    )
