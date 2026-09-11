from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import db
from app.utils.security import resolve_session

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_token(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    return credentials.credentials


async def get_current_discord_id(token: str = Depends(get_current_token)) -> str:
    discord_id = resolve_session(token)
    if discord_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")
    return discord_id


async def get_current_user(discord_id: str = Depends(get_current_discord_id)) -> dict:
    user = db.get_user(discord_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User no longer exists.")
    return user
