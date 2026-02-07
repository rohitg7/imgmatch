from dataclasses import dataclass
from uuid import UUID


@dataclass
class TenantContext:
    tenant_id: UUID
    tenant_name: str
    api_key: str
