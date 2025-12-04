from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import List
from database import get_db, init_db
from cache import check_cache_connection
from cache_strategies import (
    read_through_get_item,
    read_db_only_get_item,
    write_through_create_item,
    write_through_update_item,
    write_through_delete_item,
    write_db_only_create_item,
    write_db_only_update_item,
    write_db_only_delete_item,
    ItemCreate,
    ItemResponse
)
from cache_invalidation import (
    event_based_invalidation,
    cache_aside_invalidation,
    ttl_invalidation,
    write_through_invalidation
)
from invalidation_strategies import (
    ttl_based_get_item,
    ttl_based_create_item,
    write_through_invalidation_get_item,
    write_through_invalidation_create_item,
    write_through_invalidation_update_item,
    write_through_invalidation_delete_item,
    event_based_get_item,
    event_based_create_item,
    event_based_update_item,
    event_based_delete_item,
    cache_aside_get_item,
    cache_aside_create_item,
    cache_aside_update_item,
    cache_aside_delete_item
)

app = FastAPI(
    title="Distributed Cache API",
    description="FastAPI application with Postgres and Redis - Demonstrating Read-Through and Write-Through caching strategies",
    version="1.0.0"
)


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    init_db()
    print("Database initialized")
    
    # Check cache connection
    if check_cache_connection():
        print("Redis cache connected")
        # Start event-based invalidation listener
        event_based_invalidation.start_listener()
        print("Event-based invalidation listener started")
    else:
        print("WARNING: Redis cache not available")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    event_based_invalidation.stop_listener()
    print("Event-based invalidation listener stopped")


@app.get("/")
async def root():
    return JSONResponse(content={
        "message": "Welcome to Distributed Cache API",
        "strategies": {
            "read_through": "/api/items/{item_id}",
            "write_through": {
                "create": "POST /api/items",
                "update": "PUT /api/items/{item_id}",
                "delete": "DELETE /api/items/{item_id}"
            },
            "db_only": {
                "read": "GET /api/items/{item_id}/db-only",
                "create": "POST /api/items/db-only",
                "update": "PUT /api/items/{item_id}/db-only",
                "delete": "DELETE /api/items/{item_id}/db-only"
            },
            "invalidation_strategies": {
                "ttl_based": {
                    "read": "GET /api/invalidation/ttl/items/{item_id}",
                    "create": "POST /api/invalidation/ttl/items"
                },
                "write_through": {
                    "read": "GET /api/invalidation/write-through/items/{item_id}",
                    "create": "POST /api/invalidation/write-through/items",
                    "update": "PUT /api/invalidation/write-through/items/{item_id}",
                    "delete": "DELETE /api/invalidation/write-through/items/{item_id}"
                },
                "event_based": {
                    "read": "GET /api/invalidation/event-based/items/{item_id}",
                    "create": "POST /api/invalidation/event-based/items",
                    "update": "PUT /api/invalidation/event-based/items/{item_id}",
                    "delete": "DELETE /api/invalidation/event-based/items/{item_id}"
                },
                "cache_aside": {
                    "read": "GET /api/invalidation/cache-aside/items/{item_id}",
                    "create": "POST /api/invalidation/cache-aside/items",
                    "update": "PUT /api/invalidation/cache-aside/items/{item_id}",
                    "delete": "DELETE /api/invalidation/cache-aside/items/{item_id}",
                    "manual_invalidate": "DELETE /api/invalidation/cache-aside/items/{item_id}/invalidate",
                    "invalidate_all": "DELETE /api/invalidation/cache-aside/items/invalidate-all"
                }
            }
        }
    })


@app.get("/health")
async def health():
    """Health check endpoint"""
    cache_status = "connected" if check_cache_connection() else "disconnected"
    return JSONResponse(content={
        "status": "healthy",
        "cache": cache_status
    })


# ==================== READ-THROUGH STRATEGY ENDPOINTS ====================

@app.get("/api/items/{item_id}", response_model=ItemResponse)
async def get_item(item_id: int, db: Session = Depends(get_db)):
    """
    Get item using Read-Through caching strategy.
    
    - First checks cache
    - On cache miss, automatically fetches from database
    - Stores result in cache for future requests
    """
    item = read_through_get_item(item_id, db)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**item)


@app.get("/api/items/{item_id}/db-only", response_model=ItemResponse)
async def get_item_db_only(item_id: int, db: Session = Depends(get_db)):
    """
    Get item reading directly from database (bypassing cache).
    
    - Always fetches from database
    - Does not check or update cache
    - Useful for performance comparison or when cache is unavailable
    """
    item = read_db_only_get_item(item_id, db)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**item)


# ==================== WRITE-THROUGH STRATEGY ENDPOINTS ====================

@app.post("/api/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(item: ItemCreate, db: Session = Depends(get_db)):
    """
    Create item using Write-Through caching strategy.
    
    - Writes to database first
    - Then writes to cache synchronously
    - Ensures both are consistent
    """
    created_item = write_through_create_item(item, db)
    return ItemResponse(**created_item)


@app.put("/api/items/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: int, 
    item: ItemCreate, 
    db: Session = Depends(get_db)
):
    """
    Update item using Write-Through caching strategy.
    
    - Updates database first
    - Then updates cache synchronously
    - Ensures both are consistent
    """
    updated_item = write_through_update_item(item_id, item, db)
    if not updated_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**updated_item)


@app.delete("/api/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(item_id: int, db: Session = Depends(get_db)):
    """
    Delete item using Write-Through caching strategy.
    
    - Deletes from database first
    - Then deletes from cache synchronously
    - Ensures both are consistent
    """
    deleted = write_through_delete_item(item_id, db)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return None


# ==================== WRITE-TO-DB-ONLY STRATEGY ENDPOINTS ====================

@app.post("/api/items/db-only", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item_db_only(item: ItemCreate, db: Session = Depends(get_db)):
    """
    Create item writing only to database (bypassing cache).
    
    - Writes directly to database
    - Does not update cache
    - Cache will be populated on next read (if using Read-Through)
    - Useful for write-heavy scenarios or when cache update is not needed
    """
    created_item = write_db_only_create_item(item, db)
    return ItemResponse(**created_item)


@app.put("/api/items/{item_id}/db-only", response_model=ItemResponse)
async def update_item_db_only(
    item_id: int, 
    item: ItemCreate, 
    db: Session = Depends(get_db)
):
    """
    Update item writing only to database (bypassing cache).
    
    - Updates database only
    - Invalidates cache (so next read fetches fresh data)
    - Cache will be refreshed on next read (if using Read-Through)
    """
    updated_item = write_db_only_update_item(item_id, item, db)
    if not updated_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**updated_item)


@app.delete("/api/items/{item_id}/db-only", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item_db_only(item_id: int, db: Session = Depends(get_db)):
    """
    Delete item from database only (bypassing cache).
    
    - Deletes from database only
    - Invalidates cache to prevent serving deleted items
    """
    deleted = write_db_only_delete_item(item_id, db)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return None


# ==================== CACHE INVALIDATION STRATEGIES ENDPOINTS ====================

# 1. TTL-BASED EXPIRATION

@app.get("/api/invalidation/ttl/items/{item_id}", response_model=ItemResponse)
async def get_item_ttl(item_id: int, db: Session = Depends(get_db)):
    """
    Get item using TTL-based expiration strategy.
    
    - Cache entries expire automatically after TTL
    - No manual invalidation needed
    - Simple but may serve stale data until expiration
    """
    item = ttl_based_get_item(item_id, db)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**item)


@app.post("/api/invalidation/ttl/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item_ttl(item: ItemCreate, db: Session = Depends(get_db)):
    """Create item with TTL-based expiration - cache expires automatically"""
    created_item = ttl_based_create_item(item, db)
    return ItemResponse(**created_item)


# 2. WRITE-THROUGH INVALIDATION

@app.get("/api/invalidation/write-through/items/{item_id}", response_model=ItemResponse)
async def get_item_write_through_invalidation(item_id: int, db: Session = Depends(get_db)):
    """
    Get item using write-through invalidation strategy.
    
    - Cache is updated/invalidated immediately on writes
    - Ensures cache consistency with database
    """
    item = write_through_invalidation_get_item(item_id, db)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**item)


@app.post("/api/invalidation/write-through/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item_write_through_invalidation(item: ItemCreate, db: Session = Depends(get_db)):
    """Create item - cache updated immediately (write-through invalidation)"""
    created_item = write_through_invalidation_create_item(item, db)
    return ItemResponse(**created_item)


@app.put("/api/invalidation/write-through/items/{item_id}", response_model=ItemResponse)
async def update_item_write_through_invalidation(
    item_id: int, 
    item: ItemCreate, 
    db: Session = Depends(get_db)
):
    """Update item - cache invalidated/updated immediately (write-through invalidation)"""
    updated_item = write_through_invalidation_update_item(item_id, item, db)
    if not updated_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**updated_item)


@app.delete("/api/invalidation/write-through/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item_write_through_invalidation(item_id: int, db: Session = Depends(get_db)):
    """Delete item - cache invalidated immediately (write-through invalidation)"""
    deleted = write_through_invalidation_delete_item(item_id, db)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return None


# 3. EVENT-BASED INVALIDATION

@app.get("/api/invalidation/event-based/items/{item_id}", response_model=ItemResponse)
async def get_item_event_based(item_id: int, db: Session = Depends(get_db)):
    """
    Get item using event-based invalidation strategy.
    
    - Uses Redis pub/sub to broadcast invalidation events
    - Multiple instances can listen and invalidate their caches
    - Decoupled invalidation across distributed systems
    """
    item = event_based_get_item(item_id, db)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**item)


@app.post("/api/invalidation/event-based/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item_event_based(item: ItemCreate, db: Session = Depends(get_db)):
    """Create item - invalidation event published via pub/sub"""
    created_item = event_based_create_item(item, db)
    return ItemResponse(**created_item)


@app.put("/api/invalidation/event-based/items/{item_id}", response_model=ItemResponse)
async def update_item_event_based(
    item_id: int, 
    item: ItemCreate, 
    db: Session = Depends(get_db)
):
    """Update item - invalidation event published via pub/sub"""
    updated_item = event_based_update_item(item_id, item, db)
    if not updated_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**updated_item)


@app.delete("/api/invalidation/event-based/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item_event_based(item_id: int, db: Session = Depends(get_db)):
    """Delete item - invalidation event published via pub/sub"""
    deleted = event_based_delete_item(item_id, db)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return None


# 4. CACHE-ASIDE WITH MANUAL INVALIDATION

@app.get("/api/invalidation/cache-aside/items/{item_id}", response_model=ItemResponse)
async def get_item_cache_aside(item_id: int, db: Session = Depends(get_db)):
    """
    Get item using cache-aside pattern with manual invalidation.
    
    - Application manages cache explicitly
    - Manual invalidation when data changes
    - Full control over cache lifecycle
    """
    item = cache_aside_get_item(item_id, db)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**item)


@app.post("/api/invalidation/cache-aside/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item_cache_aside(item: ItemCreate, db: Session = Depends(get_db)):
    """Create item - manual invalidation available"""
    created_item = cache_aside_create_item(item, db)
    return ItemResponse(**created_item)


@app.put("/api/invalidation/cache-aside/items/{item_id}", response_model=ItemResponse)
async def update_item_cache_aside(
    item_id: int, 
    item: ItemCreate, 
    db: Session = Depends(get_db)
):
    """Update item - cache manually invalidated and updated"""
    updated_item = cache_aside_update_item(item_id, item, db)
    if not updated_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return ItemResponse(**updated_item)


@app.delete("/api/invalidation/cache-aside/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item_cache_aside(item_id: int, db: Session = Depends(get_db)):
    """Delete item - cache manually invalidated"""
    deleted = cache_aside_delete_item(item_id, db)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with id {item_id} not found"
        )
    return None


@app.delete("/api/invalidation/cache-aside/items/{item_id}/invalidate", status_code=status.HTTP_200_OK)
async def manual_invalidate_item(item_id: int):
    """
    Manually invalidate a specific item's cache.
    
    Cache-aside pattern allows explicit cache control.
    """
    cache_key = f"item:{item_id}"
    result = cache_aside_invalidation.invalidate(cache_key)
    if result:
        return JSONResponse(content={
            "message": f"Cache invalidated for item {item_id}",
            "key": cache_key
        })
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cache key not found for item {item_id}"
        )


@app.delete("/api/invalidation/cache-aside/items/invalidate-all", status_code=status.HTTP_200_OK)
async def invalidate_all_cache():
    """
    Manually invalidate all item caches.
    
    Use with caution - this clears all cached items!
    """
    result = cache_aside_invalidation.invalidate_all()
    if result:
        return JSONResponse(content={
            "message": "All item caches invalidated"
        })
    else:
        return JSONResponse(content={
            "message": "No caches to invalidate"
        })

