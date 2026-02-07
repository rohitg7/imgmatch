from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class TenantBase(BaseModel):
    name: str


class TenantCreate(TenantBase):
    pass


class TenantResponse(TenantBase):
    id: UUID
    api_key: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class HealthResponse(BaseModel):
    status: str
    version: str


class ReadyResponse(BaseModel):
    status: str
    database: bool
    version: str


class ErrorResponse(BaseModel):
    detail: str


# Stage 2 Schemas
class SkippedFileDetail(BaseModel):
    filename: str
    reason: str


class UploadResponse(BaseModel):
    batch_id: str
    status: str
    total_images_found: int
    skipped: int
    skipped_details: list[SkippedFileDetail]
    queued_for_processing: int
    status_url: str
    created_at: datetime


class FailureDetail(BaseModel):
    original_filename: str
    backdrop_id: str
    stage: str
    error: str
    retryable: bool


class BatchStatusResponse(BaseModel):
    batch_id: str
    status: str
    total: int
    completed: int
    failed: int
    pending: int
    progress_pct: float
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float | None
    failures: list[FailureDetail]
    summary: dict | None


# Stage 3 Schemas
class BackdropResponse(BaseModel):
    id: UUID
    original_filename: str
    status: str
    metadata: dict | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BackdropListResponse(BaseModel):
    items: list[BackdropResponse]
    total: int
    page: int
    page_size: int


class BackdropDetailResponse(BackdropResponse):
    room_type: str | None = None
    dominant_colors: list | None = None
    wall_color: str | None = None
    wall_texture: str | None = None
    lighting: str | None = None
    interior_style: str | None = None
    furniture: list | None = None
    mood: str | None = None
    suggested_painting_styles: list | None = None
    room_size: str | None = None
    raw_llm_response: dict | None = None


# Stage 4 Schemas
class MatchRequest(BaseModel):
    painting_url: str | None = None
    top_n: int = 5
    include_metadata: bool = True


class MatchResult(BaseModel):
    rank: int
    backdrop_id: UUID
    score: float
    metadata: dict | None = None


class MatchResponse(BaseModel):
    request_id: str
    painting_source: str
    matched_at: datetime
    results: list[MatchResult]
    total_backdrops_searched: int
    processing_time_ms: float
    tier: str = "basic"
    llm_reranked: bool = False
