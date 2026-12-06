"""add_enrollments_table

Revision ID: c2b3c4d5e6f8
Revises: c1a2b3d4e5f6
Create Date: 2026-12-06 00:00:00.000000

`enrollments` tablosu uretimde uygulama tarafindan (create_all) olusturulmustu ve
hicbir migration'da yoktu. Bu yuzden BOS bir veritabaninda `alembic upgrade head`,
sonraki migration'da (d4e5f6a7b8c9) "relation enrollments does not exist" hatasiyla
duruyordu (2026-11 yeni sunucu kurulumunda backend 43 saat bu yuzden coktu).

Zincire sonradan eklendi: mevcut veritabanlari zaten daha ileri bir revizyonda
oldugu icin bunu hic calistirmaz; sifirdan kurulumda tabloyu uretimdeki haliyle
(d4e5f6a7b8c9'un bekledigi FK adlariyla) olusturur. Tablo varsa dokunmaz.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c2b3c4d5e6f8'
down_revision: Union[str, None] = 'c1a2b3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("enrollments"):
        return
    op.create_table(
        'enrollments',
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('school_id', sa.String(length=36), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('handled_by', sa.String(length=36), nullable=True),
        sa.Column('handled_at', sa.DateTime(), nullable=True),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='enrollments_user_id_fkey', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['school_id'], ['schools.id'], name='enrollments_school_id_fkey', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['handled_by'], ['users.id'], name='enrollments_handled_by_fkey'),
        sa.PrimaryKeyConstraint('id', name='enrollments_pkey'),
    )


def downgrade() -> None:
    op.drop_table('enrollments')
