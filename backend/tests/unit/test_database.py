from pathlib import Path

from sqlalchemy import Column, Integer, String, inspect, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.base import Base
from app.database.session import get_db


def test_database_settings_are_configurable(monkeypatch):
    """Database URL should come from settings and allow environment overrides."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    default_settings = Settings()
    assert default_settings.database_url == "sqlite:///./eventis.db"

    monkeypatch.setenv("DATABASE_URL", "sqlite:///./custom_test.db")
    custom_settings = Settings()
    assert custom_settings.database_url == "sqlite:///./custom_test.db"


def test_database_connection_and_session_creation(db_session):
    """Database session should connect to SQLite and execute queries."""
    assert isinstance(db_session, Session)
    result = db_session.execute(text("SELECT 1")).scalar()
    assert result == 1


def test_get_db_yields_active_session():
    """get_db dependency should yield a SQLAlchemy Session and close cleanly."""
    generator = get_db()
    session = next(generator)
    assert isinstance(session, Session)

    # Exhaust generator to trigger the finally: session.close() block
    try:
        next(generator)
    except StopIteration:
        pass


def test_creating_tables_uses_separate_test_database(test_engine, test_db_url):
    """Tables created via Base should exist only in the temporary test database."""

    class SampleTable(Base):
        __tablename__ = "sample_items"

        id = Column(Integer, primary_key=True)
        name = Column(String, nullable=False)

    Base.metadata.create_all(bind=test_engine)

    inspector = inspect(test_engine)
    assert "sample_items" in inspector.get_table_names()

    # Clean up the temporary model from Base.metadata so future tests stay isolated
    Base.metadata.remove(SampleTable.__table__)

    # Confirm test database is distinct from the development database file
    assert "test_eventis.db" in test_db_url
    test_db_path = Path(test_db_url.replace("sqlite:///", ""))
    assert test_db_path.is_absolute()
    assert test_db_path.name == "test_eventis.db"
