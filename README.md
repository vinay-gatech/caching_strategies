# Distributed Cache Application

A FastAPI application demonstrating different cache invalidation strategies with Postgres and Redis.

## Features

### Phase 1: Caching Strategies
- **Read-Through**: Cache automatically fetches from database on miss
- **Write-Through**: Writes to both cache and database synchronously
- **DB-Only**: Direct database operations for comparison

### Phase 2: Cache Invalidation Strategies
- **TTL-Based Expiration**: Automatic expiration after time-to-live
- **Write-Through Invalidation**: Cache updated/invalidated on writes
- **Event-Based Invalidation**: Redis pub/sub for distributed invalidation
- **Cache-Aside with Manual Invalidation**: Full control over cache lifecycle

## Project Structure

See [STRUCTURE.md](STRUCTURE.md) for detailed project organization.

```
distributed_cache/
├── app/              # Application code
│   ├── core/         # Database and cache connections
│   ├── models/       # Data models and schemas
│   ├── services/     # Business logic
│   └── strategies/   # Cache invalidation strategies
├── tests/            # Test suite
└── scripts/          # Utility scripts
```

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start services:**
   ```bash
   docker-compose up -d
   ```

3. **Run application:**
   ```bash
   uvicorn main:app --reload
   ```

## Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_ttl_invalidation.py -v

# Run with coverage
pytest --cov=app tests/
```

## API Endpoints

### Cache Invalidation Strategies

- **TTL-Based**: `/api/invalidation/ttl/items/{id}`
- **Write-Through**: `/api/invalidation/write-through/items/{id}`
- **Event-Based**: `/api/invalidation/event-based/items/{id}`
- **Cache-Aside**: `/api/invalidation/cache-aside/items/{id}`

See API documentation at `http://localhost:8000/docs` when server is running.

## Test Coverage

Comprehensive test suite covering:
- ✅ TTL-based invalidation
- ✅ Write-through invalidation
- ✅ Event-based invalidation
- ✅ Cache-aside invalidation
- ✅ Cache consistency
- ✅ Integration tests

## Environment Variables

Configure via `.env` file:
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT`
- `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`
- `CACHE_TTL` (default: 3600 seconds)

