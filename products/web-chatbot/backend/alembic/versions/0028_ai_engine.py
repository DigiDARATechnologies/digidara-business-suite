"""AI engine: chunk order + shared knowledge, stored sources, starter questions, handoff flags, retrieved chunk ids

Revision ID: 0028_ai_engine
Revises: 0027_agent_setup_completed
Create Date: 2026-10-08
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0028_ai_engine"
down_revision = "0027_agent_setup_completed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_chunks", sa.Column("chunk_index", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("knowledge_chunks", sa.Column("is_shared", sa.Boolean(), nullable=False, server_default=sa.false()))

    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("is_shared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("text", sa.Text().with_variant(mysql.LONGTEXT(), "mysql"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("agent_id", "source_name", name="uq_knowledge_sources_agent_name"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("ix_knowledge_sources_tenant_id", "knowledge_sources", ["tenant_id"])
    op.create_index("ix_knowledge_sources_agent_id", "knowledge_sources", ["agent_id"])

    op.add_column("agents", sa.Column("generated_quick_questions", sa.JSON(), nullable=True))
    op.add_column("agents", sa.Column("generated_quick_questions_key", sa.String(64), nullable=True))

    op.add_column("conversations", sa.Column("handoff_requested_at", sa.DateTime(), nullable=True))
    op.add_column("conversations", sa.Column("handoff_reason", sa.Text(), nullable=True))

    op.add_column("messages", sa.Column("retrieved_chunk_ids", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "retrieved_chunk_ids")
    op.drop_column("conversations", "handoff_reason")
    op.drop_column("conversations", "handoff_requested_at")
    op.drop_column("agents", "generated_quick_questions_key")
    op.drop_column("agents", "generated_quick_questions")
    op.drop_table("knowledge_sources")
    op.drop_column("knowledge_chunks", "is_shared")
    op.drop_column("knowledge_chunks", "chunk_index")
