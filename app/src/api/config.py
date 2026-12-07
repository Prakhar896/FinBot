import logging
from fastapi import FastAPI, Request, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from src.routers.helpers.exceptions import AppError
from src.routers.helpers.responses import ErrorResponse
from src.routers import rootRouter, profileRouter, authRouter

origins = ["*"]

async def app_error_handler(request: Request, exc: AppError):
    logging.error("APP_ERROR HANDLER: {} {}: {} {}".format(exc.status, request.url, exc.source, exc.internal))
    
    return exc.to_JSONResponse()

async def http_exception_handler(request: Request, exc: HTTPException):
    logging.error("HTTP_EXCEPTION HANDLER: {} {}: {}".format(exc.status_code, request.url, exc.detail))
    
    return JSONResponse(
        content=ErrorResponse(detail=exc.detail).model_dump(),
        status_code=exc.status_code,
        headers=exc.headers
    )

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content=jsonable_encoder({"detail": exc.errors()}),
    )

async def general_exception_handler(request: Request, exc: Exception):
    logging.error("GENERAL_EXCEPTION HANDLER: {} {}: {}".format(500, request.url, exc))
    
    return JSONResponse(
        content={
            "detail": "Internal server error."
        },
        status_code=500
    )

def add_exception_handlers(app: FastAPI):
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)

def orchestrate_middleware(app: FastAPI):
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"], allow_credentials=True)

def register_routes(app: FastAPI):
    app.include_router(rootRouter)
    app.include_router(profileRouter)
    app.include_router(authRouter)

def configure_app(app: FastAPI):
    add_exception_handlers(app)
    orchestrate_middleware(app)
    register_routes(app)
