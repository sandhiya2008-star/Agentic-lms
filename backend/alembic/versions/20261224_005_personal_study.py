"""add private personal study tools and revision reminders

Revision ID: 20261224_005
Revises: 20261224_004
Create Date: 2026-12-24
"""
from alembic import op
import sqlalchemy as sa

revision = "20261224_005"
down_revision = "20261224_004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "personal_timetable_entries" not in tables:
        op.create_table(
            "personal_timetable_entries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("day_of_week", sa.Integer(), nullable=False),
            sa.Column("start_time", sa.Time(), nullable=False),
            sa.Column("duration_minutes", sa.Integer(), nullable=False),
            sa.Column("topic", sa.String(160), nullable=False),
        )
        op.create_index("ix_personal_timetable_entries_owner_id", "personal_timetable_entries", ["owner_id"])
    if "personal_exams" not in tables:
        op.create_table(
            "personal_exams",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("exam_date", sa.Date(), nullable=False),
        )
        op.create_index("ix_personal_exams_owner_id", "personal_exams", ["owner_id"])
    if "revision_reminders" not in tables:
        op.create_table(
            "revision_reminders",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("topic", sa.String(160), nullable=False),
            sa.Column("interval_days", sa.Integer(), nullable=False),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("attempt_id", "interval_days", name="uq_revision_reminder_attempt_interval"),
        )
        op.create_index("ix_revision_reminders_owner_id", "revision_reminders", ["owner_id"])
        op.create_index("ix_revision_reminders_attempt_id", "revision_reminders", ["attempt_id"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    for table in ("revision_reminders", "personal_exams", "personal_timetable_entries"):
        if table in tables:
            op.drop_table(table)
