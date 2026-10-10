from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import discord
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import get_current_discord_id, get_current_token
from app.bot.client import bot_client
from app.db import db
from app.models import ProfileResponse, ProfileUpdateBody, RequestOtpBody, TokenResponse, VerifyOtpBody
from app.utils.currency import is_valid_currency
from app.utils.rate_limit import limiter
from app.utils.security import invalidate_session, issue_otp, issue_session, verify_otp

router = APIRouter(prefix="/api/auth", tags=["auth"])
me_router = APIRouter(prefix="/api/me", tags=["profile"])


@router.post("/request-otp")
@limiter.limit("3/minute")
async def request_otp(request: Request, body: RequestOtpBody) -> dict:
    user = db.get_user_by_username(body.username)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No FinBot user with that Discord username. Run /register in Discord first.")

    code = await issue_otp(user["discord_id"])

    embed = discord.Embed(title="FinBot login code", description=f"Your one-time code is **{code}**.\nIt expires in 15 minutes.")
    delivered = await bot_client.dm_user(user["discord_id"], embed=embed)
    if not delivered:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not deliver the OTP via Discord DM. Make sure you've messaged the bot before.",
        )

    return {"detail": "OTP sent via Discord DM."}


@router.post("/verify-otp", response_model=TokenResponse)
@limiter.limit("5/minute")
async def verify_otp_route(request: Request, body: VerifyOtpBody) -> TokenResponse:
    user = db.get_user_by_username(body.username)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No FinBot user with that Discord username.")

    if not await verify_otp(user["discord_id"], body.code):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired code.")

    token = await issue_session(user["discord_id"])
    session = db.get_session(token)
    return TokenResponse(token=token, expires_at=session["expires_at"])


@router.post("/logout")
async def logout(token: str = Depends(get_current_token)) -> dict:
    await invalidate_session(token)
    return {"detail": "Logged out."}


@me_router.get("", response_model=ProfileResponse)
async def get_me(discord_id: str = Depends(get_current_discord_id)) -> dict:
    return db.get_user(discord_id)


@me_router.patch("", response_model=ProfileResponse)
async def update_me(body: ProfileUpdateBody, discord_id: str = Depends(get_current_discord_id)) -> dict:
    fields = {}
    if body.currency is not None:
        if not is_valid_currency(body.currency):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown currency code: {body.currency}")
        fields["currency"] = body.currency.upper()
    if body.timezone is not None:
        try:
            ZoneInfo(body.timezone)
        except ZoneInfoNotFoundError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown timezone: {body.timezone}")
        fields["timezone"] = body.timezone

    if not fields:
        return db.get_user(discord_id)
    return await db.upsert_user(discord_id, **fields)
