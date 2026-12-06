from abc import ABC, ABCMeta, abstractmethod
from enum import Enum, EnumMeta
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from src.routers.helpers import responses

class SrcDefinition(Enum):
    @property
    @abstractmethod
    def value(self) -> str:
        pass
    
    def msg(self, *strArgs) -> str:
        return "{} {}".format(self.value, " ".join(str(arg) for arg in strArgs))

class AppError(Exception):
    def __init__(self, internal: str="Application error occurred.", public: str="Internal server error.", status: int=500, source: str="Unknown", *args, **kwargs):
        super().__init__()
        self.source = source
        self.internal = internal
        self.public = public
        self.status = status
        self.customArgs = args
        self.customKwargs = kwargs
    
    def to_response_schema_for_docs(self, chainedWith: 'AppError | dict | None'=None):
        description = self.public
        
        if chainedWith:
            if isinstance(chainedWith, AppError):
                description = "{} | {}".format(chainedWith.public, description)
            elif isinstance(chainedWith, dict) and "description" in chainedWith:
                description = "{} | {}".format(chainedWith["description"], description)
        
        return {
            "model": responses.ErrorResponse,
            "description": description,
        }
    
    def src(self, source: SrcDefinition | str) -> 'AppError':
        self.source = source if isinstance(source, str) else source.value
        
        return self
    
    def set_args(self, *args, **kwargs) -> 'AppError':
        self.customArgs = args
        self.customKwargs = kwargs
        return self
    
    def set_headers(self, headers: dict) -> 'AppError':
        self.customKwargs.update({"headers": headers})
        
        return self
    
    def to_HTTPException(self) -> HTTPException:
        return HTTPException(
            status_code=self.status,
            detail=self.public,
            *self.customArgs,
            **self.customKwargs
        )
    
    def to_JSONResponse(self) -> JSONResponse:
        return JSONResponse(
            content=responses.ErrorResponse(detail=self.public).model_dump(),
            status_code=self.status,
            *self.customArgs,
            **self.customKwargs
        )

class ControllerError(AppError):
    def __init__(self, internal = "Controller error occurred.", public = "Internal server error.", status = 500, source = "Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class ServiceError(AppError):
    def __init__(self, internal = "Service error occurred.", public = "Internal server error.", status = 500, source = "Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class DatabaseError(AppError):
    def __init__(self, internal: str="Database error.", public: str="Internal server error.", status: int=500, source="Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class NotFoundError(AppError):
    def __init__(self, internal = "Resource not found.", public = "Resource not found.", status = 404, source = "Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class ConflictError(AppError):
    def __init__(self, internal: str="Resource conflict.", public: str="The resource already exists.", status: int=409, source="Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class ValidationError(AppError):
    def __init__(self, internal: str="Validation error.", public: str="Invalid input data provided.", status: int=422, source="Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class UnauthorizedError(AppError):
    def __init__(self, internal: str="Unauthorized access.", public: str="You are not authorized to perform this action.", status: int=401, source="Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class ForbiddenError(AppError):
    def __init__(self, internal: str="Forbidden access.", public: str="You do not have permission to access this resource.", status: int=403, source="Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)

class ClientError(AppError):
    def __init__(self, internal: str="Client error occurred.", public: str="Bad request.", status: int=400, source="Unknown", *args, **kwargs):
        super().__init__(internal, public, status, source, *args, **kwargs)