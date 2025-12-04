"""
Cache Invalidation Strategy Implementations for Items
Integrates different invalidation strategies with item operations
"""
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from app.models.database import Item
from app.core.cache import get_cache_key, get_from_cache, set_in_cache, delete_from_cache, CACHE_TTL
from app.strategies.invalidation import (
    ttl_invalidation,
    write_through_invalidation,
    event_based_invalidation,
    cache_aside_invalidation
)
from app.models.schemas import ItemCreate

CACHE_KEY_PREFIX = "item"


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

CACHE_KEY_PREFIX = "item"


# ==================== 1. TTL-BASED EXPIRATION ====================

def ttl_based_get_item(item_id: int, db: Session) -> Optional[Dict[str, Any]]:
    """
    Get item with TTL-based expiration.
    Cache expires automatically after TTL - no manual invalidation needed.
    """
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    
    # Try cache first (TTL handled by Redis)
    cached_item = ttl_invalidation.get_with_ttl_check(cache_key)
    if cached_item:
        print(f"[TTL-Based] Cache HIT for item {item_id}")
        return cached_item
    
    # Cache miss or expired - fetch from database
    print(f"[TTL-Based] Cache MISS/EXPIRED for item {item_id} - fetching from database")
    item = db.query(Item).filter(Item.id == item_id).first()
    
    if not item:
        return None
    
    # Store in cache with TTL
    item_dict = item_to_dict(item)
    ttl_invalidation.set_with_ttl(cache_key, item_dict, CACHE_TTL)
    print(f"[TTL-Based] Stored item {item_id} in cache with TTL={CACHE_TTL}s")
    
    return item_dict


def ttl_based_create_item(item_data: ItemCreate, db: Session) -> Dict[str, Any]:
    """Create item - cache will expire based on TTL"""
    # Create in database
    db_item = Item(
        name=item_data.name,
        description=item_data.description,
        value=item_data.value
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    # Store in cache with TTL
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(db_item.id))
    item_dict = item_to_dict(db_item)
    ttl_invalidation.set_with_ttl(cache_key, item_dict, CACHE_TTL)
    
    print(f"[TTL-Based] Created item {db_item.id} - cache expires in {CACHE_TTL}s")
    return item_dict


# ==================== 2. WRITE-THROUGH INVALIDATION ====================

def write_through_invalidation_get_item(item_id: int, db: Session) -> Optional[Dict[str, Any]]:
    """Get item - cache updated on writes"""
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    
    cached_item = get_from_cache(cache_key)
    if cached_item:
        print(f"[Write-Through Invalidation] Cache HIT for item {item_id}")
        return cached_item
    
    # Cache miss - fetch from database
    print(f"[Write-Through Invalidation] Cache MISS for item {item_id}")
    item = db.query(Item).filter(Item.id == item_id).first()
    
    if not item:
        return None
    
    item_dict = item_to_dict(item)
    set_in_cache(cache_key, item_dict, CACHE_TTL)
    return item_dict


def write_through_invalidation_create_item(item_data: ItemCreate, db: Session) -> Dict[str, Any]:
    """
    Create item with write-through invalidation.
    Cache is updated immediately on write.
    """
    # Create in database
    db_item = Item(
        name=item_data.name,
        description=item_data.description,
        value=item_data.value
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    # Update cache immediately (write-through)
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(db_item.id))
    item_dict = item_to_dict(db_item)
    write_through_invalidation.invalidate_on_write(cache_key, item_dict)
    
    print(f"[Write-Through Invalidation] Created item {db_item.id} - cache updated")
    return item_dict


def write_through_invalidation_update_item(
    item_id: int, 
    item_data: ItemCreate, 
    db: Session
) -> Optional[Dict[str, Any]]:
    """Update item - cache invalidated/updated immediately"""
    # Update in database
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return None
    
    db_item.name = item_data.name
    db_item.description = item_data.description
    db_item.value = item_data.value
    db.commit()
    db.refresh(db_item)
    
    # Update cache immediately (write-through)
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    item_dict = item_to_dict(db_item)
    write_through_invalidation.invalidate_on_write(cache_key, item_dict)
    
    print(f"[Write-Through Invalidation] Updated item {item_id} - cache updated")
    return item_dict


def write_through_invalidation_delete_item(item_id: int, db: Session) -> bool:
    """Delete item - cache invalidated immediately"""
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return False
    
    db.delete(db_item)
    db.commit()
    
    # Invalidate cache immediately (write-through)
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    write_through_invalidation.invalidate_on_write(cache_key, None)
    
    print(f"[Write-Through Invalidation] Deleted item {item_id} - cache invalidated")
    return True


# ==================== 3. EVENT-BASED INVALIDATION ====================

def event_based_get_item(item_id: int, db: Session) -> Optional[Dict[str, Any]]:
    """Get item - invalidations broadcast via pub/sub"""
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    
    cached_item = get_from_cache(cache_key)
    if cached_item:
        print(f"[Event-Based] Cache HIT for item {item_id}")
        return cached_item
    
    # Cache miss - fetch from database
    print(f"[Event-Based] Cache MISS for item {item_id}")
    item = db.query(Item).filter(Item.id == item_id).first()
    
    if not item:
        return None
    
    item_dict = item_to_dict(item)
    set_in_cache(cache_key, item_dict, CACHE_TTL)
    return item_dict


def event_based_create_item(item_data: ItemCreate, db: Session) -> Dict[str, Any]:
    """Create item - invalidation event published"""
    # Create in database
    db_item = Item(
        name=item_data.name,
        description=item_data.description,
        value=item_data.value
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    # Store in cache
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(db_item.id))
    item_dict = item_to_dict(db_item)
    set_in_cache(cache_key, item_dict, CACHE_TTL)
    
    # Publish invalidation event (for other instances)
    # Note: We don't invalidate our own cache since we just updated it
    print(f"[Event-Based] Created item {db_item.id} - event published")
    return item_dict


def event_based_update_item(
    item_id: int, 
    item_data: ItemCreate, 
    db: Session
) -> Optional[Dict[str, Any]]:
    """Update item - invalidation event published"""
    # Update in database
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return None
    
    db_item.name = item_data.name
    db_item.description = item_data.description
    db_item.value = item_data.value
    db.commit()
    db.refresh(db_item)
    
    # Invalidate cache and publish event
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    delete_from_cache(cache_key)
    event_based_invalidation.publish_invalidation(cache_key)
    
    # Update with new value
    item_dict = item_to_dict(db_item)
    set_in_cache(cache_key, item_dict, CACHE_TTL)
    
    print(f"[Event-Based] Updated item {item_id} - event published")
    return item_dict


def event_based_delete_item(item_id: int, db: Session) -> bool:
    """Delete item - invalidation event published"""
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return False
    
    db.delete(db_item)
    db.commit()
    
    # Invalidate cache and publish event
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    delete_from_cache(cache_key)
    event_based_invalidation.publish_invalidation(cache_key)
    
    print(f"[Event-Based] Deleted item {item_id} - event published")
    return True


# ==================== 4. CACHE-ASIDE WITH MANUAL INVALIDATION ====================

def cache_aside_get_item(item_id: int, db: Session) -> Optional[Dict[str, Any]]:
    """Get item using cache-aside pattern"""
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    
    def fetch_from_db():
        item = db.query(Item).filter(Item.id == item_id).first()
        return item_to_dict(item) if item else None
    
    return cache_aside_invalidation.get_or_fetch(cache_key, fetch_from_db)


def cache_aside_create_item(item_data: ItemCreate, db: Session) -> Dict[str, Any]:
    """Create item - manual invalidation required"""
    # Create in database
    db_item = Item(
        name=item_data.name,
        description=item_data.description,
        value=item_data.value
    )
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    # Store in cache
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(db_item.id))
    item_dict = item_to_dict(db_item)
    set_in_cache(cache_key, item_dict, CACHE_TTL)
    
    print(f"[Cache-Aside] Created item {db_item.id} - manual invalidation available")
    return item_dict


def cache_aside_update_item(
    item_id: int, 
    item_data: ItemCreate, 
    db: Session
) -> Optional[Dict[str, Any]]:
    """Update item - manual invalidation required"""
    # Update in database
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return None
    
    db_item.name = item_data.name
    db_item.description = item_data.description
    db_item.value = item_data.value
    db.commit()
    db.refresh(db_item)
    
    # Manually invalidate cache
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    cache_aside_invalidation.invalidate(cache_key)
    
    # Update cache with new value
    item_dict = item_to_dict(db_item)
    set_in_cache(cache_key, item_dict, CACHE_TTL)
    
    print(f"[Cache-Aside] Updated item {item_id} - cache manually invalidated and updated")
    return item_dict


def cache_aside_delete_item(item_id: int, db: Session) -> bool:
    """Delete item - manual invalidation required"""
    db_item = db.query(Item).filter(Item.id == item_id).first()
    if not db_item:
        return False
    
    db.delete(db_item)
    db.commit()
    
    # Manually invalidate cache
    cache_key = get_cache_key(CACHE_KEY_PREFIX, str(item_id))
    cache_aside_invalidation.invalidate(cache_key)
    
    print(f"[Cache-Aside] Deleted item {item_id} - cache manually invalidated")
    return True

