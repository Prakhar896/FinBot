import datetime
import secrets
from typing import Optional

from app.config import settings
from app.db import db
from app.utils.dates import DateUtil


def _generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


async def issue_otp(discord_id: str) -> str:
    code = _generate_otp_code()
    expires_at = DateUtil.now() + datetime.timedelta(minutes=settings.otp_ttl_minutes)
    await db.set_otp(discord_id, code, DateUtil.toISO(expires_at))
    return code


async def verify_otp(discord_id: str, code: str) -> bool:
    await db.purge_expired_auth()
    otp = db.get_otp(discord_id)
    if otp is None:
        return False
    if not secrets.compare_digest(otp["code"], code):
        return False
    if DateUtil.fromISO(otp["expires_at"]) <= DateUtil.now():
        await db.clear_otp(discord_id)
        return False
    await db.clear_otp(discord_id)
    return True


async def issue_session(discord_id: str) -> str:
    token = secrets.token_urlsafe(32)
    expires_at = DateUtil.now() + datetime.timedelta(hours=settings.session_ttl_hours)
    await db.create_session(token, discord_id, DateUtil.toISO(expires_at))
    return token


def resolve_session(token: str) -> Optional[str]:
    session = db.get_session(token)
    if session is None:
        return None
    if DateUtil.fromISO(session["expires_at"]) <= DateUtil.now():
        return None
    return session["discord_id"]


async def invalidate_session(token: str) -> None:
    await db.delete_session(token)
