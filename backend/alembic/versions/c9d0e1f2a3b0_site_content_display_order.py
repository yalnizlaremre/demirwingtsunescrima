"""site_content_display_order

Revision ID: c9d0e1f2a3b0
Revises: b8c9d0e1f2af
Create Date: 2026-12-06 00:00:00.000000

Site Icerigi bloklarina siralama alani. Mevcut bloklar, her sayfa (slug) icinde
olusturulma sirasina gore 10, 20, 30... olarak numaralanir (gorunum degismez).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c9d0e1f2a3b0'
down_revision: Union[str, None] = 'b8c9d0e1f2af'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('site_contents', sa.Column('display_order', sa.Integer(), server_default='0', nullable=False))
    op.execute(
        "UPDATE site_contents SET display_order = o.rn * 10 FROM ("
        " SELECT id, row_number() OVER (PARTITION BY slug ORDER BY created_at, id) AS rn FROM site_contents"
        ") o WHERE site_contents.id = o.id"
    )


def downgrade() -> None:
    op.drop_column('site_contents', 'display_order')
