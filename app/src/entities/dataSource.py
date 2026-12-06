import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from uuid import uuid4, UUID as UUIDType
from sqlalchemy import String, Integer, Numeric, UUID, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.factory import Base

if TYPE_CHECKING:
    from src.entities import User

class DataSource(Base):
    __tablename__ = "dataSources"
    
    id: Mapped[UUIDType] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    nickname: Mapped[str] = mapped_column(
        String(200)
    )
    
    key: Mapped[str] = mapped_column(
        String(200),
        unique=True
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
    
    # Relationship 1: DataSource belongs to a User
    user: Mapped['User'] = relationship(
        back_populates="dataSources"
    )
