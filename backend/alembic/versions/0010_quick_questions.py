"""add quick_questions to agents

Revision ID: 0010_quick_questions
Revises: 0009_kc_embedding_model
Create Date: 2026-09-07

Adds `quick_questions` (JSON array of up to 5 strings) to agents, powering
the "Quick questions" chip list shown in the widget before the visitor
sends their first message. NULL means unset — widget.js falls back to a
generic default list.
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_quick_questions"
down_revision = "0009_kc_embedding_model"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("quick_questions", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("agents", "quick_questions")
