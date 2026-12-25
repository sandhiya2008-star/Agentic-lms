"""add courses, syllabi, enrollments and private learning groups

Revision ID: 20261224_002
Revises: 20261223_001
Create Date: 2026-12-24
"""
from alembic import op
import sqlalchemy as sa

revision = "20261224_002"
down_revision = "20261223_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "courses" not in tables:
        op.create_table(
            "courses",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(160), nullable=False),
            sa.Column("code", sa.String(40), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_courses_name", "courses", ["name"])
        op.create_index("ix_courses_code", "courses", ["code"], unique=True)
        op.create_index("ix_courses_is_active", "courses", ["is_active"])

    if "course_enrollments" not in tables:
        op.create_table(
            "course_enrollments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("student_id", "course_id", name="uq_course_enrollment_student_course"),
        )
        op.create_index("ix_course_enrollments_student_id", "course_enrollments", ["student_id"])
        op.create_index("ix_course_enrollments_course_id", "course_enrollments", ["course_id"])

    if "course_syllabi" not in tables:
        op.create_table(
            "course_syllabi",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("original_name", sa.String(255), nullable=False),
            sa.Column("mime_type", sa.String(120), nullable=False),
            sa.Column("size_bytes", sa.Integer(), nullable=False),
            sa.Column("storage_path", sa.String(500), nullable=False),
            sa.Column("extracted_text", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_course_syllabi_course_id", "course_syllabi", ["course_id"], unique=True)

    if "learning_groups" not in tables:
        op.create_table(
            "learning_groups",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_learning_groups_owner_id", "learning_groups", ["owner_id"])

    if "uploaded_files" in tables:
        uploaded_columns = {column["name"] for column in inspector.get_columns("uploaded_files")}
    else:
        uploaded_columns = set()
    if "uploaded_files" in tables and "group_id" not in uploaded_columns:
        with op.batch_alter_table("uploaded_files") as batch_op:
            batch_op.add_column(sa.Column("group_id", sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                "fk_uploaded_files_group_id_learning_groups",
                "learning_groups",
                ["group_id"],
                ["id"],
                ondelete="SET NULL",
            )
            batch_op.create_index("ix_uploaded_files_group_id", ["group_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "uploaded_files" in tables:
        columns = {column["name"] for column in inspector.get_columns("uploaded_files")}
        if "group_id" in columns:
            with op.batch_alter_table("uploaded_files") as batch_op:
                batch_op.drop_index("ix_uploaded_files_group_id")
                batch_op.drop_constraint("fk_uploaded_files_group_id_learning_groups", type_="foreignkey")
                batch_op.drop_column("group_id")
    for table in ("learning_groups", "course_syllabi", "course_enrollments", "courses"):
        if table in tables:
            op.drop_table(table)
