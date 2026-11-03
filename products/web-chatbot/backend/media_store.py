"""Photos and stickers a customer sent, kept so the Conversations page can show them.

The AI reads a photo once and the chat keeps only its text description, so the picture itself is saved
here. Rows are scoped to a tenant, served only to that tenant's signed-in users, and deleted with the lead.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column

from database import Base
from models import utcnow, uuid_string


class MessageMedia(Base):
    __tablename__ = "message_media"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # image | sticker
    mime: Mapped[str] = mapped_column(String(50), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    # LONGBLOB on MySQL (a plain BLOB stops at 64 KB); photos are capped at media_download.MAX_IMAGE_BYTES.
    data: Mapped[bytes] = mapped_column(LargeBinary().with_variant(mysql.LONGBLOB(), "mysql"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
