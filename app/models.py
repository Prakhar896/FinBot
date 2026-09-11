from typing import Optional

from pydantic import BaseModel, Field


# -- auth ---------------------------------------------------------------------

class RequestOtpBody(BaseModel):
    username: str


class VerifyOtpBody(BaseModel):
    username: str
    code: str


class TokenResponse(BaseModel):
    token: str
    expires_at: str


# -- profile --------------------------------------------------------------------

class ProfileResponse(BaseModel):
    discord_id: str
    username: str
    currency: str
    timezone: str
    registered_at: str


class ProfileUpdateBody(BaseModel):
    currency: Optional[str] = None
    timezone: Optional[str] = None


# -- expenses -------------------------------------------------------------------

class ExpenseResponse(BaseModel):
    id: str
    amount: float
    currency: str
    category: str
    location: Optional[str] = None
    datetime_utc: str
    created_at: str
    updated_at: str


class ExpenseCreateBody(BaseModel):
    amount: float = Field(gt=0)
    currency: Optional[str] = None
    category: str = "General"
    location: Optional[str] = None
    datetime_utc: Optional[str] = None


class ExpenseUpdateBody(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)
    currency: Optional[str] = None
    category: Optional[str] = None
    location: Optional[str] = None
    datetime_utc: Optional[str] = None


class PeriodBulkUpdateBody(BaseModel):
    category: Optional[str] = None
    currency: Optional[str] = None


class BulkResultResponse(BaseModel):
    affected: int
