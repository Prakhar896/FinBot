import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from uuid import uuid4, UUID as UUIDType
from sqlalchemy import String, Integer, Numeric, UUID, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.factory import Base

if TYPE_CHECKING:
    from src.entities import User, Chat

class ChatMessage(Base):
    __tablename__ = "chatMessages"

    id: Mapped[UUIDType] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    content: Mapped[str] = mapped_column(
        Text
    )
    
    author: Mapped[str] = mapped_column(
        String
    )
    
    created: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    
    # Relationship 1 FK
    chatID: Mapped[UUIDType] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Relationship 1: ChatMessage belongs to a Chat
    chat: Mapped['Chat'] = relationship(
        back_populates="messages"
    )
