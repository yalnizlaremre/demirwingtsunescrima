"""user_token_version

Revision ID: d0e1f2a3b4c1
Revises: c9d0e1f2a3b0
Create Date: 2026-12-06 00:00:00.000000

Cikista oturumlarin gercekten kapanmasi icin kullanici basina token surumu.
Eski token'larda `ver` yok; 0 sayilir, yani mevcut oturumlar bozulmaz.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd0e1f2a3b4c1'
down_revision: Union[str, None] = 'c9d0e1f2a3b0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('token_version', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('users', 'token_version')
