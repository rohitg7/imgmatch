import asyncio
import json
import uuid
import zipfile
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from PIL import Image
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_tenant, get_db_session
from src.core.tenant import TenantContext
from src.models.db import Backdrop, BackdropMetadata, UploadBatch
from src.models.schemas import (
    BackdropDetailResponse,
    BackdropListResponse,
    BackdropResponse,
    BatchStatusResponse,
    FailureDetail,
    SkippedFileDetail,
    UploadResponse,
)
from src.pipeline.tasks import process_backdrop
from src.storage.object_store import get_storage

logger = structlog.get_logger(__name__)
router = APIRouter(tags=["backdrops"])

# Image file extensions we support
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@router.post("/upload")
async def upload_backdrops(
    file: UploadFile = File(...),
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
) -> UploadResponse:
    """Upload a ZIP file containing backdrop images."""
    logger.info("Starting backdrop upload",
                tenant_id=str(tenant.tenant_id),
                filename=file.filename,
                content_type=file.content_type)

    # Validate ZIP file
    if not file.filename or not file.filename.lower().endswith('.zip'):
        raise HTTPException(status_code=400, detail="File must be a ZIP archive")

    if file.content_type not in ("application/zip", "application/x-zip-compressed"):
        raise HTTPException(status_code=400, detail="Invalid content type, must be ZIP")

    try:
        # Read ZIP file
        zip_data = await file.read()
        logger.info("ZIP file read", size=len(zip_data))

        # Process ZIP contents
        with zipfile.ZipFile(BytesIO(zip_data), 'r') as zip_ref:
            file_list = zip_ref.namelist()

        valid_images = []
        skipped_details = []
        storage = get_storage()

        # Process each file in ZIP
        for file_path in file_list:
            filename = Path(file_path).name

            # Skip directories and system files
            if not filename or filename.startswith('.') or filename.startswith('__MACOSX'):
                continue

            # Check extension
            if Path(filename).suffix.lower() not in SUPPORTED_EXTENSIONS:
                skipped_details.append(
                    SkippedFileDetail(filename=filename, reason="Unsupported file type")
                )
                continue

            try:
                # Extract and validate image
                with zipfile.ZipFile(BytesIO(zip_data), 'r') as zip_ref:
                    image_data = zip_ref.read(file_path)

                # Try to open with Pillow to validate
                with Image.open(BytesIO(image_data)) as img:
                    if img.format not in ('JPEG', 'PNG', 'WEBP'):
                        skipped_details.append(
                            SkippedFileDetail(filename=filename, reason="Invalid image format")
                        )
                        continue

                # Store the image
                storage_path = f"{tenant.tenant_id}/backdrops/{uuid.uuid4()}_{filename}"
                stored_path = await storage.save(storage_path, image_data)

                valid_images.append({
                    "filename": filename,
                    "storage_path": stored_path,
                    "size": len(image_data)
                })

                logger.debug("Image stored", filename=filename, storage_path=stored_path)

            except Exception as e:
                logger.warning("Failed to process image", filename=filename, error=str(e))
                skipped_details.append(
                    SkippedFileDetail(filename=filename, reason=f"Processing error: {str(e)}")
                )

        if not valid_images:
            raise HTTPException(status_code=400, detail="No valid images found in ZIP")

        # Create upload batch
        batch = UploadBatch(
            tenant_id=tenant.tenant_id,
            status="accepted",
            total_images=len(valid_images),
            completed_count=0,
            failed_count=0
        )
        session.add(batch)
        await session.flush()  # Get the batch ID

        # Create backdrop records
        backdrop_ids = []
        for image_info in valid_images:
            backdrop = Backdrop(
                tenant_id=tenant.tenant_id,
                batch_id=batch.id,
                original_filename=image_info["filename"],
                storage_path=image_info["storage_path"],
                status="pending"
            )
            session.add(backdrop)
            await session.flush()
            backdrop_ids.append(backdrop.id)

        await session.commit()

        # Start background processing tasks
        for backdrop_id in backdrop_ids:
            asyncio.create_task(process_backdrop(backdrop_id))

        logger.info("Upload batch created",
                   batch_id=str(batch.id),
                   total_images=len(valid_images),
                   skipped=len(skipped_details))

        return UploadResponse(
            batch_id=str(batch.id),
            status="accepted",
            total_images_found=len(file_list),
            skipped=len(skipped_details),
            skipped_details=skipped_details,
            queued_for_processing=len(valid_images),
            status_url=f"/api/v1/backdrops/upload/{batch.id}/status",
            created_at=batch.created_at
        )

    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Invalid ZIP file")
    except Exception as e:
        logger.error("Upload processing failed", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to process upload")


@router.get("/upload/{batch_id}/status")
async def get_batch_status(
    batch_id: uuid.UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
) -> BatchStatusResponse:
    """Get the status of an upload batch."""

    # Get batch info
    result = await session.execute(
        select(UploadBatch)
        .where(
            and_(
                UploadBatch.id == batch_id,
                UploadBatch.tenant_id == tenant.tenant_id
            )
        )
    )
    batch = result.scalar_one_or_none()

    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Get failure details
    failures = []
    if batch.failed_count > 0:
        failed_result = await session.execute(
            select(Backdrop)
            .where(
                and_(
                    Backdrop.batch_id == batch_id,
                    Backdrop.status == "failed"
                )
            )
        )
        failed_backdrops = failed_result.scalars().all()

        failures = [
            FailureDetail(
                original_filename=bd.original_filename,
                backdrop_id=str(bd.id),
                stage=bd.error_stage or "unknown",
                error=bd.error_message or "Unknown error",
                retryable=bd.retryable
            )
            for bd in failed_backdrops
        ]

    # Calculate progress
    total_processed = batch.completed_count + batch.failed_count
    progress_pct = (total_processed / batch.total_images * 100) if batch.total_images > 0 else 0

    # Calculate duration
    duration_seconds = None
    if batch.completed_at and batch.created_at:
        duration_seconds = (batch.completed_at - batch.created_at).total_seconds()

    return BatchStatusResponse(
        batch_id=str(batch.id),
        status=batch.status,
        total=batch.total_images,
        completed=batch.completed_count,
        failed=batch.failed_count,
        pending=batch.total_images - total_processed,
        progress_pct=progress_pct,
        started_at=batch.created_at,
        completed_at=batch.completed_at,
        duration_seconds=duration_seconds,
        failures=failures,
        summary=None  # Could add summary stats later
    )


@router.post("/upload/{batch_id}/retry")
async def retry_failed_backdrops(
    batch_id: uuid.UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
) -> BatchStatusResponse:
    """Retry failed, retryable backdrops in a batch."""

    # Check batch exists and belongs to tenant
    result = await session.execute(
        select(UploadBatch)
        .where(
            and_(
                UploadBatch.id == batch_id,
                UploadBatch.tenant_id == tenant.tenant_id
            )
        )
    )
    batch = result.scalar_one_or_none()

    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Find failed, retryable backdrops
    failed_result = await session.execute(
        select(Backdrop)
        .where(
            and_(
                Backdrop.batch_id == batch_id,
                Backdrop.status == "failed",
                Backdrop.retryable
            )
        )
    )
    failed_backdrops = failed_result.scalars().all()

    if not failed_backdrops:
        logger.info("No retryable backdrops found", batch_id=str(batch_id))
    else:
        # Reset status and clear error info
        backdrop_ids = []
        for backdrop in failed_backdrops:
            backdrop.status = "pending"
            backdrop.error_message = None
            backdrop.error_stage = None
            backdrop.retryable = False
            backdrop_ids.append(backdrop.id)

        # Update batch status if it was completed/failed
        if batch.status in ("completed_with_errors", "failed"):
            batch.status = "processing"
            batch.completed_at = None

        await session.commit()

        # Start background processing
        for backdrop_id in backdrop_ids:
            asyncio.create_task(process_backdrop(backdrop_id))

        logger.info("Retrying backdrops",
                   batch_id=str(batch_id),
                   retry_count=len(backdrop_ids))

    # Return updated status
    return await get_batch_status(batch_id, tenant, session)


@router.get("/export")
async def export_backdrops(
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
):
    """Export all completed backdrops as a ZIP file with manifest."""

    # Get all completed backdrops for tenant
    result = await session.execute(
        select(Backdrop, BackdropMetadata)
        .outerjoin(BackdropMetadata, Backdrop.id == BackdropMetadata.backdrop_id)
        .where(
            and_(
                Backdrop.tenant_id == tenant.tenant_id,
                Backdrop.status == "completed"
            )
        )
    )

    backdrops_data = result.all()

    if not backdrops_data:
        raise HTTPException(status_code=404, detail="No completed backdrops to export")

    async def generate_zip():
        zip_buffer = BytesIO()
        storage = get_storage()
        manifest_data = {
            "export_timestamp": datetime.now(UTC).isoformat(),
            "tenant_id": str(tenant.tenant_id),
            "tenant_name": tenant.tenant_name,
            "total_backdrops": len(backdrops_data),
            "backdrops": []
        }

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for backdrop, metadata in backdrops_data:
                try:
                    # Load image from storage
                    image_data = await storage.get(backdrop.storage_path)

                    # Determine file extension from original filename
                    original_ext = Path(backdrop.original_filename).suffix or '.jpg'
                    export_filename = f"{backdrop.id}{original_ext}"

                    # Add image to ZIP
                    zip_file.writestr(export_filename, image_data)

                    # Add to manifest
                    backdrop_info = {
                        "id": str(backdrop.id),
                        "original_filename": backdrop.original_filename,
                        "export_filename": export_filename,
                        "created_at": backdrop.created_at.isoformat(),
                    }

                    if metadata:
                        backdrop_info["metadata"] = {
                            "room_type": metadata.room_type,
                            "dominant_colors": metadata.dominant_colors,
                            "wall_color": metadata.wall_color,
                            "wall_texture": metadata.wall_texture,
                            "lighting": metadata.lighting,
                            "interior_style": metadata.interior_style,
                            "furniture": metadata.furniture,
                            "mood": metadata.mood,
                            "suggested_painting_styles": metadata.suggested_painting_styles,
                            "room_size": metadata.room_size,
                        }

                    manifest_data["backdrops"].append(backdrop_info)

                except Exception as e:
                    logger.warning("Failed to export backdrop",
                                 backdrop_id=str(backdrop.id),
                                 error=str(e))

            # Add manifest
            zip_file.writestr("manifest.json", json.dumps(manifest_data, indent=2))

        zip_buffer.seek(0)
        return zip_buffer.getvalue()

    zip_data = await generate_zip()

    return StreamingResponse(
        BytesIO(zip_data),
        media_type="application/zip",
        headers={
            "Content-Disposition": (
                f"attachment; filename=backdrops-export-{tenant.tenant_name}-"
                f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.zip"
            )
        }
    )


@router.get("/{backdrop_id}/image")
async def get_backdrop_image(
    backdrop_id: uuid.UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
):
    """Serve the backdrop image file."""
    result = await session.execute(
        select(Backdrop).where(
            and_(
                Backdrop.id == backdrop_id,
                Backdrop.tenant_id == tenant.tenant_id,
            )
        )
    )
    backdrop = result.scalar_one_or_none()
    if not backdrop:
        raise HTTPException(status_code=404, detail="Backdrop not found")

    storage = get_storage()
    try:
        image_data = await storage.get(backdrop.storage_path)
    except Exception:
        raise HTTPException(status_code=404, detail="Image file not found")

    ext = Path(backdrop.original_filename).suffix.lower()
    content_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    content_type = content_types.get(ext, "application/octet-stream")

    return StreamingResponse(BytesIO(image_data), media_type=content_type)


@router.get("")
async def list_backdrops(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    room_type: str | None = Query(None, description="Filter by room type"),
    status: str | None = Query(None, description="Filter by status"),
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
) -> BackdropListResponse:
    """List backdrops with pagination and optional filters."""

    # Build query
    query = select(Backdrop, BackdropMetadata).outerjoin(
        BackdropMetadata, Backdrop.id == BackdropMetadata.backdrop_id
    ).where(Backdrop.tenant_id == tenant.tenant_id)

    # Apply filters
    if status:
        query = query.where(Backdrop.status == status)

    if room_type:
        query = query.where(BackdropMetadata.room_type == room_type)

    # Get total count
    count_query = select(func.count(Backdrop.id)).where(Backdrop.tenant_id == tenant.tenant_id)
    if status:
        count_query = count_query.where(Backdrop.status == status)
    if room_type:
        count_query = count_query.join(BackdropMetadata).where(
            BackdropMetadata.room_type == room_type
        )

    total_result = await session.execute(count_query)
    total = total_result.scalar()

    # Apply pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size).order_by(Backdrop.created_at.desc())

    result = await session.execute(query)
    backdrops_data = result.all()

    # Convert to response format
    items = []
    for backdrop, metadata in backdrops_data:
        metadata_dict = None
        if metadata:
            metadata_dict = {
                "room_type": metadata.room_type,
                "dominant_colors": metadata.dominant_colors,
                "wall_color": metadata.wall_color,
                "wall_texture": metadata.wall_texture,
                "lighting": metadata.lighting,
                "interior_style": metadata.interior_style,
                "furniture": metadata.furniture,
                "mood": metadata.mood,
                "suggested_painting_styles": metadata.suggested_painting_styles,
                "room_size": metadata.room_size,
            }

        items.append(BackdropResponse(
            id=backdrop.id,
            original_filename=backdrop.original_filename,
            status=backdrop.status,
            metadata=metadata_dict,
            created_at=backdrop.created_at,
            updated_at=backdrop.updated_at,
        ))

    return BackdropListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{backdrop_id}")
async def get_backdrop_detail(
    backdrop_id: uuid.UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
) -> BackdropDetailResponse:
    """Get full backdrop details including metadata."""

    result = await session.execute(
        select(Backdrop, BackdropMetadata)
        .outerjoin(BackdropMetadata, Backdrop.id == BackdropMetadata.backdrop_id)
        .where(
            and_(
                Backdrop.id == backdrop_id,
                Backdrop.tenant_id == tenant.tenant_id
            )
        )
    )

    backdrop_data = result.first()

    if not backdrop_data:
        raise HTTPException(status_code=404, detail="Backdrop not found")

    backdrop, metadata = backdrop_data

    response = BackdropDetailResponse(
        id=backdrop.id,
        original_filename=backdrop.original_filename,
        status=backdrop.status,
        created_at=backdrop.created_at,
        updated_at=backdrop.updated_at,
        metadata=None,
    )

    if metadata:
        # Add individual metadata fields
        response.room_type = metadata.room_type
        response.dominant_colors = metadata.dominant_colors
        response.wall_color = metadata.wall_color
        response.wall_texture = metadata.wall_texture
        response.lighting = metadata.lighting
        response.interior_style = metadata.interior_style
        response.furniture = metadata.furniture
        response.mood = metadata.mood
        response.suggested_painting_styles = metadata.suggested_painting_styles
        response.room_size = metadata.room_size
        response.raw_llm_response = metadata.raw_llm_response

        # Also populate the metadata dict for backwards compatibility
        response.metadata = {
            "room_type": metadata.room_type,
            "dominant_colors": metadata.dominant_colors,
            "wall_color": metadata.wall_color,
            "wall_texture": metadata.wall_texture,
            "lighting": metadata.lighting,
            "interior_style": metadata.interior_style,
            "furniture": metadata.furniture,
            "mood": metadata.mood,
            "suggested_painting_styles": metadata.suggested_painting_styles,
            "room_size": metadata.room_size,
        }

    return response


@router.delete("/{backdrop_id}")
async def delete_backdrop(
    backdrop_id: uuid.UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db_session),
):
    """Delete a backdrop from database and storage."""

    # Get the backdrop
    result = await session.execute(
        select(Backdrop)
        .where(
            and_(
                Backdrop.id == backdrop_id,
                Backdrop.tenant_id == tenant.tenant_id
            )
        )
    )
    backdrop = result.scalar_one_or_none()

    if not backdrop:
        raise HTTPException(status_code=404, detail="Backdrop not found")

    # Delete from storage
    try:
        storage = get_storage()
        await storage.delete(backdrop.storage_path)
        logger.info("Deleted backdrop from storage",
                   backdrop_id=str(backdrop_id),
                   storage_path=backdrop.storage_path)
    except Exception as e:
        logger.warning("Failed to delete from storage",
                      backdrop_id=str(backdrop_id),
                      error=str(e))

    # Delete from database (metadata will be cascade deleted)
    await session.delete(backdrop)
    await session.commit()

    logger.info("Backdrop deleted", backdrop_id=str(backdrop_id))

    return {"detail": "Backdrop deleted successfully"}
