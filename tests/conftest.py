"""Pytest configuration and fixtures"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base, get_db
from app.models.database import Item
from app.core.cache import redis_client, delete_from_cache
import os

# Test database URL (use in-memory SQLite for tests)
TEST_DATABASE_URL = "sqlite:///./test.db"

test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test"""
    Base.metadata.create_all(bind=test_engine)
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def clean_cache():
    """Clean cache before and after each test"""
    # Clean before test
    try:
        keys = redis_client.keys("item:*")
        if keys:
            redis_client.delete(*keys)
    except:
        pass
    yield
    # Clean after test
    try:
        keys = redis_client.keys("item:*")
        if keys:
            redis_client.delete(*keys)
    except:
        pass


@pytest.fixture
def sample_item_data():
    """Sample item data for testing"""
    return {
        "name": "Test Item",
        "description": "Test Description",
        "value": 100
    }

