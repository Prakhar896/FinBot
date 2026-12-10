import os, sys
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from contextlib import asynccontextmanager
from src.api.config import configure_app
from src.api.logging import configure_logging, LogLevels
from src.database.factory import setup_db, dispose_engine
from src.entities import *
from src.emailCentre import EmailCentre
from src.services import LiteStore

configure_logging(level=LogLevels.warn)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables and setup database
    setup_db()
    
    # Setup email services
    EmailCentre.setup()
    
    # Setup lite store
    LiteStore.setup()
    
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