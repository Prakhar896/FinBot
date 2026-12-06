import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from uuid import uuid4, UUID as UUIDType
from sqlalchemy import String, Integer, Numeric, UUID, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.factory import Base

if TYPE_CHECKING:
    from src.entities import User, ChatMessage

class Chat(Base):
    __tablename__ = "chats"
    
    id: Mapped[UUIDType] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    title: Mapped[str] = mapped_column(
        String(200)
    )
    
    updated: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    
    created: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    
    # Relationship 1 FK
    userID: Mapped[UUIDType] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Relationship 1: Chat belongs to a User
    user: Mapped['User'] = relationship(
        back_populates="chats"
    )
    
    # Relationship 2: Chat has many ChatMessages
    messages: Mapped[List['ChatMessage']] = relationship(
        back_populates="chat",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
