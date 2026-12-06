import os, logging
from contextlib import contextmanager
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session, DeclarativeBase

DB_URL = os.environ['DB_URL']

engine = create_engine(
    DB_URL,
    pool_pre_ping=True, # drop stale connections before use
    pool_size=10, # per-replica client-side pool
    max_overflow=10, # allow bursts up to 20 total per replica
    pool_recycle=600, # recycle connections after 10 minutes
    pool_timeout=10, # fail fast rather than hang for 30s
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

class Base(DeclarativeBase):
    pass

def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@contextmanager
def get_db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

def setup_db():
    global engine
    # with engine.connect() as conn:
    #     conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    #     conn.commit()
    
    Base.metadata.create_all(engine)
    logging.info("DB FACTORY SETUP: Tables created.")

def dispose_engine():
    """Dispose all pooled connections. Call after fork."""
    engine.dispose()
