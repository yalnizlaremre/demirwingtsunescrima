from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.media import Media, MediaType
from app.schemas.school import SchoolMediaItem
from app.services.image_variants import variant_urls


async def get_school_gallery_map(
    db: AsyncSession, school_ids: list[str], public_only: bool = False
) -> dict[str, list[SchoolMediaItem]]:
    if not school_ids:
        return {}
    query = (
        select(Media)
        .where(Media.school_id.in_(school_ids), Media.media_type == MediaType.IMAGE.value)
        .order_by(Media.created_at.desc())
    )
    if public_only:
        # Tanitim sitesinde yalnizca yoneticinin yayinladigi gorseller gorunur
        query = query.where(Media.is_public == True)  # noqa: E712
    result = await db.execute(query)
    gallery_map: dict[str, list[SchoolMediaItem]] = {}
    for m in result.scalars().all():
        gallery_map.setdefault(m.school_id, []).append(
            SchoolMediaItem(
                id=str(m.id), file_url=m.file_url, title=m.title, file_size=m.file_size,
                **variant_urls(m.filename),
            )
        )
    return gallery_map
