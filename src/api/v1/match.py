import time
import uuid
from datetime import UTC, datetime

import httpx
import structlog
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_tenant, get_db_session
from src.core.tenant import TenantContext
from src.matching.embeddings import generate_embedding
from src.matching.similarity import find_similar_backdrops
from src.models.db import Backdrop
from src.models.schemas import MatchResponse, MatchResult

logger = structlog.get_logger(__name__)
router = APIRouter(tags=["matching"])


@router.post("")
async def match_painting(
    # JSON body parameters (when using application/json)
    painting_url: str | None = None,
    top_n: int = 5,
    include_metadata: bool = True,
    # Form parameters (when using multipart/form-data)
    painting_file: UploadFile | None = File(None),
    # Dependencies
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
) -> MatchResponse:
    """
    Find similar backdrops for a painting image.

    Accepts either:
    - JSON body with painting_url
    - Multipart form with painting_file upload
    """
    start_time = time.time()
    request_id = str(uuid.uuid4())

    logger.info("Starting painting match",
                request_id=request_id,
                tenant_id=str(tenant.tenant_id),
                has_url=painting_url is not None,
                has_file=painting_file is not None)

    # Validate input - exactly one source must be provided
    if not painting_url and not painting_file:
        raise HTTPException(
            status_code=400,
            detail="Either painting_url or painting_file must be provided"
        )

    if painting_url and painting_file:
        raise HTTPException(
            status_code=400,
            detail="Cannot provide both painting_url and painting_file"
        )

    # Get painting image data
    try:
        if painting_url:
            painting_source = f"url:{painting_url}"
            image_data = await _download_image(painting_url)
        else:
            painting_source = f"file:{painting_file.filename}"
            image_data = await painting_file.read()

            # Validate file type
            if painting_file.content_type and not painting_file.content_type.startswith('image/'):
                raise HTTPException(status_code=400, detail="File must be an image")

    except Exception as e:
        logger.error("Failed to get painting image",
                    request_id=request_id,
                    error=str(e))
        raise HTTPException(status_code=400, detail=f"Failed to process image: {str(e)}")

    # Generate embedding for painting
    try:
        painting_embedding = generate_embedding(image_data)
        logger.info("Generated painting embedding",
                   request_id=request_id,
                   embedding_dims=len(painting_embedding))
    except Exception as e:
        logger.error("Failed to generate embedding",
                    request_id=request_id,
                    error=str(e))
        raise HTTPException(status_code=500, detail="Failed to generate embedding")

    # Get total number of available backdrops for search stats
    total_result = await session.execute(
        select(func.count(Backdrop.id))
        .where(
            Backdrop.tenant_id == tenant.tenant_id,
            Backdrop.status == "completed",
            Backdrop.embedding.is_not(None)
        )
    )
    total_backdrops = total_result.scalar()

    if total_backdrops == 0:
        logger.warning("No backdrops available for matching",
                      request_id=request_id,
                      tenant_id=str(tenant.tenant_id))
        return MatchResponse(
            request_id=request_id,
            painting_source=painting_source,
            matched_at=datetime.now(UTC),
            results=[],
            total_backdrops_searched=0,
            processing_time_ms=round((time.time() - start_time) * 1000, 2),
        )

    # Find similar backdrops
    try:
        similar_backdrops = await find_similar_backdrops(
            session=session,
            tenant_id=str(tenant.tenant_id),
            embedding=painting_embedding,
            top_n=top_n,
            include_metadata=include_metadata,
        )

        logger.info("Found similar backdrops",
                   request_id=request_id,
                   count=len(similar_backdrops))

    except Exception as e:
        logger.error("Similarity search failed",
                    request_id=request_id,
                    error=str(e))
        raise HTTPException(status_code=500, detail="Similarity search failed")

    # Format results
    results = []
    for i, backdrop in enumerate(similar_backdrops):
        result = MatchResult(
            rank=i + 1,
            backdrop_id=backdrop["backdrop_id"],
            score=backdrop["score"],
            metadata=backdrop.get("metadata") if include_metadata else None,
        )
        results.append(result)

    processing_time = round((time.time() - start_time) * 1000, 2)

    logger.info("Match completed",
               request_id=request_id,
               results_count=len(results),
               processing_time_ms=processing_time)

    return MatchResponse(
        request_id=request_id,
        painting_source=painting_source,
        matched_at=datetime.now(UTC),
        results=results,
        total_backdrops_searched=total_backdrops,
        processing_time_ms=processing_time,
    )


async def _download_image(url: str) -> bytes:
    """Download image from URL with validation."""
    if not url.startswith(('http://', 'https://')):
        raise ValueError("Invalid URL scheme, must be http or https")

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(url)
            response.raise_for_status()

            # Check content type
            content_type = response.headers.get('content-type', '').lower()
            if not content_type.startswith('image/'):
                raise ValueError(f"URL does not point to an image (content-type: {content_type})")

            # Check size (limit to 50MB)
            content_length = response.headers.get('content-length')
            if content_length and int(content_length) > 50 * 1024 * 1024:
                raise ValueError("Image too large (>50MB)")

            image_data = response.content
            if len(image_data) > 50 * 1024 * 1024:
                raise ValueError("Image too large (>50MB)")

            return image_data

        except httpx.TimeoutException:
            raise ValueError("Request timed out")
        except httpx.HTTPStatusError as e:
            raise ValueError(f"HTTP {e.response.status_code}: Failed to download image")
        except Exception as e:
            raise ValueError(f"Download failed: {str(e)}")
