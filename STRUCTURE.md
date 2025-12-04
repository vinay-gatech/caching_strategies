# Project Structure

This document describes the modular structure of the distributed cache application.

## Directory Structure

```
distributed_cache/
├── app/                          # Main application code
│   ├── __init__.py
│   ├── core/                     # Core functionality
│   │   ├── __init__.py
│   │   ├── database.py          # Database configuration and session management
│   │   └── cache.py             # Redis cache configuration and utilities
│   ├── models/                   # Data models
│   │   ├── __init__.py
│   │   ├── database.py          # SQLAlchemy database models
│   │   └── schemas.py           # Pydantic schemas for API
│   ├── services/                 # Business logic services
│   │   ├── __init__.py
│   │   └── item_service.py      # Item service with invalidation strategies
│   ├── strategies/               # Cache invalidation strategies
│   │   ├── __init__.py
│   │   └── invalidation.py      # All invalidation strategy implementations
│   └── api/                      # API routes (to be organized)
│       └── __init__.py
├── tests/                        # Test suite
│   ├── __init__.py
│   ├── conftest.py              # Pytest fixtures and configuration
│   ├── test_ttl_invalidation.py
│   ├── test_write_through_invalidation.py
│   ├── test_event_based_invalidation.py
│   ├── test_cache_aside_invalidation.py
│   └── README.md
├── scripts/                      # Utility scripts
│   ├── performance_test.py
│   └── invalidation_comparison.py
├── main.py                       # FastAPI application entry point
├── requirements.txt              # Python dependencies
├── docker-compose.yml            # Docker services configuration
├── pytest.ini                    # Pytest configuration
└── .env                          # Environment variables

```

## Module Descriptions

### app/core/
Core functionality including database and cache connections.

- **database.py**: SQLAlchemy engine, session management, and database initialization
- **cache.py**: Redis client, cache utilities (get, set, delete), and connection checking

### app/models/
Data models and schemas.

- **database.py**: SQLAlchemy ORM models (Item)
- **schemas.py**: Pydantic models for API request/response validation

### app/services/
Business logic services.

- **item_service.py**: Item operations integrated with different cache invalidation strategies

### app/strategies/
Cache invalidation strategy implementations.

- **invalidation.py**: 
  - TTLBasedInvalidation
  - WriteThroughInvalidation
  - EventBasedInvalidation
  - CacheAsideManualInvalidation

### tests/
Comprehensive test suite for all invalidation strategies.

- **conftest.py**: Shared fixtures (database session, cache cleanup)
- **test_*.py**: Test files for each invalidation strategy

## Running the Application

```bash
# Start services
docker-compose up -d

# Run application
uvicorn main:app --reload
```

## Running Tests

```bash
# Install test dependencies
pip install -r requirements.txt

# Run all tests
pytest

# Run specific test file
pytest tests/test_ttl_invalidation.py -v
```

## Benefits of This Structure

1. **Separation of Concerns**: Each module has a clear responsibility
2. **Testability**: Easy to test individual components
3. **Maintainability**: Changes are localized to specific modules
4. **Scalability**: Easy to add new strategies or services
5. **Reusability**: Core functionality can be reused across modules

