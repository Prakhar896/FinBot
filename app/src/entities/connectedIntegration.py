import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from uuid import uuid4, UUID as UUIDType
from sqlalchemy import String, Integer, Numeric, UUID, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.factory import Base
from src.models.enums import IntegrationType

if TYPE_CHECKING:
    from src.entities import User

class ConnectedIntegration(Base):
    __tablename__ = "connectedIntegrations"
    
    integrationID: Mapped[str] = mapped_column(
        String,
        primary_key=True
    )
    
    type: Mapped[IntegrationType] = mapped_column(
        SAEnum(IntegrationType, native_enum=False),
        default=IntegrationType.DISCORD
    )
    
    connectedAt: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    
    # Relationship 1 FK
    userID: Mapped[UUIDType] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )
    
    # Relationship 1: ConnectedIntegration belongs to a User
    user: Mapped['User'] = relationship(
        back_populates="integrations"
    )
