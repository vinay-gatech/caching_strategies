"""Redis cache configuration and utilities"""
import redis
import json
import os
from dotenv import load_dotenv
from typing import Optional

load_dotenv()

# Redis configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
CACHE_TTL = int(os.getenv("CACHE_TTL", "3600"))  # Default 1 hour

# Create Redis connection
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=REDIS_DB,
    decode_responses=True
)


def get_cache_key(key_prefix: str, key: str) -> str:
    """Generate cache key"""
    return f"{key_prefix}:{key}"


def get_from_cache(key: str) -> Optional[dict]:
    """
    Get value from cache
    
    Args:
        key: Cache key
        
    Returns:
        Cached value as dict or None if not found
    """
    try:
        cached_value = redis_client.get(key)
        if cached_value:
            return json.loads(cached_value)
        return None
    except Exception as e:
        print(f"Cache get error: {e}")
        return None


def set_in_cache(key: str, value: dict, ttl: int = CACHE_TTL) -> bool:
    """
    Set value in cache
    
    Args:
        key: Cache key
        value: Value to cache (dict)
        ttl: Time to live in seconds
        
    Returns:
        True if successful, False otherwise
    """
    try:
        serialized_value = json.dumps(value, default=str)
        redis_client.setex(key, ttl, serialized_value)
        return True
    except Exception as e:
        print(f"Cache set error: {e}")
        return False


def delete_from_cache(key: str) -> bool:
    """
    Delete value from cache
    
    Args:
        key: Cache key
        
    Returns:
        True if successful, False otherwise
    """
    try:
        redis_client.delete(key)
        return True
    except Exception as e:
        print(f"Cache delete error: {e}")
        return False


def check_cache_connection() -> bool:
    """Check if Redis connection is available"""
    try:
        redis_client.ping()
        return True
    except Exception:
        return False

