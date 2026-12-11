import pytest

from app.database.base import Base
from app.database.connection import create_db_engine
from app.database.session import create_session_factory


@pytest.fixture()
def test_db_url(tmp_path):
    """Provide an isolated temporary SQLite database URL for each test."""
    db_file = tmp_path / "test_eventis.db"
    return f"sqlite:///{db_file}"


@pytest.fixture()
def test_engine(test_db_url):
    """Create a SQLAlchemy engine and tables on the temporary test database."""
    engine = create_db_engine(test_db_url)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(test_engine):
    """Provide a clean SQLAlchemy database session for each test."""
    TestingSessionLocal = create_session_factory(test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
