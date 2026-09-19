"""track embedding model per knowledge chunk

Revision ID: 0009_kc_embedding_model
Revises: 0008_lead_capture_settings
Create Date: 2026-09-07

Adds `embedding_model` to knowledge_chunks so a future change to
EMBEDDING_MODEL/EMBEDDING_PROVIDER can't silently mix embedding spaces
during retrieval. Existing rows get NULL (unknown model) — run
`scripts/reembed_knowledge.py` after this migration to backfill them with
fresh embeddings under the current model.

Note: revision ids in this project must stay <=32 chars — they're stored in
alembic_version.version_num, which is a plain VARCHAR(32).
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_kc_embedding_model"
down_revision = "0008_lead_capture_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_chunks", sa.Column("embedding_model", sa.String(100), nullable=True))


def downgrade() -> None:
    op.drop_column("knowledge_chunks", "embedding_model")
