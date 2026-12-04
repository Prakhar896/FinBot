from app.routers.helpers import exceptions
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
