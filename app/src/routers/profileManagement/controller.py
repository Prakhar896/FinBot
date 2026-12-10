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
    VERIFY_EMAIL = "VERIFY_EMAIL"
    RESEND_VERIFICATION = "RESEND_VERIFICATION"
    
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
    
    ProfileService.invokeEmailVerificationFlow(newUser, db)
    
    return responses.MessageResponse(
        detail="User account created successfully. Please login to access your account.",
    )

@router.post(
    "/verifyEmail",
    description="Verify a user's email address using a verification code.",
    responses=utils.translate_error_responses(
        exceptions.ClientError(public="Invalid verification code."),
        exceptions.AppError()
    )
)
def verify_email(request: models.VerifyEmailRequest, db: db_required) -> responses.MessageResponse:
    result = ProfileService.verifyEmail(request, db)
    
    if not result:
        raise exceptions.ClientError(
            internal="Invalid email or verification code in request.",
            public="Invalid verification code."
        ).src(Srcs.VERIFY_EMAIL)
    
    return responses.MessageResponse(detail="Email verified successfully.")

@router.post(
    "/resendVerification", 
    description="Resend email with verification code.",
    responses=utils.translate_error_responses(
        exceptions.ClientError(public="This email is already verified."),
        exceptions.AppError()
    )
)
def resend_verification(ctx: auth, db: db_required) -> responses.MessageResponse:
    if ctx.user.emailVerified:
        raise exceptions.ClientError(
            internal="Email already verified for user '{}'.".format(ctx.user.id),
            public="This email is already verified."
        ).src(Srcs.RESEND_VERIFICATION)
    
    ProfileService.invokeEmailVerificationFlow(ctx.user, db)
    return responses.MessageResponse(detail="Verification code resent successfully.")

@router.post(
    "/update", 
    description="Update user profile information.",
    responses=utils.translate_error_responses(
        exceptions.ClientError(public="You cannot change your email address again so soon after a recent change."),
        exceptions.AppError()
    )
)
def update_profile(ctx: auth, data: models.UserUpdate, db: db_required) -> models.UserModel:
    return ProfileService.updateUser(data, ctx.user, db)
