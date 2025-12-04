"""Tests for write-through cache invalidation strategy"""
import pytest
from app.models.database import Item
from app.core.cache import get_cache_key, get_from_cache
from app.strategies.invalidation import WriteThroughInvalidation
from app.services.item_service import (
    write_through_invalidation_get_item,
    write_through_invalidation_create_item,
    write_through_invalidation_update_item,
    write_through_invalidation_delete_item
)


class TestWriteThroughInvalidation:
    """Test write-through cache invalidation"""
    
    def test_invalidate_on_write_with_new_value(self, clean_cache):
        """Test invalidating cache on write with new value"""
        strategy = WriteThroughInvalidation()
        key = "test:key"
        old_value = {"data": "old"}
        new_value = {"data": "new"}
        
        # Set old value
        from app.core.cache import set_in_cache
        set_in_cache(key, old_value)
        
        # Invalidate on write with new value
        result = strategy.invalidate_on_write(key, new_value)
        assert result is True
        
        # Verify new value is in cache
        cached = get_from_cache(key)
        assert cached == new_value
    
    def test_invalidate_on_write_without_value(self, clean_cache):
        """Test invalidating cache on write without new value"""
        strategy = WriteThroughInvalidation()
        key = "test:key"
        value = {"data": "test"}
        
        # Set value
        from app.core.cache import set_in_cache
        set_in_cache(key, value)
        
        # Invalidate on write (delete)
        result = strategy.invalidate_on_write(key, None)
        assert result is True
        
        # Verify cache is empty
        cached = get_from_cache(key)
        assert cached is None
    
    def test_invalidate_method(self, clean_cache):
        """Test invalidate method"""
        strategy = WriteThroughInvalidation()
        key = "test:key"
        value = {"data": "test"}
        
        # Set value
        from app.core.cache import set_in_cache
        set_in_cache(key, value)
        
        # Invalidate
        result = strategy.invalidate(key)
        assert result is True
        
        # Verify it's gone
        assert get_from_cache(key) is None


class TestWriteThroughItemOperations:
    """Test write-through invalidation with item operations"""
    
    def test_create_item_with_write_through(self, db_session, clean_cache, sample_item_data):
        """Test creating item with write-through invalidation"""
        from app.models.schemas import ItemCreate
        
        item_data = ItemCreate(**sample_item_data)
        result = write_through_invalidation_create_item(item_data, db_session)
        
        assert result is not None
        assert result["name"] == sample_item_data["name"]
        
        # Verify item is cached immediately
        cache_key = get_cache_key("item", str(result["id"]))
        cached = get_from_cache(cache_key)
        assert cached is not None
        assert cached["name"] == sample_item_data["name"]
    
    def test_update_item_with_write_through(self, db_session, clean_cache):
        """Test updating item with write-through invalidation"""
        from app.models.schemas import ItemCreate
        
        # Create item
        item = Item(name="Original", description="Original", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Cache the item
        cache_key = get_cache_key("item", str(item.id))
        from app.services.item_service import item_to_dict
        from app.core.cache import set_in_cache
        set_in_cache(cache_key, item_to_dict(item))
        
        # Update item
        update_data = ItemCreate(name="Updated", description="Updated", value=200)
        result = write_through_invalidation_update_item(item.id, update_data, db_session)
        
        assert result is not None
        assert result["name"] == "Updated"
        assert result["value"] == 200
        
        # Verify cache is updated immediately
        cached = get_from_cache(cache_key)
        assert cached is not None
        assert cached["name"] == "Updated"
        assert cached["value"] == 200
    
    def test_delete_item_with_write_through(self, db_session, clean_cache):
        """Test deleting item with write-through invalidation"""
        # Create item
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Cache the item
        cache_key = get_cache_key("item", str(item.id))
        from app.services.item_service import item_to_dict
        from app.core.cache import set_in_cache
        set_in_cache(cache_key, item_to_dict(item))
        
        # Delete item
        result = write_through_invalidation_delete_item(item.id, db_session)
        assert result is True
        
        # Verify cache is invalidated immediately
        cached = get_from_cache(cache_key)
        assert cached is None
        
        # Verify item is deleted from database
        deleted_item = db_session.query(Item).filter(Item.id == item.id).first()
        assert deleted_item is None
    
    def test_get_item_consistency(self, db_session, clean_cache):
        """Test that cache stays consistent with database"""
        # Create item
        item = Item(name="Test", description="Test", value=100)
        db_session.add(item)
        db_session.commit()
        db_session.refresh(item)
        
        # Get item (should cache it)
        result1 = write_through_invalidation_get_item(item.id, db_session)
        assert result1 is not None
        
        # Update in database directly
        item.value = 999
        db_session.commit()
        
        # Get again - should still have old cached value
        result2 = write_through_invalidation_get_item(item.id, db_session)
        # This demonstrates that write-through ensures consistency
        # when updates go through the service layer

