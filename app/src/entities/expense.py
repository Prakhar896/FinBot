import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from uuid import uuid4, UUID as UUIDType
from sqlalchemy import String, Integer, Numeric, UUID, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.dialects.sqlite import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.factory import Base

if TYPE_CHECKING:
    from src.entities import User

class Expense(Base):
    __tablename__ = "expenses"
    
    id: Mapped[UUIDType] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    name: Mapped[str] = mapped_column(
        String(200)
    )
    
    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=10, scale=2),
        nullable=False
    )
    
    currency: Mapped[str] = mapped_column(
        String(10),
        default="SGD"
    )
    
    merchant: Mapped[Optional[str]] = mapped_column(
        String(200)
    )
    
    description: Mapped[Optional[str]] = mapped_column(
        Text
    )
    
    location: Mapped[Optional[str]] = mapped_column(
        String(300)
    )
    
    source: Mapped[Optional[str]] = mapped_column(
        String(200)
    )
    
    category: Mapped[Optional[str]] = mapped_column(
        String(200)
    )
    
    extraInfo: Mapped[JSONB] = mapped_column(
        JSONB,
        default=dict
    )
    
    timestamp: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    
    # Relationship 1 FK
    userID: Mapped[UUIDType] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Relationship 1: Expense belongs to a User
    user: Mapped['User'] = relationship(
        back_populates="expenses"
    )