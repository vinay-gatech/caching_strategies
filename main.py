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
    else:
        print("WARNING: Redis cache not available")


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

