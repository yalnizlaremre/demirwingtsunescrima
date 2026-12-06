from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.auth import get_current_user, require_manager_or_above
from app.models.user import User, UserRole
from app.models.school import SchoolManager
from app.models.lesson import Lesson, LessonType, LESSON_DURATION
from app.models.attendance import Attendance
from app.models.student import Student, StudentProgress
from app.services.grade_hours import update_progress_hours
from app.schemas.lesson import LessonCreate, LessonUpdate, LessonResponse, LessonListResponse

router = APIRouter()


@router.get("/", response_model=LessonListResponse)
async def list_lessons(
    school_id: str | None = None,
    branch: str | None = None,
    lesson_type: str | None = None,
    schedule_id: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Lesson).options(selectinload(Lesson.school), selectinload(Lesson.attendances))
    count_query = select(func.count(Lesson.id))

    if current_user.role == UserRole.MANAGER.value:
        school_ids_q = select(SchoolManager.school_id).where(
            SchoolManager.user_id == current_user.id
        )
        query = query.where(Lesson.school_id.in_(school_ids_q))
        count_query = count_query.where(Lesson.school_id.in_(school_ids_q))

    if school_id:
        query = query.where(Lesson.school_id == school_id)
        count_query = count_query.where(Lesson.school_id == school_id)
    if branch:
        query = query.where(Lesson.branch == branch)
        count_query = count_query.where(Lesson.branch == branch)
    if lesson_type:
        query = query.where(Lesson.lesson_type == lesson_type)
        count_query = count_query.where(Lesson.lesson_type == lesson_type)
    if schedule_id:
        query = query.where(Lesson.schedule_id == schedule_id)
        count_query = count_query.where(Lesson.schedule_id == schedule_id)

    total_result = await db.execute(count_query)
    total = total_result.scalar()

    result = await db.execute(
        query.order_by(Lesson.lesson_date.desc(), Lesson.id).offset(skip).limit(limit)
    )
    lessons = result.scalars().unique().all()

    return LessonListResponse(
        items=[
            LessonResponse(
                id=str(l.id),
                school_id=str(l.school_id),
                branch=l.branch,
                lesson_type=l.lesson_type,
                lesson_date=l.lesson_date,
                duration_hours=float(l.duration_hours),
                created_by=str(l.created_by) if l.created_by else None,
                notes=l.notes,
                created_at=l.created_at,
                school_name=l.school.name if l.school else None,
                attendance_count=len(l.attendances) if l.attendances else 0,
                schedule_id=str(l.schedule_id) if l.schedule_id else None,
            )
            for l in lessons
        ],
        total=total,
    )


@router.post("/", response_model=LessonResponse)
async def create_lesson(
    data: LessonCreate,
    current_user: User = Depends(require_manager_or_above),
    db: AsyncSession = Depends(get_db),
):
    # MANAGER check: only own school
    if current_user.role == UserRole.MANAGER.value:
        manager_schools = await db.execute(
            select(SchoolManager.school_id).where(SchoolManager.user_id == current_user.id)
        )
        school_ids = [row[0] for row in manager_schools.all()]
        if data.school_id not in school_ids:
            raise HTTPException(status_code=403, detail="Bu okul için ders oluşturamazsınız")

    lt = LessonType(data.lesson_type)
    duration = data.duration_hours if data.duration_hours is not None else LESSON_DURATION[lt]

    lesson = Lesson(
        school_id=data.school_id,
        branch=data.branch,
        lesson_type=data.lesson_type,
        lesson_date=data.lesson_date,
        duration_hours=duration,
        created_by=current_user.id,
        notes=data.notes,
    )
    db.add(lesson)
    await db.commit()
    await db.refresh(lesson)

    return LessonResponse(
        id=str(lesson.id),
        school_id=str(lesson.school_id),
        branch=lesson.branch,
        lesson_type=lesson.lesson_type,
        lesson_date=lesson.lesson_date,
        duration_hours=float(lesson.duration_hours),
        created_by=str(lesson.created_by) if lesson.created_by else None,
        notes=lesson.notes,
        created_at=lesson.created_at,
    )


@router.get("/{lesson_id}", response_model=LessonResponse)
async def get_lesson(
    lesson_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Lesson)
        .options(selectinload(Lesson.school), selectinload(Lesson.attendances))
        .where(Lesson.id == lesson_id)
    )
    lesson = result.scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")

    if current_user.role == UserRole.MANAGER.value:
        manager_schools = await db.execute(
            select(SchoolManager.school_id).where(SchoolManager.user_id == current_user.id)
        )
        if lesson.school_id not in [row[0] for row in manager_schools.all()]:
            raise HTTPException(status_code=403, detail="Bu ders sizin okulunuzda değil")

    return LessonResponse(
        id=str(lesson.id),
        school_id=str(lesson.school_id),
        branch=lesson.branch,
        lesson_type=lesson.lesson_type,
        lesson_date=lesson.lesson_date,
        duration_hours=float(lesson.duration_hours),
        created_by=str(lesson.created_by) if lesson.created_by else None,
        notes=lesson.notes,
        created_at=lesson.created_at,
        school_name=lesson.school.name if lesson.school else None,
        attendance_count=len(lesson.attendances) if lesson.attendances else 0,
    )


@router.put("/{lesson_id}", response_model=LessonResponse)
async def update_lesson(
    lesson_id: str,
    data: LessonUpdate,
    current_user: User = Depends(require_manager_or_above),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Lesson)
        .options(selectinload(Lesson.school), selectinload(Lesson.attendances))
        .where(Lesson.id == lesson_id)
    )
    lesson = result.scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")

    if current_user.role == UserRole.MANAGER.value:
        manager_schools = await db.execute(
            select(SchoolManager.school_id).where(SchoolManager.user_id == current_user.id)
        )
        school_ids = [row[0] for row in manager_schools.all()]
        if lesson.school_id not in school_ids:
            raise HTTPException(status_code=403, detail="Bu ders sizin okulunuzda değil")

    update_data = data.model_dump(exclude_unset=True)

    # Yoklama alinmis bir derste brans/tur GERCEKTEN degisirse, o yoklamalarla
    # zaten islenmis StudentProgress saatleri yanlis branşta kalir - bunu engelle.
    # (Ayni degeri tekrar gondermek - ornek: form her zaman mevcut degeri yolluyor -
    # engellenmemeli, sadece gercek bir degisiklik denemesi engellenir.)
    branch_changing = "branch" in update_data and update_data["branch"] != lesson.branch
    type_changing = "lesson_type" in update_data and update_data["lesson_type"] != lesson.lesson_type
    if lesson.attendances and (branch_changing or type_changing):
        raise HTTPException(
            status_code=400,
            detail="Bu derse yoklama alınmış, branş/tür değiştirilemez. Önce yoklama kayıtlarını silin.",
        )

    for field, value in update_data.items():
        setattr(lesson, field, value)

    await db.commit()
    await db.refresh(lesson)

    return LessonResponse(
        id=str(lesson.id),
        school_id=str(lesson.school_id),
        branch=lesson.branch,
        lesson_type=lesson.lesson_type,
        lesson_date=lesson.lesson_date,
        duration_hours=float(lesson.duration_hours),
        created_by=str(lesson.created_by) if lesson.created_by else None,
        notes=lesson.notes,
        created_at=lesson.created_at,
        school_name=lesson.school.name if lesson.school else None,
        attendance_count=len(lesson.attendances) if lesson.attendances else 0,
        schedule_id=str(lesson.schedule_id) if lesson.schedule_id else None,
    )


@router.delete("/{lesson_id}")
async def delete_lesson(
    lesson_id: str,
    current_user: User = Depends(require_manager_or_above),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Lesson)
        .options(selectinload(Lesson.attendances))
        .where(Lesson.id == lesson_id)
    )
    lesson = result.scalar_one_or_none()
    if not lesson:
        raise HTTPException(status_code=404, detail="Ders bulunamadı")

    if current_user.role == UserRole.MANAGER.value:
        manager_schools = await db.execute(
            select(SchoolManager.school_id).where(SchoolManager.user_id == current_user.id)
        )
        school_ids = [row[0] for row in manager_schools.all()]
        if lesson.school_id not in school_ids:
            raise HTTPException(status_code=403, detail="Bu ders sizin okulunuzda değil")

    # Yoklama saatlerini geri al: dersin yoklamalarına ait saatleri StudentProgress'ten düş
    for att in (lesson.attendances or []):
        progress_result = await db.execute(
            select(StudentProgress).where(
                StudentProgress.student_id == att.student_id,
                StudentProgress.branch == lesson.branch,
            )
        )
        progress = progress_result.scalar_one_or_none()
        if progress:
            update_progress_hours(progress, -float(att.hours_credited))

    await db.delete(lesson)
    await db.commit()
    return {"message": "Ders silindi"}
