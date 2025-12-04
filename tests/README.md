# Test Suite

This directory contains comprehensive tests for the cache invalidation strategies.

## Test Files

- `test_ttl_invalidation.py` - Tests for TTL-based expiration strategy
- `test_write_through_invalidation.py` - Tests for write-through invalidation strategy
- `test_event_based_invalidation.py` - Tests for event-based (pub/sub) invalidation strategy
- `test_cache_aside_invalidation.py` - Tests for cache-aside with manual invalidation strategy

## Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_ttl_invalidation.py

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov=app tests/
```

## Test Structure

Each test file contains:
- Unit tests for the strategy class itself
- Integration tests for item operations using the strategy
- Tests for cache consistency
- Tests for invalidation behavior

## Prerequisites

- Redis must be running (for cache tests)
- Test database will be created automatically (SQLite for tests)

