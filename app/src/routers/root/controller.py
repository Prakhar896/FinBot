from pydantic import BaseModel
from fastapi import APIRouter
from src.routers.helpers import responses, utils, exceptions

router = APIRouter(
    tags=["Root"]
)

@router.get(
    "/",
    description="Home endpoint for FinBot Logic API.",
)
async def root() -> responses.MessageResponse:
    return responses.MessageResponse(detail="Welcome to the FinBot Logic API!")
