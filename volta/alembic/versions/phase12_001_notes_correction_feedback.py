"""Phase 12: notes, correction feedback columns.

Revision ID: phase12_001
Revises: phase11_001
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "phase12_001"
down_revision: Union[str, None] = "phase11_001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("note_type", sa.String(length=64), server_default="finding", nullable=False),
        sa.Column("title", sa.String(length=512), server_default="", nullable=False),
        sa.Column("content", sa.Text(), server_default="", nullable=False),
        sa.Column("linked_citations", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("linked_correction_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_pinned", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notes_session_id", "notes", ["session_id"], unique=False)
    op.create_index("ix_notes_is_pinned", "notes", ["is_pinned"], unique=False)

    op.add_column("corrections", sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("corrections", sa.Column("unhelpful_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("corrections", sa.Column("saved_note_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_corrections_saved_note",
        "corrections",
        "notes",
        ["saved_note_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_corrections_saved_note", "corrections", type_="foreignkey")
    op.drop_column("corrections", "saved_note_id")
    op.drop_column("corrections", "unhelpful_at")
    op.drop_column("corrections", "dismissed_at")
    op.drop_index("ix_notes_is_pinned", table_name="notes")
    op.drop_index("ix_notes_session_id", table_name="notes")
    op.drop_table("notes")
