import random
import uuid
from datetime import UTC, datetime
from io import BytesIO

import structlog
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.session import async_session_factory
from src.models.db import Backdrop, BackdropMetadata, UploadBatch
from src.storage.object_store import get_storage

logger = structlog.get_logger(__name__)


def generate_dummy_embedding() -> list[float]:
    """Generate a random 768-dimensional embedding as placeholder for SigLIP 2."""
    return [random.uniform(-1.0, 1.0) for _ in range(768)]


def generate_dummy_metadata(image: Image.Image) -> dict:
    """Generate placeholder metadata based on basic image properties."""
    return {
        "room_type": "unknown",
        "dominant_colors": [],
        "wall_color": "unknown",
        "wall_texture": "unknown",
        "lighting": "unknown",
        "interior_style": "unknown",
        "furniture": [],
        "mood": "neutral",
        "suggested_painting_styles": [],
        "room_size": "medium",
        "raw_llm_response": {
            "image_width": image.width,
            "image_height": image.height,
            "image_mode": image.mode,
            "image_format": getattr(image, "format", "unknown"),
        },
    }


async def process_backdrop(backdrop_id: uuid.UUID) -> None:
    """
    Process a single backdrop: validate image, generate embedding and metadata.
    This is a simplified version using dummy data instead of real ML models.
    """
    logger.info("Starting backdrop processing", backdrop_id=str(backdrop_id))

    async with async_session_factory() as session:
        try:
            # Get the backdrop record
            result = await session.execute(
                select(Backdrop).where(Backdrop.id == backdrop_id)
            )
            backdrop = result.scalar_one_or_none()

            if not backdrop:
                logger.error("Backdrop not found", backdrop_id=str(backdrop_id))
                return

            # Update status to processing
            backdrop.status = "processing"
            await session.commit()

            # Get storage and load image
            storage = get_storage()

            try:
                image_data = await storage.get(backdrop.storage_path)
                logger.info("Loaded image from storage",
                          storage_path=backdrop.storage_path,
                          data_size=len(image_data))
            except Exception as e:
                await _mark_backdrop_failed(session, backdrop, "storage", str(e), True)
                return

            # Validate and process image
            try:
                image = Image.open(BytesIO(image_data))
                # Basic validation
                if image.mode not in ("RGB", "RGBA", "L"):
                    image = image.convert("RGB")

                logger.info("Image validated",
                          size=image.size,
                          mode=image.mode,
                          format=getattr(image, "format", "unknown"))

                # Generate dummy embedding and metadata
                embedding = generate_dummy_embedding()
                metadata_dict = generate_dummy_metadata(image)
                image.close()

            except Exception as e:
                await _mark_backdrop_failed(session, backdrop, "image_processing", str(e), False)
                return

            # Store embedding in backdrop
            backdrop.embedding = embedding
            backdrop.status = "completed"
            backdrop.updated_at = datetime.now(UTC)

            # Create metadata record
            metadata = BackdropMetadata(
                backdrop_id=backdrop.id,
                room_type=metadata_dict["room_type"],
                dominant_colors=metadata_dict["dominant_colors"],
                wall_color=metadata_dict["wall_color"],
                wall_texture=metadata_dict["wall_texture"],
                lighting=metadata_dict["lighting"],
                interior_style=metadata_dict["interior_style"],
                furniture=metadata_dict["furniture"],
                mood=metadata_dict["mood"],
                suggested_painting_styles=metadata_dict["suggested_painting_styles"],
                room_size=metadata_dict["room_size"],
                raw_llm_response=metadata_dict["raw_llm_response"],
            )
            session.add(metadata)

            # Update batch counts
            await _update_batch_progress(session, backdrop.batch_id)

            await session.commit()

            logger.info("Backdrop processing completed successfully",
                       backdrop_id=str(backdrop_id))

        except Exception as e:
            logger.error("Unexpected error in backdrop processing",
                        backdrop_id=str(backdrop_id),
                        error=str(e))
            await _mark_backdrop_failed(session, backdrop, "unknown", str(e), True)


async def _mark_backdrop_failed(
    session: AsyncSession,
    backdrop: Backdrop,
    stage: str,
    error: str,
    retryable: bool
) -> None:
    """Mark a backdrop as failed and update batch counts."""
    backdrop.status = "failed"
    backdrop.error_stage = stage
    backdrop.error_message = error
    backdrop.retryable = retryable
    backdrop.updated_at = datetime.now(UTC)

    await _update_batch_progress(session, backdrop.batch_id)
    await session.commit()

    logger.error("Backdrop marked as failed",
                backdrop_id=str(backdrop.id),
                stage=stage,
                error=error,
                retryable=retryable)


async def _update_batch_progress(session: AsyncSession, batch_id: uuid.UUID) -> None:
    """Update the progress counters for a batch."""
    # Get current counts
    result = await session.execute(
        select(Backdrop.status, func.count(Backdrop.id))
        .where(Backdrop.batch_id == batch_id)
        .group_by(Backdrop.status)
    )

    counts = dict(result.fetchall())
    completed_count = counts.get("completed", 0)
    failed_count = counts.get("failed", 0)

    # Update batch
    batch_result = await session.execute(
        select(UploadBatch).where(UploadBatch.id == batch_id)
    )
    batch = batch_result.scalar_one()

    batch.completed_count = completed_count
    batch.failed_count = failed_count

    # Check if batch is complete
    total_processed = completed_count + failed_count
    if total_processed >= batch.total_images:
        if failed_count == 0:
            batch.status = "completed"
        elif completed_count > 0:
            batch.status = "completed_with_errors"
        else:
            batch.status = "failed"
        batch.completed_at = datetime.now(UTC)
    elif total_processed > 0:
        batch.status = "processing"
