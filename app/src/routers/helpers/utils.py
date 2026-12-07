import logging
from typing import Optional
from dataclasses import dataclass
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy.orm import Session
from src.entities import User, ActivityLog
from src.routers.helpers import exceptions
from fastapi import HTTPException

def translate_error_responses(*args: exceptions.AppError | HTTPException) -> dict:
    responses: dict[int, dict] = {}
    for exc in args:
        if isinstance(exc, exceptions.AppError):
            responses[exc.status] = exc.to_response_schema_for_docs(chainedWith=responses.get(exc.status))
        elif isinstance(exc, HTTPException):
            responses[exc.status_code] = {"detail": exc.detail}
        else:
            responses[500] = {"detail": "Internal Server Error"}
    return responses

class Srcs(exceptions.SrcDefinition):
    EMAIL_IS_VERIFIED = "EMAIL_IS_VERIFIED"
    NEW_ACTIVITY_LOG = "NEW_ACTIVITY_LOG"
    
    @property
    def value(self) -> str:
        return "AUTHCONTEXT {}".format(self._value_)

@dataclass
class AuthContext:
    user: User
    emailVerified: bool

    def emailIsVerified(self):
        """Assert that the user's email address has been verified.

        Raises:
            ForbiddenError: If ``emailVerified`` is ``False``.

        Returns:
            AuthContext: ``self``, for method chaining.
        """
        if not self.user.emailVerified:
            raise exceptions.ForbiddenError(public="Email verification required.").src(Srcs.EMAIL_IS_VERIFIED)

        return self
    
    def newActivityLog(
        self,
        db: Session,
        title: str,
        description: str | None = None,
        extraInfo: dict | None = None,
        overrideUser: User | None = None
    ) -> ActivityLog:
        try:
            # Create a new activity log entry for the user
            logEntry = ActivityLog(
                title=title,
                description=description,
                extraInfo=extraInfo or {},
                userID=overrideUser.id if isinstance(overrideUser, User) else self.user.id
            )
            
            db.add(logEntry)
            db.commit()
            db.refresh(logEntry)
        except Exception as e:
            logging.error(Srcs.NEW_ACTIVITY_LOG.msg("Failed to create activity log entry; error: {}".format(e)))
            raise exceptions.ServiceError(
                internal="Failed to create activity log entry; error: {}".format(e),
            ).src(Srcs.NEW_ACTIVITY_LOG) from e
        
        return logEntry
