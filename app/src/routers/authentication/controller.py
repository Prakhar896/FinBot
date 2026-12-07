from fastapi import APIRouter
from src.helpers.dates import DateUtil
from src.database.core import db_required
from src.routers.helpers import responses, utils, exceptions
from src.routers.helpers.dependencies import activeUser, optionalUser
from src.routers.profileManagement.models import UserModel
from src.routers.authentication import models
from src.routers.authentication.service import AuthenticationService

class Srcs(exceptions.SrcDefinition):
    @property
    def value(self) -> str:
        return "AUTHCONTROLLER {}".format(self._value_)

router = APIRouter(
    prefix="/api/v1/auth",
    tags=['Authentication']
)

@router.post(
    "/token",
    description="Login with account credentials to obtain a short-lived access token for API access.",
    responses=utils.translate_error_responses(
        exceptions.UnauthorizedError(public="Invalid credentials."),
        exceptions.AppError()
    )
)
def login_for_access_token(request: models.LoginRequest, db: db_required) -> models.AuthToken:
    user = AuthenticationService.authenticateUser(
        db,
        password=request.password,
        username=request.usernameOrEmail,
        email=request.usernameOrEmail
    )
    
    accessToken = AuthenticationService.createAccessToken(
        models.JWTPayload(
            sub=str(user.id),
            version=user.tokenVer
        )
    )
    
    user.lastLogin = DateUtil.now()
    db.commit()
    
    return models.AuthToken(token=accessToken)

@router.get(
    "/me",
    description="Retrieve information about the currently authenticated user.",
    responses=utils.translate_error_responses(
        exceptions.UnauthorizedError(public="Invalid credentials."),
        exceptions.AppError()
    )
)
def get_current_user(user: activeUser) -> UserModel:
    return UserModel.from_orm(user)

@router.get(
    "/optionalMe",
    description="Retrieve information about the currently authenticated user, if any.",
    responses=utils.translate_error_responses(
        exceptions.AppError()
    )
)
def get_optional_current_user(user: optionalUser) -> UserModel | None:
    return UserModel.from_orm(user) if user else None
