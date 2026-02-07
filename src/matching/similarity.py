from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def find_similar_backdrops(
    session: AsyncSession,
    tenant_id: str,
    embedding: list[float],
    top_n: int = 5,
    include_metadata: bool = True,
) -> list[dict[str, Any]]:
    """
    Find similar backdrops using pgvector cosine distance.

    Args:
        session: Database session
        tenant_id: Tenant UUID as string
        embedding: Query embedding vector (768 dimensions)
        top_n: Number of results to return
        include_metadata: Whether to include metadata in results

    Returns:
        List of dicts with backdrop info and similarity scores
    """
    # Convert embedding to PostgreSQL array format
    embedding_str = "[" + ",".join(map(str, embedding)) + "]"

    if include_metadata:
        query = text("""
            SELECT
                b.id,
                b.original_filename,
                b.created_at,
                b.updated_at,
                (b.embedding <=> :embedding) as distance,
                m.room_type,
                m.dominant_colors,
                m.wall_color,
                m.wall_texture,
                m.lighting,
                m.interior_style,
                m.furniture,
                m.mood,
                m.suggested_painting_styles,
                m.room_size
            FROM backdrops b
            LEFT JOIN backdrop_metadata m ON b.id = m.backdrop_id
            WHERE b.tenant_id = :tenant_id
                AND b.status = 'completed'
                AND b.embedding IS NOT NULL
            ORDER BY b.embedding <=> :embedding
            LIMIT :top_n
        """)
    else:
        query = text("""
            SELECT
                b.id,
                b.original_filename,
                b.created_at,
                b.updated_at,
                (b.embedding <=> :embedding) as distance
            FROM backdrops b
            WHERE b.tenant_id = :tenant_id
                AND b.status = 'completed'
                AND b.embedding IS NOT NULL
            ORDER BY b.embedding <=> :embedding
            LIMIT :top_n
        """)

    result = await session.execute(
        query,
        {
            "embedding": embedding_str,
            "tenant_id": tenant_id,
            "top_n": top_n
        }
    )

    results = []
    for row in result.fetchall():
        # Convert cosine distance to similarity score (1 - distance)
        # Distance ranges from 0 (identical) to 2 (opposite)
        similarity_score = max(0.0, 1.0 - row.distance)

        result_dict = {
            "backdrop_id": row.id,
            "original_filename": row.original_filename,
            "score": similarity_score,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

        if include_metadata and hasattr(row, 'room_type'):
            metadata = {
                "room_type": row.room_type,
                "dominant_colors": row.dominant_colors,
                "wall_color": row.wall_color,
                "wall_texture": row.wall_texture,
                "lighting": row.lighting,
                "interior_style": row.interior_style,
                "furniture": row.furniture,
                "mood": row.mood,
                "suggested_painting_styles": row.suggested_painting_styles,
                "room_size": row.room_size,
            }
            result_dict["metadata"] = metadata

        results.append(result_dict)

    return results
