"""lesson_times_1_5h

Revision ID: b8c9d0e1f2af
Revises: a7b8c9d0e1fd
Create Date: 2026-12-06 00:00:00.000000

Kullanici teyidi (2026-12-06): Tekirdag dersleri 19:30'da, Kadikoy dersleri
21:00'de baslar; ikisi de 1,5 saat surer. Haftalik programlar 19:00 / 2 saat
olarak kayitliydi. Programlar ve bunlardan uretilmis, YOKLAMASI OLMAYAN dersler
duzeltilir (yoklamali derslerin saati/kredisi degistirilmez).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b8c9d0e1f2af'
down_revision: Union[str, None] = 'a7b8c9d0e1fd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (okul adi deseni, eski baslangic, yeni baslangic)
CHANGES = [
    ("Tekirda%", "19:00", "19:30"),
    ("Kad%k%y%", "21:00", "21:00"),
]


def upgrade() -> None:
    conn = op.get_bind()
    for pattern, old_start, new_start in CHANGES:
        ids = [r[0] for r in conn.execute(sa.text(
            "SELECT s.id FROM lesson_schedules s JOIN schools sc ON sc.id = s.school_id "
            "WHERE sc.name ILIKE :p AND s.start_time = :old AND s.duration_hours = 2"
        ), {"p": pattern, "old": old_start}).fetchall()]
        if not ids:
            continue
        h, m = (int(x) for x in new_start.split(":"))
        for sid in ids:
            conn.execute(sa.text(
                "UPDATE lesson_schedules SET start_time = :st, duration_hours = 1.5 WHERE id = :id"
            ), {"st": new_start, "id": sid})
            conn.execute(sa.text(
                "UPDATE lessons SET duration_hours = 1.5, "
                "lesson_date = date_trunc('day', lesson_date) + make_interval(hours => :h, mins => :m) "
                "WHERE schedule_id = :id AND NOT EXISTS "
                "(SELECT 1 FROM attendances a WHERE a.lesson_id = lessons.id)"
            ), {"h": h, "m": m, "id": sid})


def downgrade() -> None:
    pass
