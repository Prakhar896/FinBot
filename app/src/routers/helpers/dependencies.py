import logging
from typing import Annotated
from fastapi import Header, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from src.database.core import db_required
from src import entities
from src.routers.helpers import exceptions, utils
from src.routers.authentication.service import AuthenticationService

http_bearer = HTTPBearer(
    scheme_name="BearerToken",
    description="Enter your JWT token obtained from /api/v1/auth/token",
    auto_error=False  # Set to False to handle errors manually
)

class Srcs(exceptions.SrcDefinition):
    AUTH_CHECK_REQ = "AUTH_CHECK_REQ"
    
    @property
    def value(self) -> str:
        return "ROUTERDEPS {}".format(self._value_)

def coreAuthCheck(db: db_required, credentials: HTTPAuthorizationCredentials) -> None:
    """Dependency that checks for the presence of a valid Authorization header.

    Args:
        db (db_required): Database session dependency.
        bearer (str | None, optional): The 'Authorization' header value. Defaults to None.

    Raises:
        exceptions.UnauthorizedError: If the Authorization header is missing or invalid.
    """
    if not credentials:
        raise exceptions.UnauthorizedError(public="Invalid credentials.").src(Srcs.AUTH_CHECK_REQ)
    if not credentials.scheme == "Bearer":
        raise exceptions.UnauthorizedError(public="Invalid credentials.").src(Srcs.AUTH_CHECK_REQ)
    
    token = credentials.credentials.strip()
    
    try:
        resolvedUser = AuthenticationService.obtainUserForToken(db, token)
    except exceptions.UnauthorizedError as e:
        logging.warning(Srcs.AUTH_CHECK_REQ.msg("Unauthorized access attempt with invalid token."))
        raise e
    except Exception as e:
        logging.error(Srcs.AUTH_CHECK_REQ.msg("Error during token validation: {}".format(e)))
        raise exceptions.AppError(
            internal="Error during token validation: {}".format(e),
            public="Invalid credentials.",
            status=401
        ).src(Srcs.AUTH_CHECK_REQ) from e
    
    return resolvedUser

def authCheckReq(db: db_required, creds: Annotated[HTTPAuthorizationCredentials, Depends(http_bearer)]) -> None:
    """Dependency that checks for the mandatory presence of a valid Authorization header.

    Args:
        db (db_required): Database session dependency.
        bearer (str | None, optional): The 'Authorization' header value. Defaults to None.

    Raises:
        exceptions.UnauthorizedError: If the Authorization header is missing or invalid.
    """
    return coreAuthCheck(db, creds)

def authCheckOpt(db: db_required, creds: Annotated[HTTPAuthorizationCredentials, Depends(http_bearer)]) -> None:
    """Dependency that optionally checks for the presence of a valid Authorization header.

    Args:
        db (db_required): Database session dependency.
        bearer (str | None, optional): The 'Authorization' header value. Defaults to None.

    Raises:
        exceptions.UnauthorizedError: If the Authorization header is present but invalid.
    """
    if not creds:
        return None

    try:
        result = coreAuthCheck(db, creds)
        return result
    except:
        return None

def resolveAuthCtx(db: db_required, creds: Annotated[HTTPAuthorizationCredentials, Depends(http_bearer)]) -> None:
    user: entities.User = coreAuthCheck(db, creds)

    return utils.AuthContext(
        user=user,
        emailVerified=user.emailVerified
    )

def resolveOptionalAuthCtx(db: db_required, creds: Annotated[HTTPAuthorizationCredentials, Depends(http_bearer)]) -> None:
    if not creds:
        return None

    try:
        ctx = resolveAuthCtx(db, creds)
        return ctx
    except:
        return None

activeUser = Annotated[entities.User, Depends(authCheckReq)]
optionalUser = Annotated[entities.User | None, Depends(authCheckOpt)]

auth = Annotated[utils.AuthContext, Depends(resolveAuthCtx)]
optionalAuth = Annotated[utils.AuthContext | None, Depends(resolveOptionalAuthCtx)]
