from typing import Generator

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database.connection import engine


def create_session_factory(db_engine: Engine) -> sessionmaker:
    """Create a configured SQLAlchemy sessionmaker bound to the given engine."""
    return sessionmaker(autocommit=False, autoflush=False, bind=db_engine)


SessionLocal = create_session_factory(engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it closes after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
