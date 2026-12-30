"""add usage events for llm and web search quotas

Revision ID: c3f1d2a7b845
Revises: a79e3ab4f932
Create Date: 2026-12-24
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c3f1d2a7b845"
down_revision: Union[str, Sequence[str], None] = "a79e3ab4f932"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "usage_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_usage_events_kind_created_at",
        "usage_events",
        ["kind", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_usage_events_kind_created_at", table_name="usage_events")
    op.drop_table("usage_events")
