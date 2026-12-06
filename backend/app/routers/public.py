from fastapi import APIRouter, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends

from app.database import get_db
from app.models.school import School
from app.models.user import User, UserStatus
from app.models.student import Student
from app.models.site_content import SiteContent
from app.models.media import Media
from app.schemas.school import PublicSchoolResponse
from app.schemas.public import PublicInstructorResponse, PublicInstructorListResponse
from app.schemas.site_content import SiteContentResponse, SiteContentListResponse
from app.services.school_gallery import get_school_gallery_map
from app.services.image_variants import variant_urls

router = APIRouter()


def _to_public_school_response(school: School, media=None) -> PublicSchoolResponse:
    return PublicSchoolResponse(
        id=str(school.id),
        name=school.name,
        address=school.address,
        description=school.description,
        phone=school.phone,
        cover_image_url=school.cover_image_url,
        long_description=school.long_description,
        youtube_url=school.youtube_url,
        media=media or [],
    )


@router.get("/schools", response_model=list[PublicSchoolResponse])
async def public_list_schools(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(School).where(School.is_active == True).order_by(School.created_at.desc())
    )
    schools = result.scalars().all()
    gallery_map = await get_school_gallery_map(db, [s.id for s in schools], public_only=True)
    return [_to_public_school_response(s, gallery_map.get(s.id)) for s in schools]


@router.get("/schools/{school_id}", response_model=PublicSchoolResponse)
async def public_get_school(school_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(School).where(School.id == school_id, School.is_active == True)
    )
    school = result.scalar_one_or_none()
    if not school:
        raise HTTPException(status_code=404, detail="Okul bulunamadı")
    gallery_map = await get_school_gallery_map(db, [school.id], public_only=True)
    return _to_public_school_response(school, gallery_map.get(school.id))


@router.get("/instructors", response_model=PublicInstructorListResponse)
async def public_list_instructors(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(User)
        # Askiya alinmis/onay bekleyen bir hesap "one cikan" isaretli kalsa bile
        # tanitim sitesinde gorunmemeli.
        .where(User.is_featured_instructor == True, User.status == UserStatus.ACTIVE.value)
        .order_by(User.display_order.asc(), User.created_at.asc())
    )
    instructors = result.scalars().all()
    return PublicInstructorListResponse(
        items=[PublicInstructorResponse.model_validate(u) for u in instructors]
    )


@router.get("/content", response_model=SiteContentListResponse)
async def public_list_content(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SiteContent))
    items = result.scalars().all()
    return SiteContentListResponse(items=[SiteContentResponse.model_validate(c) for c in items])


@router.get("/content/{slug}", response_model=SiteContentListResponse)
async def public_get_content(slug: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(SiteContent).where(SiteContent.slug == slug).order_by(SiteContent.display_order.asc(), SiteContent.created_at.asc())
    )
    items = result.scalars().all()
    return SiteContentListResponse(items=[SiteContentResponse.model_validate(c) for c in items])


@router.get("/stats")
async def public_stats(db: AsyncSession = Depends(get_db)):
    schools = await db.scalar(
        select(func.count()).select_from(School).where(School.is_active == True)
    )
    students = await db.scalar(select(func.count()).select_from(Student))
    instructors = await db.scalar(
        select(func.count()).select_from(User).where(User.is_featured_instructor == True)
    )
    return {"schools": schools, "students": students, "instructors": instructors}


@router.get("/media")
async def public_list_media(
    media_type: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Media).where(Media.is_public == True).order_by(Media.created_at.desc())
    if media_type:
        query = query.where(Media.media_type == media_type)
    result = await db.execute(query)
    media_list = result.scalars().all()

    return [
        {
            "id": str(m.id),
            "media_type": m.media_type,
            "title": m.title,
            "file_url": m.file_url,
            **variant_urls(m.filename if m.media_type == "IMAGE" else None),
            "youtube_url": m.youtube_url,
            "created_at": m.created_at.isoformat(),
        }
        for m in media_list
    ]
