from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from database import Item, get_db
from cache import get_cache_key, get_from_cache, set_in_cache, delete_from_cache
from pydantic import BaseModel


class ItemCreate(BaseModel):
    name: str
    description: Optional[str] = None
    value: int


class ItemResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    value: int
    created_at: str
    updated_at: str


CACHE_KEY_PREFIX = "item"
CACHE_TTL = 3600  # 1 hour


def item_to_dict(item: Item) -> Dict[str, Any]:
    """Convert SQLAlchemy item to dictionary"""
    return {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "value": item.value,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


# ==================== READ-THROUGH STRATEGY ====================

def read_through_get_item(item_id: int, db: Session) -> Optional[Dict[str, Any]]:
    """
    Read-Through Strategy:
    - Application requests data from cache
    - If cache miss, cache automatically fetches from database
    - Cache stores the data and returns it
    - Application doesn't need to know about database
    
    Args:
        item_id: ID of the item to retrieve
        db: Database session
        
    Returns:
        Item data as dict or None if not found
    """
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    
    # Step 1: Try to get from cache
    cached_item = get_from_cache(cache_key)
    if cached_item:
        print(f"[Read-Through] Cache HIT for item {item_id}")
        return cached_item
    
    # Step 2: Cache miss - fetch from database (cache layer handles this)
    print(f"[Read-Through] Cache MISS for item {item_id} - fetching from database")
    item = db.query(Item).filter(Item.id == item_id).first()
    
    if not item:
        return None
    
    # Step 3: Convert to dict and store in cache
    item_dict = item_to_dict(item)
    set_in_cache(cache_key, item_dict, CACHE_TTL)
    print(f"[Read-Through] Stored item {item_id} in cache")
    
    return item_dict


# ==================== READ-FROM-DB-ONLY STRATEGY ====================

def read_db_only_get_item(item_id: int, db: Session) -> Optional[Dict[str, Any]]:
    """
    Read from Database Only Strategy:
    - Bypasses cache completely
    - Always fetches directly from database
    - Does not check or update cache
    - Useful for performance comparison or when cache is unavailable
    
    Args:
        item_id: ID of the item to retrieve
        db: Database session
        
    Returns:
        Item data as dict or None if not found
    """
    print(f"[DB-Only Read] Fetching item {item_id} directly from database (cache bypassed)")
    item = db.query(Item).filter(Item.id == item_id).first()
    
    if not item:
        return None
    
    return item_to_dict(item)


# ==================== WRITE-THROUGH STRATEGY ====================

def write_through_create_item(item_data: ItemCreate, db: Session) -> Dict[str, Any]:
    """
    Write-Through Strategy:
    - Application writes data
    - Data is written to both cache and database synchronously
    - Both operations must succeed
    - Ensures cache and database are always consistent
    
    Args:
        item_data: Item data to create
        db: Database session
        
    Returns:
        Created item data as dict
    """
    # Step 1: Create item in database
    db_item = Item(
        name=item_data.name,
        description=item_data.description,
        value=item_data.value
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    print(f"[Write-Through] Created item {db_item.id} in database")
    
    # Step 2: Write to cache synchronously (must succeed)
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(db_item.id))
    item_dict = item_to_dict(db_item)
    cache_success = set_in_cache(cache_key, item_dict, CACHE_TTL)
    
    if not cache_success:
        # In a production system, you might want to rollback the DB transaction
        # or implement retry logic here
        print(f"[Write-Through] WARNING: Failed to write item {db_item.id} to cache")
    
    print(f"[Write-Through] Stored item {db_item.id} in cache")
    
    return item_dict


def write_through_update_item(
    item_id: int, 
    item_data: ItemCreate, 
    db: Session
) -> Optional[Dict[str, Any]]:
    """
    Write-Through Strategy for Updates:
    - Update data in both cache and database synchronously
    
    Args:
        item_id: ID of the item to update
        item_data: Updated item data
        db: Database session
        
    Returns:
        Updated item data as dict or None if not found
    """
    # Step 1: Update in database
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return None
    
    db_item.name = item_data.name
    db_item.description = item_data.description
    db_item.value = item_data.value
    db.commit()
    db.refresh(db_item)
    
    print(f"[Write-Through] Updated item {item_id} in database")
    
    # Step 2: Update in cache synchronously
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    item_dict = item_to_dict(db_item)
    cache_success = set_in_cache(cache_key, item_dict, CACHE_TTL)
    
    if not cache_success:
        print(f"[Write-Through] WARNING: Failed to update item {item_id} in cache")
    
    print(f"[Write-Through] Updated item {item_id} in cache")
    
    return item_dict


def write_through_delete_item(item_id: int, db: Session) -> bool:
    """
    Write-Through Strategy for Deletes:
    - Delete from both cache and database synchronously
    
    Args:
        item_id: ID of the item to delete
        db: Database session
        
    Returns:
        True if deleted, False if not found
    """
    # Step 1: Delete from database
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return False
    
    db.delete(db_item)
    db.commit()
    
    print(f"[Write-Through] Deleted item {item_id} from database")
    
    # Step 2: Delete from cache synchronously
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    delete_from_cache(cache_key)
    
    print(f"[Write-Through] Deleted item {item_id} from cache")
    
    return True


# ==================== WRITE-TO-DB-ONLY STRATEGY ====================

def write_db_only_create_item(item_data: ItemCreate, db: Session) -> Dict[str, Any]:
    """
    Write to Database Only Strategy:
    - Writes directly to database
    - Does not touch cache
    - Cache will be populated on next read (if using Read-Through)
    - Useful for write-heavy scenarios where data might not be read immediately
    
    Args:
        item_data: Item data to create
        db: Database session
        
    Returns:
        Created item data as dict
    """
    # Create item in database only
    db_item = Item(
        name=item_data.name,
        description=item_data.description,
        value=item_data.value
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    print(f"[DB-Only] Created item {db_item.id} in database (cache not updated)")
    
    return item_to_dict(db_item)


def write_db_only_update_item(
    item_id: int, 
    item_data: ItemCreate, 
    db: Session
) -> Optional[Dict[str, Any]]:
    """
    Write to Database Only Strategy for Updates:
    - Updates database only
    - Does not update cache (cache may become stale)
    - Cache will be refreshed on next read (if using Read-Through)
    
    Args:
        item_id: ID of the item to update
        item_data: Updated item data
        db: Database session
        
    Returns:
        Updated item data as dict or None if not found
    """
    # Update in database only
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return None
    
    db_item.name = item_data.name
    db_item.description = item_data.description
    db_item.value = item_data.value
    db.commit()
    db.refresh(db_item)
    
    print(f"[DB-Only] Updated item {item_id} in database (cache not updated - may be stale)")
    
    # Optionally invalidate cache so next read fetches fresh data
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    delete_from_cache(cache_key)
    print(f"[DB-Only] Invalidated cache for item {item_id}")
    
    return item_to_dict(db_item)


def write_db_only_delete_item(item_id: int, db: Session) -> bool:
    """
    Write to Database Only Strategy for Deletes:
    - Deletes from database only
    - Optionally invalidates cache (recommended to avoid stale data)
    
    Args:
        item_id: ID of the item to delete
        db: Database session
        
    Returns:
        True if deleted, False if not found
    """
    # Delete from database only
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return False
    
    db.delete(db_item)
    db.commit()
    
    print(f"[DB-Only] Deleted item {item_id} from database")
    
    # Invalidate cache to prevent serving deleted items
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    delete_from_cache(cache_key)
    print(f"[DB-Only] Invalidated cache for item {item_id}")
    
    return True

