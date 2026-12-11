from fastapi.testclient import TestClient
import pytest

from app.database.base import Base
from app.database.connection import create_db_engine
from app.database.session import create_session_factory, get_db
from app.main import app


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


@pytest.fixture()
def client(db_session):
    """Provide a FastAPI TestClient using the isolated test database session."""

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
