import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

# Determine database URL from environment; default to SQLite for development.
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./hvm.db",
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    echo=False,  # set True for SQL debug in dev
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Session:
    """Dependency that yields a SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
