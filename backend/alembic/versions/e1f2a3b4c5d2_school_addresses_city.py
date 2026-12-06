"""school_addresses_city

Revision ID: e1f2a3b4c5d2
Revises: d0e1f2a3b4c1
Create Date: 2026-12-06 00:00:00.000000

Kullanici (2026-12-06): Kadikoy salonu Shaka Dans Okulu'nun icinde. Iletisim
sayfasinda ayri bir "Kadikoy Shaka Dans Okulu" karti okul kartini tekrar ediyordu.
- Okul adreslerine salon adi ve sehir eklenir (harita ve Google icin de gerekli).
  Yalnizca adres hala eski haliyse degistirilir; panelden duzeltilmisse dokunulmaz.
- Iletisim sayfasindaki tekrar eden "Kadikoy Shaka Dans Okulu" blogu silinir.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e1f2a3b4c5d2'
down_revision: Union[str, None] = 'd0e1f2a3b4c1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ADDRESSES = [
    ("Sarıkaya sokak Şafak Apartmanı D:5/7 Kadıköy",
     "Shaka Dans Okulu, Sarıkaya Sokak, Şafak Apartmanı D:5/7, Kadıköy / İstanbul"),
    ("Magicbox Spor Salonu", "Magicbox Spor Salonu, Tekirdağ"),
]


def upgrade() -> None:
    conn = op.get_bind()
    for old, new in ADDRESSES:
        conn.execute(sa.text("UPDATE schools SET address = :new WHERE address = :old"), {"old": old, "new": new})
    conn.execute(sa.text(
        "DELETE FROM site_contents WHERE slug = 'iletisim' AND title = 'Kadıköy Shaka Dans Okulu'"
    ))


def downgrade() -> None:
    pass
