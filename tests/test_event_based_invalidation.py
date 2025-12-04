"""Tests for event-based cache invalidation strategy"""
import pytest
import time
import json
from app.models.database import Item
from app.core.cache import get_cache_key, get_from_cache, set_in_cache, redis_client
from app.strategies.invalidation import EventBasedInvalidation, INVALIDATION_CHANNEL
from app.services.item_service import (
    event_based_get_item,
    event_based_create_item,
    event_based_update_item,
    event_based_delete_item
)


class TestEventBasedInvalidation:
    """Test event-based cache invalidation"""
    
    def test_publish_invalidation(self, clean_cache):
        """Test publishing invalidation event"""
        strategy = EventBasedInvalidation()
        key = "test:key"
        
        result = strategy.publish_invalidation(key)
        assert result is True
    
    def test_publish_invalidation_pattern(self, clean_cache):
        """Test publishing invalidation pattern event"""
        strategy = EventBasedInvalidation()
        pattern = "item:*"
        
        result = strategy.publish_invalidation_pattern(pattern)
        assert result is True
    
    def test_listener_receives_invalidation(self, clean_cache):
        """Test that listener receives invalidation events"""
        strategy = EventBasedInvalidation()
        received_keys = []
        
        def callback(key):
            received_keys.append(key)
        
        # Start listener
        strategy.start_listener(callback=callback)
        time.sleep(0.5)  # Give listener time to start
        
        # Set a value in cache
        key = "test:listener"
        set_in_cache(key, {"data": "test"})
        assert get_from_cache(key) is not None
        
        # Publish invalidation
        strategy.publish_invalidation(key)
        time.sleep(0.5)  # Give listener time to process
        
        # Verify cache was invalidated
        assert get_from_cache(key) is None
        
        # Stop listener
        strategy.stop_listener()
    
    def test_invalidate_method_publishes_event(self, clean_cache):
        """Test that invalidate method publishes event"""
        strategy = EventBasedInvalidation()
        key = "test:invalidate"
        
        # Set value
        set_in_cache(key, {"data": "test"})
        
        # Invalidate (should publish event)
        result = strategy.invalidate(key)
        assert result is True
        
        # Verify local cache is invalidated
        assert get_from_cache(key) is None


class TestEventBasedItemOperations:
    """Test event-based invalidation with item operations"""
    
    def test_create_item_with_event_based(self, db_session, clean_cache, sample_item_data):
        """Test creating item with event-based invalidation"""
        from app.models.schemas import ItemCreate
        
        item_data = ItemCreate(**sample_item_data)
        result = event_based_create_item(item_data, db_session)
        
        assert result is not None
        assert result["name"] == sample_item_data["name"]
    
    def test_update_item_publishes_event(self, db_session, clean_cache):
        """Test that updating item publishes invalidation event"""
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
        
        # Update item (should publish event)
        update_data = ItemCreate(name="Updated", description="Updated", value=200)
        result = event_based_update_item(item.id, update_data, db_session)
        
        assert result is not None
        assert result["name"] == "Updated"
        
        # Verify cache was invalidated and updated
        cached = get_from_cache(cache_key)
        assert cached is not None
        assert cached["name"] == "Updated"
    
    def test_delete_item_publishes_event(self, db_session, clean_cache):
        """Test that deleting item publishes invalidation event"""
        # Create item
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Cache the item
        cache_key = get_cache_key("item", str(item.id))
        from app.services.item_service import item_to_dict
        set_in_cache(cache_key, item_to_dict(item))
        
        # Delete item (should publish event)
        result = event_based_delete_item(item.id, db_session)
        assert result is True
        
        # Verify cache is invalidated
        cached = get_from_cache(cache_key)
        assert cached is None

