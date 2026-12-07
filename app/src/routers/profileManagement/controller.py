from typing import Annotated, Optional
from fastapi import APIRouter, Query
from src.database.core import db_required
from src.routers.helpers.dependencies import auth
from src.routers.helpers import responses, utils, exceptions
from src.routers.profileManagement import models
from src.routers.profileManagement.service import ProfileService
from src.routers.authentication.service import AuthenticationService
from src.routers.authentication import models as auth_models

class Srcs(exceptions.SrcDefinition):
    # DELETE_USER = "DELETE_USER"
    # VERIFY_EMAIL = "VERIFY_EMAIL"
    # RESEND_VERIFICATION = "RESEND_VERIFICATION"
    
    @property
    def value(self) -> str:
        return "PROFILECONTROLLER {}".format(self._value_)

router = APIRouter(
    prefix="/api/v1/profile",
    tags=['Profile Management']
)

@router.post(
    "/create",
    description="Create a new user account.",
    responses=utils.translate_error_responses(
        exceptions.ConflictError(public="A user with the provided username or email already exists."),
        exceptions.AppError()
    )
)
def create_user(payload: models.UserCreate, db: db_required) -> responses.MessageResponse:
    newUser = ProfileService.createUser(payload, db)
    
    # ProfileService.invokeEmailVerificationFlow(newUser, db)
    
    return responses.MessageResponse(
        detail="User account created successfully. Please login to access your account.",
    )