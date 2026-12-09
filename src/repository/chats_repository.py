import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_chats(
    database: AsyncSession,
    search: str | None,
    offset: int,
    limit: int,
    sort_by: str,
    sort_order: str,
    founder_id: uuid.UUID,
) -> tuple[list[dict[str, Any]], int]:
    """Fetch active Founder Chat summaries and their matching total count."""
    from_where = """
        FROM public.chat_sessions AS cs
        JOIN public.users AS u ON u.id = cs.user_id
        WHERE u.role = 'FOUNDER'
          AND u.is_active IS TRUE
          AND cs.is_active IS TRUE
    """
    from_where += "\n          AND cs.user_id = :founder_id"
    parameters: dict[str, Any] = {
        "limit": limit,
        "offset": offset,
        "founder_id": founder_id,
    }

    if search and search.strip():
        from_where += """
          AND (
              cs.chat_name ILIKE :search_pattern
              OR cs.chat_description ILIKE :search_pattern
              OR cs.context::text ILIKE :search_pattern
          )
        """
        parameters["search_pattern"] = f"%{search.strip()}%"

    total_count = await database.scalar(
        text(f"SELECT COUNT(*) {from_where}"),
        parameters,
    )

    sort_columns = {
        "chat_name": "cs.chat_name",
        "description": "cs.chat_description",
        "created_at": "cs.created_at",
    }
    sort_column = sort_columns[sort_by]
    direction = sort_order.upper()

    result = await database.execute(
        text(
            f"""
            SELECT
                cs.id AS chat_uuid,
                cs.chat_name,
                cs.chat_description AS description,
                cs.roadmap_id AS roadmap_uuid,
                cs.created_at
            {from_where}
            ORDER BY {sort_column} {direction}, cs.id ASC
            LIMIT :limit OFFSET :offset
            """
        ),
        parameters,
    )

    chats = []
    for row in result.mappings().all():
        chat = dict(row)
        if chat["roadmap_uuid"] is not None:
            chat["roadmap_uuid"] = str(chat["roadmap_uuid"])
        chats.append(chat)

    return chats, int(total_count or 0)
