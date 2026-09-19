"""initial MVP schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-09-03
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("tenants", sa.Column("id", sa.String(36), primary_key=True), sa.Column("name", sa.String(255), nullable=False), sa.Column("plan", sa.String(50), nullable=False), sa.Column("widget_key", sa.String(64), nullable=False, unique=True), sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")))
    op.create_table("users", sa.Column("id", sa.String(255), primary_key=True), sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False), sa.Column("email", sa.String(255), nullable=False), sa.Column("role", sa.String(50), nullable=False)); op.create_index("ix_users_tenant_id", "users", ["tenant_id"])
    op.create_table("agents", sa.Column("id", sa.String(36), primary_key=True), sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False), sa.Column("name", sa.String(255), nullable=False), sa.Column("tone", sa.String(255), nullable=False), sa.Column("rules", sa.Text(), nullable=False), sa.Column("business_hours", sa.JSON(), nullable=True)); op.create_index("ix_agents_tenant_id", "agents", ["tenant_id"])
    op.create_table("knowledge_chunks", sa.Column("id", sa.String(36), primary_key=True), sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False), sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False), sa.Column("source_name", sa.String(255), nullable=False), sa.Column("text", sa.Text(), nullable=False), sa.Column("embedding", sa.JSON(), nullable=False)); op.create_index("ix_knowledge_chunks_agent_id", "knowledge_chunks", ["agent_id"]); op.create_index("ix_knowledge_chunks_tenant_id", "knowledge_chunks", ["tenant_id"])
    op.create_table("conversations", sa.Column("id", sa.String(36), primary_key=True), sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False), sa.Column("agent_id", sa.String(36), sa.ForeignKey("agents.id"), nullable=False), sa.Column("channel", sa.String(50), nullable=False), sa.Column("visitor_id", sa.String(255), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP"))); op.create_index("ix_conversations_tenant_id", "conversations", ["tenant_id"]); op.create_index("ix_conversations_agent_id", "conversations", ["agent_id"])
    op.create_table("messages", sa.Column("id", sa.String(36), primary_key=True), sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False), sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False), sa.Column("sender", sa.String(20), nullable=False), sa.Column("text", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")), sa.CheckConstraint("sender IN ('visitor', 'agent')", name="ck_messages_sender")); op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"]); op.create_index("ix_messages_tenant_id", "messages", ["tenant_id"])
    op.create_table("leads", sa.Column("id", sa.String(36), primary_key=True), sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False), sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False), sa.Column("name", sa.String(255)), sa.Column("email", sa.String(255)), sa.Column("phone", sa.String(50)), sa.Column("stage", sa.String(20), nullable=False), sa.Column("channel", sa.String(50), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")), sa.UniqueConstraint("tenant_id", "conversation_id", name="uq_leads_tenant_conversation"), sa.CheckConstraint("stage IN ('New', 'Contacted', 'Qualified', 'Won', 'Lost')", name="ck_leads_stage")); op.create_index("ix_leads_tenant_id", "leads", ["tenant_id"]); op.create_index("ix_leads_conversation_id", "leads", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("leads"); op.drop_table("messages"); op.drop_table("conversations"); op.drop_table("knowledge_chunks"); op.drop_table("agents"); op.drop_table("users"); op.drop_table("tenants")
