import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi.responses import JSONResponse
from fastapi.requests import Request

from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from sqlalchemy import text

from app.config import settings
from app.services import image_variants
from app.database import engine
from app.models.base import Base
from app.rate_limit import limiter


async def _migrate_sqlite(conn):
    """Add missing columns to existing tables (dev migration for SQLite)."""

    async def _add_columns(table_name, columns_map):
        result = await conn.execute(text(f"PRAGMA table_info({table_name})"))
        existing = {row[1] for row in result.fetchall()}
        for col, sql in columns_map.items():
            if col not in existing:
                await conn.execute(text(sql))

    # event_registrations: exam columns
    await _add_columns("event_registrations", {
        "will_take_exam": "ALTER TABLE event_registrations ADD COLUMN will_take_exam BOOLEAN DEFAULT 0",
        "exam_branch_wt": "ALTER TABLE event_registrations ADD COLUMN exam_branch_wt BOOLEAN DEFAULT 0",
        "exam_branch_escrima": "ALTER TABLE event_registrations ADD COLUMN exam_branch_escrima BOOLEAN DEFAULT 0",
        "needs_manager_approval": "ALTER TABLE event_registrations ADD COLUMN needs_manager_approval BOOLEAN DEFAULT 0",
        "manager_approved": "ALTER TABLE event_registrations ADD COLUMN manager_approved BOOLEAN DEFAULT 0",
    })

    # users: avatar, granular admin permissions
    await _add_columns("users", {
        "avatar_url": "ALTER TABLE users ADD COLUMN avatar_url VARCHAR(1000)",
        "extra_permissions": "ALTER TABLE users ADD COLUMN extra_permissions JSON",
        "token_version": "ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0",
    })

    # media: youtube, title, school_id
    await _add_columns("media", {
        "youtube_url": "ALTER TABLE media ADD COLUMN youtube_url VARCHAR(1000)",
        "title": "ALTER TABLE media ADD COLUMN title VARCHAR(500)",
        "school_id": "ALTER TABLE media ADD COLUMN school_id VARCHAR(36) REFERENCES schools(id)",
    })

    # site_contents: display order
    await _add_columns("site_contents", {
        "display_order": "ALTER TABLE site_contents ADD COLUMN display_order INTEGER NOT NULL DEFAULT 0",
    })

    # lessons: schedule_id
    await _add_columns("lessons", {
        "schedule_id": "ALTER TABLE lessons ADD COLUMN schedule_id VARCHAR(36) REFERENCES lesson_schedules(id)",
    })


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create upload directory
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    # Eski fotograflar icin kucultulmus kopyalari arka planda uret (uretim ortami)
    if not settings.DATABASE_URL.startswith("sqlite"):
        asyncio.get_running_loop().run_in_executor(None, image_variants.backfill)
    # SQLite (dev/tests): keep the old create_all + inline migration for convenience.
    # PostgreSQL (production): schema is managed by Alembic (see `alembic upgrade head`,
    # run before the app starts - see docker-compose/entrypoint).
    if settings.DATABASE_URL.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await _migrate_sqlite(conn)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
    openapi_url="/openapi.json" if not settings.is_production else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """422 yanitlarinda `detail` her zaman okunabilir bir METIN olsun.

    FastAPI varsayilan olarak `detail` icinde bir liste dondurur; frontend tum
    formlarda `toast.error(err.response.data.detail)` kullandigi icin liste
    gelince ekranda anlamsiz/bos bir hata gosteriliyordu. Ham hata listesi
    `errors` alaninda korunur.
    """
    errors = exc.errors()
    messages = []
    for err in errors:
        msg = str(err.get("msg", ""))
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
        messages.append(f"{'.'.join(loc)}: {msg}" if loc and not msg.startswith("Geçersiz") else msg)
    detail = "; ".join(m for m in messages if m) or "Geçersiz istek"
    return JSONResponse(status_code=422, content={"detail": detail, "errors": jsonable_encoder(errors)})


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for uploads
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Register routers
from app.routers import (
    auth,
    users,
    schools,
    students,
    grades,
    lessons,
    attendance,
    events,
    products,
    requests,
    mail,
    media,
    dashboard,
)
from app.routers import enrollments
from app.routers import lesson_schedules
from app.routers import public
from app.routers import site_content

app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(schools.router, prefix="/api/schools", tags=["Schools"])
app.include_router(students.router, prefix="/api/students", tags=["Students"])
app.include_router(grades.router, prefix="/api/grades", tags=["Grades"])
app.include_router(lessons.router, prefix="/api/lessons", tags=["Lessons"])
app.include_router(attendance.router, prefix="/api/attendance", tags=["Attendance"])
app.include_router(events.router, prefix="/api/events", tags=["Events"])
app.include_router(products.router, prefix="/api/products", tags=["Products"])
app.include_router(requests.router, prefix="/api/requests", tags=["Requests"])
app.include_router(mail.router, prefix="/api/mail", tags=["Mail"])
app.include_router(media.router, prefix="/api/media", tags=["Media"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(enrollments.router, prefix="/api/enrollments", tags=["Enrollments"])
app.include_router(lesson_schedules.router, prefix="/api/lesson-schedules", tags=["LessonSchedules"])
app.include_router(public.router, prefix="/api/public", tags=["Public"])
app.include_router(site_content.router, prefix="/api/site-content", tags=["SiteContent"])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
