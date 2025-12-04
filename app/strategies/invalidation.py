"""
Cache Invalidation Strategies Implementation

This module implements different cache invalidation approaches:
1. TTL-based expiration (simplest)
2. Write-through invalidation (invalidate on writes)
3. Event-based invalidation (using pub/sub)
4. Cache-aside pattern with manual invalidation
"""
import redis
import json
import threading
import time
from typing import Optional, Dict, Any, Callable
from app.core.cache import redis_client, get_cache_key, get_from_cache, set_in_cache, delete_from_cache, CACHE_TTL

# Pub/Sub channel for cache invalidation events
INVALIDATION_CHANNEL = "cache_invalidation"


class CacheInvalidationStrategy:
    """Base class for cache invalidation strategies"""
    
    def invalidate(self, key: str) -> bool:
        """Invalidate a cache key"""
        raise NotImplementedError
    
    def invalidate_pattern(self, pattern: str) -> bool:
        """Invalidate all keys matching a pattern"""
        raise NotImplementedError


# ==================== 1. TTL-BASED EXPIRATION ====================

class TTLBasedInvalidation(CacheInvalidationStrategy):
    """
    TTL-based expiration (simplest)
    - Cache entries expire automatically after TTL
    - No manual invalidation needed
    - Simple but may serve stale data until expiration
    """
    
    def __init__(self, default_ttl: int = CACHE_TTL):
        self.default_ttl = default_ttl
    
    def set_with_ttl(self, key: str, value: dict, ttl: Optional[int] = None) -> bool:
        """Set cache value with TTL"""
        ttl = ttl or self.default_ttl
        return set_in_cache(key, value, ttl)
    
    def invalidate(self, key: str) -> bool:
        """Manually invalidate (delete) a key"""
        return delete_from_cache(key)
    
    def invalidate_pattern(self, pattern: str) -> bool:
        """Invalidate all keys matching pattern"""
        try:
            keys = redis_client.keys(pattern)
            if keys:
                redis_client.delete(*keys)
                return True
            return False
        except Exception as e:
            print(f"TTL invalidation error: {e}")
            return False
    
    def get_with_ttl_check(self, key: str) -> Optional[dict]:
        """Get value - TTL is handled automatically by Redis"""
        return get_from_cache(key)


# ==================== 2. WRITE-THROUGH INVALIDATION ====================

class WriteThroughInvalidation(CacheInvalidationStrategy):
    """
    Write-through invalidation (invalidate on writes)
    - On write operations, cache is updated/invalidated immediately
    - Ensures cache consistency with database
    - Cache and database are always in sync
    """
    
    def invalidate_on_write(self, key: str, new_value: Optional[dict] = None) -> bool:
        """
        Invalidate or update cache on write
        
        Args:
            key: Cache key to invalidate
            new_value: If provided, update cache with new value; otherwise delete
        """
        if new_value:
            # Update cache with new value
            return set_in_cache(key, new_value, CACHE_TTL)
        else:
            # Invalidate (delete) cache entry
            return delete_from_cache(key)
    
    def invalidate(self, key: str) -> bool:
        """Invalidate a cache key"""
        return delete_from_cache(key)
    
    def invalidate_pattern(self, pattern: str) -> bool:
        """Invalidate all keys matching pattern"""
        try:
            keys = redis_client.keys(pattern)
            if keys:
                redis_client.delete(*keys)
                return True
            return False
        except Exception as e:
            print(f"Write-through invalidation error: {e}")
            return False


# ==================== 3. EVENT-BASED INVALIDATION (PUB/SUB) ====================

class EventBasedInvalidation(CacheInvalidationStrategy):
    """
    Event-based invalidation (using pub/sub)
    - Uses Redis pub/sub to broadcast invalidation events
    - Multiple instances can listen and invalidate their local caches
    - Decoupled invalidation across distributed systems
    """
    
    def __init__(self):
        self.pubsub = redis_client.pubsub()
        self.pubsub.subscribe(INVALIDATION_CHANNEL)
        self.listener_thread = None
        self.running = False
        self.invalidation_callbacks: Dict[str, Callable] = {}
    
    def publish_invalidation(self, key: str) -> bool:
        """
        Publish invalidation event
        
        Args:
            key: Cache key to invalidate
            
        Returns:
            True if published successfully
        """
        try:
            message = json.dumps({"action": "invalidate", "key": key})
            redis_client.publish(INVALIDATION_CHANNEL, message)
            print(f"[Event-Based] Published invalidation event for key: {key}")
            return True
        except Exception as e:
            print(f"[Event-Based] Publish error: {e}")
            return False
    
    def publish_invalidation_pattern(self, pattern: str) -> bool:
        """Publish invalidation event for a pattern"""
        try:
            message = json.dumps({"action": "invalidate_pattern", "pattern": pattern})
            redis_client.publish(INVALIDATION_CHANNEL, message)
            print(f"[Event-Based] Published invalidation event for pattern: {pattern}")
            return True
        except Exception as e:
            print(f"[Event-Based] Publish error: {e}")
            return False
    
    def start_listener(self, callback: Optional[Callable] = None):
        """
        Start listening for invalidation events
        
        Args:
            callback: Optional callback function(key: str) to handle invalidations
        """
        if self.running:
            return
        
        self.running = True
        
        def listen():
            print("[Event-Based] Started listening for invalidation events")
            while self.running:
                try:
                    message = self.pubsub.get_message(timeout=1.0)
                    if message and message['type'] == 'message':
                        data = json.loads(message['data'])
                        action = data.get('action')
                        
                        if action == 'invalidate':
                            key = data.get('key')
                            delete_from_cache(key)
                            print(f"[Event-Based] Invalidated key: {key}")
                            if callback:
                                callback(key)
                        
                        elif action == 'invalidate_pattern':
                            pattern = data.get('pattern')
                            keys = redis_client.keys(pattern)
                            if keys:
                                redis_client.delete(*keys)
                                print(f"[Event-Based] Invalidated pattern: {pattern} ({len(keys)} keys)")
                                if callback:
                                    callback(pattern)
                except Exception as e:
                    if self.running:
                        print(f"[Event-Based] Listener error: {e}")
        
        self.listener_thread = threading.Thread(target=listen, daemon=True)
        self.listener_thread.start()
    
    def stop_listener(self):
        """Stop listening for invalidation events"""
        self.running = False
        if self.pubsub:
            self.pubsub.unsubscribe(INVALIDATION_CHANNEL)
        print("[Event-Based] Stopped listening for invalidation events")
    
    def invalidate(self, key: str) -> bool:
        """Invalidate by publishing event"""
        # Also invalidate locally
        delete_from_cache(key)
        # Publish event for other instances
        return self.publish_invalidation(key)
    
    def invalidate_pattern(self, pattern: str) -> bool:
        """Invalidate pattern by publishing event"""
        # Also invalidate locally
        try:
            keys = redis_client.keys(pattern)
            if keys:
                redis_client.delete(*keys)
        except:
            pass
        # Publish event for other instances
        return self.publish_invalidation_pattern(pattern)


# ==================== 4. CACHE-ASIDE WITH MANUAL INVALIDATION ====================

class CacheAsideManualInvalidation(CacheInvalidationStrategy):
    """
    Cache-aside pattern with manual invalidation
    - Application manages cache explicitly
    - Manual invalidation when data changes
    - Full control over cache lifecycle
    """
    
    def get_or_fetch(self, key: str, fetch_func: Callable) -> Optional[dict]:
        """
        Cache-aside pattern: get from cache or fetch from source
        
        Args:
            key: Cache key
            fetch_func: Function to fetch data if cache miss
            
        Returns:
            Cached or fetched data
        """
        # Try cache first
        cached = get_from_cache(key)
        if cached:
            print(f"[Cache-Aside] Cache HIT for key: {key}")
            return cached
        
        # Cache miss - fetch from source
        print(f"[Cache-Aside] Cache MISS for key: {key} - fetching from source")
        data = fetch_func()
        if data:
            set_in_cache(key, data, CACHE_TTL)
            print(f"[Cache-Aside] Stored in cache: {key}")
        return data
    
    def invalidate(self, key: str) -> bool:
        """Manually invalidate a cache key"""
        result = delete_from_cache(key)
        if result:
            print(f"[Cache-Aside] Manually invalidated key: {key}")
        return result
    
    def invalidate_pattern(self, pattern: str) -> bool:
        """Manually invalidate all keys matching pattern"""
        try:
            keys = redis_client.keys(pattern)
            if keys:
                deleted = redis_client.delete(*keys)
                print(f"[Cache-Aside] Manually invalidated {deleted} keys matching pattern: {pattern}")
                return True
            return False
        except Exception as e:
            print(f"[Cache-Aside] Invalidation error: {e}")
            return False
    
    def invalidate_all(self) -> bool:
        """Invalidate all cache entries (use with caution!)"""
        try:
            keys = redis_client.keys("item:*")
            if keys:
                redis_client.delete(*keys)
                print(f"[Cache-Aside] Invalidated all cache entries ({len(keys)} keys)")
                return True
            return False
        except Exception as e:
            print(f"[Cache-Aside] Invalidation error: {e}")
            return False


# Global instances
ttl_invalidation = TTLBasedInvalidation()
write_through_invalidation = WriteThroughInvalidation()
event_based_invalidation = EventBasedInvalidation()
cache_aside_invalidation = CacheAsideManualInvalidation()

