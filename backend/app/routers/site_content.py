from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.auth import require_manage_site_content
from app.models.user import User
from app.models.site_content import SiteContent
from app.schemas.site_content import (
    SiteContentCreate,
    SiteContentUpdate,
    SiteContentResponse,
    SiteContentListResponse,
)

router = APIRouter()


@router.get("/", response_model=SiteContentListResponse)
async def list_site_content(
    current_user: User = Depends(require_manage_site_content),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SiteContent).order_by(SiteContent.slug, SiteContent.display_order, SiteContent.created_at))
    items = result.scalars().all()
    return SiteContentListResponse(items=[SiteContentResponse.model_validate(c) for c in items])


@router.post("/", response_model=SiteContentResponse)
async def create_site_content(
    data: SiteContentCreate,
    current_user: User = Depends(require_manage_site_content),
    db: AsyncSession = Depends(get_db),
):
    content = SiteContent(**data.model_dump())
    # Yeni blok, ayni sayfadaki bloklarin en sonuna eklenir
    max_order = await db.scalar(
        select(func.max(SiteContent.display_order)).where(SiteContent.slug == content.slug)
    )
    content.display_order = (max_order or 0) + 10
    db.add(content)
    await db.commit()
    await db.refresh(content)
    return SiteContentResponse.model_validate(content)


@router.put("/{content_id}", response_model=SiteContentResponse)
async def update_site_content(
    content_id: str,
    data: SiteContentUpdate,
    current_user: User = Depends(require_manage_site_content),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SiteContent).where(SiteContent.id == content_id))
    content = result.scalar_one_or_none()
    if not content:
        raise HTTPException(status_code=404, detail="İçerik bulunamadı")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(content, field, value)

    await db.commit()
    await db.refresh(content)
    return SiteContentResponse.model_validate(content)


@router.post("/{content_id}/move", response_model=SiteContentListResponse)
async def move_site_content(
    content_id: str,
    direction: str,
    current_user: User = Depends(require_manage_site_content),
    db: AsyncSession = Depends(get_db),
):
    """Blogu ayni sayfa (slug) icinde bir yukari (`up`) ya da asagi (`down`) tasir."""
    if direction not in ("up", "down"):
        raise HTTPException(status_code=400, detail="Yön 'up' ya da 'down' olmalı")
    content = await db.get(SiteContent, content_id)
    if not content:
        raise HTTPException(status_code=404, detail="İçerik bulunamadı")

    result = await db.execute(
        select(SiteContent)
        .where(SiteContent.slug == content.slug)
        .order_by(SiteContent.display_order, SiteContent.created_at)
    )
    siblings = list(result.scalars().all())
    idx = next(i for i, c in enumerate(siblings) if c.id == content.id)
    target = idx - 1 if direction == "up" else idx + 1
    if 0 <= target < len(siblings):
        siblings[idx], siblings[target] = siblings[target], siblings[idx]
    # Sirayi 10'ar araliklarla yeniden yaz (esit/eski degerler de duzelir)
    for i, c in enumerate(siblings):
        c.display_order = (i + 1) * 10
    await db.commit()

    result = await db.execute(
        select(SiteContent).order_by(SiteContent.slug, SiteContent.display_order, SiteContent.created_at)
    )
    return SiteContentListResponse(
        items=[SiteContentResponse.model_validate(c) for c in result.scalars().all()]
    )


@router.delete("/{content_id}")
async def delete_site_content(
    content_id: str,
    current_user: User = Depends(require_manage_site_content),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SiteContent).where(SiteContent.id == content_id))
    content = result.scalar_one_or_none()
    if not content:
        raise HTTPException(status_code=404, detail="İçerik bulunamadı")

    await db.delete(content)
    await db.commit()
    return {"message": "İçerik silindi"}
