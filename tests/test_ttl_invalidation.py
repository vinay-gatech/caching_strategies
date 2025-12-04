"""Tests for TTL-based cache invalidation strategy"""
import pytest
import time
from app.models.database import Item
from app.core.cache import get_cache_key, get_from_cache, set_in_cache
from app.strategies.invalidation import TTLBasedInvalidation
try:
    from app.services.item_service import ttl_based_get_item, ttl_based_create_item
except ImportError:
    # Fallback for old structure
    pass


class TestTTLBasedInvalidation:
    """Test TTL-based cache invalidation"""
    
    def test_set_with_ttl(self, clean_cache):
        """Test setting cache value with TTL"""
        strategy = TTLBasedInvalidation(default_ttl=5)
        key = "test:key"
        value = {"data": "test"}
        
        result = strategy.set_with_ttl(key, value, ttl=5)
        assert result is True
        
        # Verify value is in cache
        cached = get_from_cache(key)
        assert cached == value
    
    def test_get_with_ttl_check(self, clean_cache):
        """Test getting value with TTL check"""
        strategy = TTLBasedInvalidation()
        key = "test:key"
        value = {"data": "test"}
        
        # Set value
        set_in_cache(key, value, ttl=10)
        
        # Get value
        result = strategy.get_with_ttl_check(key)
        assert result == value
    
    def test_ttl_expiration(self, clean_cache):
        """Test that TTL expires correctly"""
        strategy = TTLBasedInvalidation(default_ttl=1)  # 1 second TTL
        key = "test:expire"
        value = {"data": "test"}
        
        # Set with short TTL
        strategy.set_with_ttl(key, value, ttl=1)
        
        # Verify it exists
        assert strategy.get_with_ttl_check(key) == value
        
        # Wait for expiration
        time.sleep(2)
        
        # Verify it's expired
        assert strategy.get_with_ttl_check(key) is None
    
    def test_manual_invalidation(self, clean_cache):
        """Test manual invalidation of TTL-based cache"""
        strategy = TTLBasedInvalidation()
        key = "test:manual"
        value = {"data": "test"}
        
        # Set value
        strategy.set_with_ttl(key, value)
        
        # Manually invalidate
        result = strategy.invalidate(key)
        assert result is True
        
        # Verify it's gone
        assert strategy.get_with_ttl_check(key) is None
    
    def test_invalidate_pattern(self, clean_cache):
        """Test invalidating keys by pattern"""
        strategy = TTLBasedInvalidation()
        
        # Set multiple keys
        strategy.set_with_ttl("item:1", {"id": 1})
        strategy.set_with_ttl("item:2", {"id": 2})
        strategy.set_with_ttl("other:1", {"id": 1})
        
        # Invalidate pattern
        result = strategy.invalidate_pattern("item:*")
        assert result is True
        
        # Verify item keys are gone
        assert strategy.get_with_ttl_check("item:1") is None
        assert strategy.get_with_ttl_check("item:2") is None
        
        # Verify other key still exists
        assert strategy.get_with_ttl_check("other:1") is not None


class TestTTLBasedItemOperations:
    """Test TTL-based invalidation with item operations"""
    
    def test_create_item_with_ttl(self, db_session, clean_cache, sample_item_data):
        """Test creating item with TTL-based caching"""
        from app.models.schemas import ItemCreate
        
        item_data = ItemCreate(**sample_item_data)
        result = ttl_based_create_item(item_data, db_session)
        
        assert result is not None
        assert result["name"] == sample_item_data["name"]
        assert result["value"] == sample_item_data["value"]
        
        # Verify item is cached
        cache_key = get_cache_key("item", str(result["id"]))
        cached = get_from_cache(cache_key)
        assert cached is not None
        assert cached["name"] == sample_item_data["name"]
    
    def test_get_item_with_ttl_cache_hit(self, db_session, clean_cache):
        """Test getting item with cache hit"""
        # Create item in database
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Cache the item
        cache_key = get_cache_key("item", str(item.id))
        from app.services.item_service import item_to_dict
        item_dict = item_to_dict(item)
        set_in_cache(cache_key, item_dict, ttl=10)
        
        # Get item (should hit cache)
        result = ttl_based_get_item(item.id, db_session)
        assert result is not None
        assert result["id"] == item.id
        assert result["name"] == "Test"
    
    def test_get_item_with_ttl_cache_miss(self, db_session, clean_cache):
        """Test getting item with cache miss"""
        # Create item in database
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Get item (should miss cache and fetch from DB)
        result = ttl_based_get_item(item.id, db_session)
        assert result is not None
        assert result["id"] == item.id
        
        # Verify it's now cached
        cache_key = get_cache_key("item", str(item.id))
        cached = get_from_cache(cache_key)
        assert cached is not None

