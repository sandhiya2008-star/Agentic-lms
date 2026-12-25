"""add progress activity events

Revision ID: 20261224_006
Revises: 20261224_005
Create Date: 2026-12-24
"""
from alembic import op
import sqlalchemy as sa

revision = "20261224_006"
down_revision = "20261224_005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "progress_activity" not in sa.inspect(bind).get_table_names():
        op.create_table(
            "progress_activity",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("event_type", sa.String(40), nullable=False),
            sa.Column("detail", sa.String(160), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_progress_activity_owner_id", "progress_activity", ["owner_id"])
        op.create_index("ix_progress_activity_event_type", "progress_activity", ["event_type"])
        op.create_index("ix_progress_activity_created_at", "progress_activity", ["created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    if "progress_activity" in sa.inspect(bind).get_table_names():
        op.drop_table("progress_activity")
