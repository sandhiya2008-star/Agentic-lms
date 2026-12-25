"""add private quiz attempts and flashcard decks

Revision ID: 20261224_003
Revises: 20261224_002
Create Date: 2026-12-24
"""
from alembic import op
import sqlalchemy as sa

revision = "20261224_003"
down_revision = "20261224_002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "quiz_attempts" not in tables:
        op.create_table(
            "quiz_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("source_file_id", sa.Integer(), sa.ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("topic", sa.String(160), nullable=False),
            sa.Column("difficulty", sa.String(10), nullable=False),
            sa.Column("score", sa.Float(), nullable=True),
            sa.Column("correct_count", sa.Integer(), nullable=True),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_quiz_attempts_owner_id", "quiz_attempts", ["owner_id"])
        op.create_index("ix_quiz_attempts_source_file_id", "quiz_attempts", ["source_file_id"])
    if "quiz_questions" not in tables:
        op.create_table(
            "quiz_questions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("prompt", sa.Text(), nullable=False),
            sa.Column("options", sa.JSON(), nullable=False),
            sa.Column("correct_option_id", sa.String(20), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False),
            sa.Column("selected_option_id", sa.String(20), nullable=True),
        )
        op.create_index("ix_quiz_questions_attempt_id", "quiz_questions", ["attempt_id"])
    if "flashcard_decks" not in tables:
        op.create_table(
            "flashcard_decks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("source_file_id", sa.Integer(), sa.ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("topic", sa.String(160), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_flashcard_decks_owner_id", "flashcard_decks", ["owner_id"])
        op.create_index("ix_flashcard_decks_source_file_id", "flashcard_decks", ["source_file_id"])
    if "flashcards" not in tables:
        op.create_table(
            "flashcards",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("deck_id", sa.Integer(), sa.ForeignKey("flashcard_decks.id", ondelete="CASCADE"), nullable=False),
            sa.Column("front", sa.Text(), nullable=False),
            sa.Column("back", sa.Text(), nullable=False),
        )
        op.create_index("ix_flashcards_deck_id", "flashcards", ["deck_id"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    for table in ("flashcards", "flashcard_decks", "quiz_questions", "quiz_attempts"):
        if table in tables:
            op.drop_table(table)
