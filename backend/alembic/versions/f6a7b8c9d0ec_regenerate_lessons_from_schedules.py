"""regenerate_lessons_from_schedules

Revision ID: f6a7b8c9d0ec
Revises: e5f6a7b8c9db
Create Date: 2026-11-28 00:00:00.000000

Hetzner kaybindan sonra (2026-11) veritabani, `lessons` tablosu haric
kurtarildi (422 ders vardi, hicbirinde yoklama yoktu; hepsi haftalik
programlardan uretilmisti). Bu migration, HIC dersi olmayan her aktif
`lesson_schedules` kaydi icin dersleri, panelin program olustururken
kullandigi kuralla (routers/lesson_schedules.py::_generate_lesson_dates)
yeniden uretir. Dersi olan programlara dokunmaz; tekrar calissa da etkisizdir.
"""
import uuid
from datetime import datetime, timedelta
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f6a7b8c9d0ec'
down_revision: Union[str, None] = 'e5f6a7b8c9db'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _dates(day_of_week: int, start, end):
    cur = start
    while cur.weekday() != day_of_week:
        cur += timedelta(days=1)
    while cur <= end:
        yield cur
        cur += timedelta(days=7)


def upgrade() -> None:
    conn = op.get_bind()
    schedules = conn.execute(sa.text(
        "SELECT s.id, s.school_id, s.branch, s.lesson_type, s.day_of_week, s.start_time, "
        "s.duration_hours, s.start_date, s.end_date, s.notes, s.created_by "
        "FROM lesson_schedules s "
        "WHERE s.is_active AND NOT EXISTS (SELECT 1 FROM lessons l WHERE l.schedule_id = s.id)"
    )).fetchall()

    insert = sa.text(
        "INSERT INTO lessons (id, school_id, branch, lesson_type, lesson_date, duration_hours, "
        "created_by, notes, schedule_id, created_at) VALUES (:id, :school_id, :branch, :lesson_type, "
        ":lesson_date, :duration_hours, :created_by, :notes, :schedule_id, :created_at)"
    )
    now = datetime.utcnow()
    for s in schedules:
        hour, minute = (int(x) for x in s.start_time.split(":"))
        rows = [
            {
                "id": str(uuid.uuid4()),
                "school_id": s.school_id,
                "branch": s.branch,
                "lesson_type": s.lesson_type,
                "lesson_date": datetime(d.year, d.month, d.day, hour, minute),
                "duration_hours": s.duration_hours,
                "created_by": s.created_by,
                "notes": s.notes,
                "schedule_id": s.id,
                "created_at": now,
            }
            for d in _dates(s.day_of_week, s.start_date.date(), s.end_date.date())
        ]
        if rows:
            conn.execute(insert, rows)


def downgrade() -> None:
    # Uretilen dersler normal veri gibidir; geri alinmaz.
    pass
