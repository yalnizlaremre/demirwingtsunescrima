"""cleanup_missing_upload_refs

Revision ID: a7b8c9d0e1fd
Revises: f6a7b8c9d0ec
Create Date: 2026-12-05 00:00:00.000000

2026-11 Hetzner kaybinda veritabani kurtarildi ama yuklenen dosyalarin cogu
(uploads) kurtarilamadi. Kullanicinin istegiyle ("eski hicbir sey kalmasin,
ben yeniden eklerim") dosyasi diskte OLMAYAN:
  - medya kayitlari (media) silinir,
  - avatar / okul kapak / site icerigi / urun gorseli baglantilari bosaltilir.
Dosyasi duran kayitlara dokunulmaz.

Guvenlik: uploads klasoru yoksa ya da veritabaninda adi gecen dosyalarin HICBIRI
diskte yoksa (yanlis/bos volume ihtimali) hicbir sey yapilmaz.
"""
import os
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.config import settings


revision: str = 'a7b8c9d0e1fd'
down_revision: Union[str, None] = 'f6a7b8c9d0ec'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

URL_COLUMNS = [
    ("users", "avatar_url"),
    ("schools", "cover_image_url"),
    ("site_contents", "image_url"),
    ("products", "image_url"),
]


def _exists(upload_dir: str, name: str) -> bool:
    return bool(name) and os.path.isfile(os.path.join(upload_dir, os.path.basename(name)))


def upgrade() -> None:
    conn = op.get_bind()
    upload_dir = str(settings.UPLOAD_DIR)
    if not os.path.isdir(upload_dir):
        print(f"[cleanup] {upload_dir} yok, atlandi")
        return

    media = conn.execute(sa.text(
        "SELECT id, filename FROM media WHERE filename IS NOT NULL AND filename <> ''"
    )).fetchall()
    refs = []
    for table, col in URL_COLUMNS:
        rows = conn.execute(sa.text(
            f"SELECT id, {col} FROM {table} WHERE {col} LIKE '/uploads/%'"
        )).fetchall()
        refs.append((table, col, rows))

    names = [m.filename for m in media] + [r[1] for _, _, rows in refs for r in rows]
    if names and not any(_exists(upload_dir, n) for n in names):
        print("[cleanup] referans verilen dosyalarin hicbiri yok -> volume sorunu olabilir, atlandi")
        return

    for m in media:
        if not _exists(upload_dir, m.filename):
            conn.execute(sa.text("DELETE FROM media WHERE id = :id"), {"id": m.id})
            print(f"[cleanup] media silindi: {m.filename}")

    for table, col, rows in refs:
        for r in rows:
            if not _exists(upload_dir, r[1]):
                conn.execute(sa.text(f"UPDATE {table} SET {col} = NULL WHERE id = :id"), {"id": r[0]})
                print(f"[cleanup] {table}.{col} bosaltildi: {r[1]}")


def downgrade() -> None:
    pass
