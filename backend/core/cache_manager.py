"""
Cache Manager for API Response Caching.

Implements an in-memory TTL cache to avoid redundant external API calls.
Thread-safe and async-compatible.
"""

import logging
import time
import hashlib
import json
from typing import Any, Optional, Dict
from collections import OrderedDict
import asyncio

logger = logging.getLogger(__name__)


class CacheManager:
    """
    In-memory TTL cache for external API responses.
    
    Features:
    - Configurable TTL per entry
    - Maximum cache size with LRU eviction
    - Thread-safe operations via asyncio Lock
    - Cache hit/miss statistics
    """
    
    DEFAULT_TTL = 3600  # 1 hour default
    MAX_SIZE = 1000     # Maximum cached entries
    
    def __init__(self, default_ttl: int = DEFAULT_TTL, max_size: int = MAX_SIZE):
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._default_ttl = default_ttl
        self._max_size = max_size
        self._lock = asyncio.Lock()
        self._hits = 0
        self._misses = 0
    
    def _make_key(self, namespace: str, identifier: str, params: Optional[dict] = None) -> str:
        """Generate a deterministic cache key."""
        key_parts = f"{namespace}:{identifier}"
        if params:
            sorted_params = json.dumps(params, sort_keys=True, default=str)
            key_parts += f":{sorted_params}"
        return hashlib.sha256(key_parts.encode()).hexdigest()
    
    async def get(self, namespace: str, identifier: str, params: Optional[dict] = None) -> Optional[Any]:
        """Retrieve a value from cache if present and not expired."""
        key = self._make_key(namespace, identifier, params)
        async with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                self._misses += 1
                return None
            if time.time() > entry["expires_at"]:
                del self._cache[key]
                self._misses += 1
                return None
            # Move to end (most recently used)
            self._cache.move_to_end(key)
            self._hits += 1
            return entry["value"]
    
    async def set(self, namespace: str, identifier: str, value: Any,
                  params: Optional[dict] = None, ttl: Optional[int] = None):
        """Store a value in cache with TTL."""
        key = self._make_key(namespace, identifier, params)
        ttl = ttl or self._default_ttl
        async with self._lock:
            # Evict oldest entries if at capacity
            while len(self._cache) >= self._max_size:
                self._cache.popitem(last=False)
            self._cache[key] = {
                "value": value,
                "expires_at": time.time() + ttl,
                "created_at": time.time()
            }
    
    async def invalidate(self, namespace: str, identifier: str, params: Optional[dict] = None):
        """Remove a specific entry from cache."""
        key = self._make_key(namespace, identifier, params)
        async with self._lock:
            self._cache.pop(key, None)
    
    async def clear(self):
        """Clear entire cache."""
        async with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0
    
    def get_stats(self) -> Dict[str, Any]:
        """Return cache statistics."""
        total = self._hits + self._misses
        return {
            "size": len(self._cache),
            "max_size": self._max_size,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": f"{(self._hits / total * 100):.1f}%" if total > 0 else "N/A",
            "default_ttl": self._default_ttl
        }


# Global cache instance
_global_cache: Optional[CacheManager] = None


def get_cache() -> CacheManager:
    """Get or create the global cache instance."""
    global _global_cache
    if _global_cache is None:
        _global_cache = CacheManager()
    return _global_cache
