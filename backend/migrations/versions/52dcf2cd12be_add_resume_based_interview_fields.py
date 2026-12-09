"""Add resume-based interview fields.

Revision ID: 52dcf2cd12be
Revises: c91d4a72e6b1
"""

import sqlalchemy as sa
from alembic import op

revision = "52dcf2cd12be"
down_revision = "c91d4a72e6b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add resume and round-tracking fields to existing interviews."""
    op.add_column(
        "interviews",
        sa.Column("resume_text", sa.Text(), nullable=True),
    )
    # Existing rows receive round 1 while the NOT NULL column is added.
    op.add_column(
        "interviews",
        sa.Column(
            "current_round",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
    )
    # The application/model supplies the default for future rows.
    op.alter_column(
        "interviews",
        "current_round",
        server_default=None,
    )
    op.add_column(
        "interviews",
        sa.Column("round_question_counts", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    """Remove only the interview fields added by this revision."""
    op.drop_column("interviews", "round_question_counts")
    op.drop_column("interviews", "current_round")
    op.drop_column("interviews", "resume_text")
