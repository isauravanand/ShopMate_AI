import pytest
from app.db import get_db_session


@pytest.fixture
def db_session():
    """Provides a dedicated SQLAlchemy session that is closed after each test."""
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()
