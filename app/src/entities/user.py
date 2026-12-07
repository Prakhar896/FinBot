import datetime
from decimal import Decimal
from typing import Optional, List, TYPE_CHECKING
from uuid import uuid4, UUID as UUIDType
from sqlalchemy import String, Integer, Numeric, UUID, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.database.factory import Base

if TYPE_CHECKING:
    from src.entities import Expense, ConnectedIntegration, DataSource, Chat, ActivityLog

class User(Base):
    __tablename__ = "users"
    
    id: Mapped[UUIDType] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4
    )
    
    username: Mapped[str] = mapped_column(
        String(200),
        unique=True
    )
    
    email: Mapped[str] = mapped_column(
        String(200),
        unique=True
    )
    
    pwd_hash: Mapped[str] = mapped_column(
        Text
    )
    
    fname: Mapped[Optional[str]] = mapped_column(
        String(200)
    )
    
    lname: Mapped[Optional[str]] = mapped_column(
        String(200)
    )
    
    tokenVer: Mapped[int] = mapped_column(
        Integer,
        default=0
    )
    
    emailVerified: Mapped[bool] = mapped_column(
        default=False
    )
    
    verificationCode: Mapped[Optional[str]] = mapped_column(
        String(100)
    )
    
    lastLogin: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime(timezone=True),
        default=None
    )
    
    resetToken: Mapped[Optional[str]] = mapped_column(
        String(100)
    )
    
    created: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc)
    )
    
    # Relationship 1: User has many Expenses
    expenses: Mapped[List['Expense']] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    
    # Relationship 2: User has many ConnectedIntegrations
    integrations: Mapped[List['ConnectedIntegration']] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    
    # Relationship 3: User has many DataSources
    dataSources: Mapped[List['DataSource']] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    
    # Relationship 4: User has many Chats
    chats: Mapped[List['Chat']] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    
    # Relationship 5: User has many ActivityLogs
    activityLogs: Mapped[List['ActivityLog']] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    
    @property
    def displayName(self) -> str:
        if self.fname and self.lname:
            return f"{self.fname} {self.lname}"
        return self.username
    
    def __repr__(self) -> str:
        return "<User id='{self.id}' username='{self.username}' \
                email='{self.email}' fname='{self.fname}' \
                lname='{self.lname}' lastLogin='{self.lastLogin}' \
                emailVerified='{self.emailVerified}' verificationCode='{self.verificationCode}' \
                resetToken='{self.resetToken}' created='{self.created}'>".format(self=self)
    
    def __str__(self) -> str:
        return self.__repr__()
