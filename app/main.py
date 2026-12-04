import os, sys
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.api.config import configure_app
from app.api.logging import configure_logging, LogLevels
from app.database.factory import setup_db, dispose_engine
from app.entities import *

configure_logging(level=LogLevels.warn)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables and setup database
    setup_db()
    
    print("LIFESPAN SETUP: Starting FinBot API...")
    
    yield
    
    print("LIFESPAN TEARDOWN: FinBot API shutdown complete.")

app = FastAPI(
    title="FinBot Logic API",
    description="Core business logic API for FinBot expense tracking server.",
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan
)

configure_app(app)