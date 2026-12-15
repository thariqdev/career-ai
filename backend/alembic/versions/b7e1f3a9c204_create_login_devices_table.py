"""create login_devices table

Revision ID: b7e1f3a9c204
Revises: a9c4d7e2b315
Create Date: 2026-12-15 13:00:00.000000

Remembered browsers: a stranger's wrong passwords can't lock the owner out of their usual
browser. Only a hash of each cookie token is stored.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'b7e1f3a9c204'
down_revision: Union[str, None] = 'a9c4d7e2b315'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'login_devices',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_used_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash'),
    )
    op.create_index(op.f('ix_login_devices_user_id'), 'login_devices', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_login_devices_user_id'), table_name='login_devices')
    op.drop_table('login_devices')
