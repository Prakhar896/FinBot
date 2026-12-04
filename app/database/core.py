from typing import Annotated
from fastapi import Depends
from app.database.factory import Session, db_session, Base, engine, SessionLocal

db_required = Annotated[Session, Depends(db_session)]