import datetime
from typing import Optional, List, TYPE_CHECKING
from uuid import uuid4, UUID as UUIDType
from sqlalchemy import String, Integer, UUID, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSONB
from src.database.factory import Base

if TYPE_CHECKING:
    from src.entities import User

class ActivityLog(Base):
    __tablename__ = "activityLogs"
    
    id: Mapped[UUIDType] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    title: Mapped[str] = mapped_column(
        String(200)
    )
    
    description: Mapped[Optional[str]] = mapped_column(
        Text
    )
    
    extraInfo: Mapped[JSONB] = mapped_column(
        JSONB,
        default=dict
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
    
    # Relationship 1: ActivityLog belongs to a User
    user: Mapped['User'] = relationship(
        back_populates="activityLogs"
    )