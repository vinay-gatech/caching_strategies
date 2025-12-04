"""Tests for cache-aside with manual invalidation strategy"""
import pytest
from app.models.database import Item
from app.core.cache import get_cache_key, get_from_cache, set_in_cache
from app.strategies.invalidation import CacheAsideManualInvalidation
from app.services.item_service import (
    cache_aside_get_item,
    cache_aside_create_item,
    cache_aside_update_item,
    cache_aside_delete_item
)


class TestCacheAsideInvalidation:
    """Test cache-aside with manual invalidation"""
    
    def test_get_or_fetch_cache_hit(self, clean_cache):
        """Test get_or_fetch with cache hit"""
        strategy = CacheAsideManualInvalidation()
        key = "test:key"
        value = {"data": "test"}
        
        # Set value in cache
        set_in_cache(key, value)
        
        # Get or fetch (should hit cache)
        def fetch_func():
            return {"data": "from_db"}
        
        result = strategy.get_or_fetch(key, fetch_func)
        assert result == value  # Should return cached value
    
    def test_get_or_fetch_cache_miss(self, clean_cache):
        """Test get_or_fetch with cache miss"""
        strategy = CacheAsideManualInvalidation()
        key = "test:key"
        db_value = {"data": "from_db"}
        
        # Get or fetch (should miss cache and fetch)
        def fetch_func():
            return db_value
        
        result = strategy.get_or_fetch(key, fetch_func)
        assert result == db_value
        
        # Verify it's now cached
        cached = get_from_cache(key)
        assert cached == db_value
    
    def test_manual_invalidate(self, clean_cache):
        """Test manual invalidation"""
        strategy = CacheAsideManualInvalidation()
        key = "test:key"
        value = {"data": "test"}
        
        # Set value
        set_in_cache(key, value)
        
        # Manually invalidate
        result = strategy.invalidate(key)
        assert result is True
        
        # Verify it's gone
        assert get_from_cache(key) is None
    
    def test_invalidate_pattern(self, clean_cache):
        """Test invalidating keys by pattern"""
        strategy = CacheAsideManualInvalidation()
        
        # Set multiple keys
        set_in_cache("item:1", {"id": 1})
        set_in_cache("item:2", {"id": 2})
        set_in_cache("other:1", {"id": 1})
        
        # Invalidate pattern
        result = strategy.invalidate_pattern("item:*")
        assert result is True
        
        # Verify item keys are gone
        assert get_from_cache("item:1") is None
        assert get_from_cache("item:2") is None
        
        # Verify other key still exists
        assert get_from_cache("other:1") is not None
    
    def test_invalidate_all(self, clean_cache):
        """Test invalidating all cache entries"""
        strategy = CacheAsideManualInvalidation()
        
        # Set multiple item keys
        set_in_cache("item:1", {"id": 1})
        set_in_cache("item:2", {"id": 2})
        set_in_cache("item:3", {"id": 3})
        
        # Invalidate all
        result = strategy.invalidate_all()
        assert result is True
        
        # Verify all item keys are gone
        assert get_from_cache("item:1") is None
        assert get_from_cache("item:2") is None
        assert get_from_cache("item:3") is None


class TestCacheAsideItemOperations:
    """Test cache-aside invalidation with item operations"""
    
    def test_create_item_with_cache_aside(self, db_session, clean_cache, sample_item_data):
        """Test creating item with cache-aside pattern"""
        from app.models.schemas import ItemCreate
        
        item_data = ItemCreate(**sample_item_data)
        result = cache_aside_create_item(item_data, db_session)
        
        assert result is not None
        assert result["name"] == sample_item_data["name"]
    
    def test_get_item_cache_aside_hit(self, db_session, clean_cache):
        """Test getting item with cache hit"""
        # Create item
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Cache the item
        cache_key = get_cache_key("item", str(item.id))
        from app.services.item_service import item_to_dict
        set_in_cache(cache_key, item_to_dict(item))
        
        # Get item (should hit cache)
        result = cache_aside_get_item(item.id, db_session)
        assert result is not None
        assert result["id"] == item.id
    
    def test_get_item_cache_aside_miss(self, db_session, clean_cache):
        """Test getting item with cache miss"""
        # Create item
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Get item (should miss cache and fetch from DB)
        result = cache_aside_get_item(item.id, db_session)
        assert result is not None
        assert result["id"] == item.id
        
        # Verify it's now cached
        cache_key = get_cache_key("item", str(item.id))
        cached = get_from_cache(cache_key)
        assert cached is not None
    
    def test_update_item_manual_invalidation(self, db_session, clean_cache):
        """Test updating item with manual invalidation"""
        from app.models.schemas import ItemCreate
        
        # Create item
        item = Item(name="Original", description="Original", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Cache the item
        cache_key = get_cache_key("item", str(item.id))
        from app.services.item_service import item_to_dict
        set_in_cache(cache_key, item_to_dict(item))
        
        # Update item (should manually invalidate and update cache)
        update_data = ItemCreate(name="Updated", description="Updated", value=200)
        result = cache_aside_update_item(item.id, update_data, db_session)
        
        assert result is not None
        assert result["name"] == "Updated"
        
        # Verify cache is updated
        cached = get_from_cache(cache_key)
        assert cached is not None
        assert cached["name"] == "Updated"
    
    def test_delete_item_manual_invalidation(self, db_session, clean_cache):
        """Test deleting item with manual invalidation"""
        # Create item
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Cache the item
        cache_key = get_cache_key("item", str(item.id))
        from app.services.item_service import item_to_dict
        set_in_cache(cache_key, item_to_dict(item))
        
        # Delete item (should manually invalidate cache)
        result = cache_aside_delete_item(item.id, db_session)
        assert result is True
        
        # Verify cache is invalidated
        cached = get_from_cache(cache_key)
        assert cached is None

