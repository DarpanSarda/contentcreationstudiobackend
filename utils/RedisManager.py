"""
Redis Manager - A simple and minimal Redis client wrapper
"""

import logging
import json
import os
from typing import Any, Optional
import redis
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


class RedisManager:
    """
    A minimal Redis manager for caching and data storage.

    Features:
    - Simple get/set operations
    - JSON serialization support
    - Expiration handling
    - Connection pooling (built into redis-py)
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        db: int = 0,
    ):
        """
        Initialize Redis connection.

        Args:
            host: Redis host (defaults to env var REDIS_HOST or 'localhost')
            port: Redis port (defaults to env var REDIS_PORT or 6379)
            db: Redis database number (default: 0)
        """
        self.host = host or os.getenv('REDIS_HOST', 'localhost')
        self.port = port or int(os.getenv('REDIS_PORT', 6379))
        self.db = db

        try:
            self.client = redis.Redis(
                host=self.host,
                port=self.port,
                db=self.db,
            )
            # Test connection
            self.client.ping()
            logger.info(f"Redis connected: {self.host}:{self.port}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    def set(self, key: str, value: Any, expire: Optional[int] = None) -> bool:
        """
        Set a key-value pair in Redis.

        Args:
            key: The key to set
            value: The value (will be JSON-serialized if not a string)
            expire: Optional expiration time in seconds

        Returns:
            bool: True if successful
        """
        try:
            if not isinstance(value, str):
                value = json.dumps(value)

            if expire:
                return self.client.setex(key, expire, value)
            else:
                return self.client.set(key, value)
        except Exception as e:
            logger.error(f"Error setting key {key}: {e}")
            return False

    def get(self, key: str, parse_json: bool = True) -> Optional[Any]:
        """
        Get a value from Redis.

        Args:
            key: The key to retrieve
            parse_json: If True, tries to parse value as JSON (default: True)

        Returns:
            The value, or None if key doesn't exist
        """
        try:
            value = self.client.get(key)
            if value is None:
                return None

            if parse_json:
                try:
                    return json.loads(value)
                except (json.JSONDecodeError, TypeError):
                    return value
            return value
        except Exception as e:
            logger.error(f"Error getting key {key}: {e}")
            return None

    def delete(self, *keys: str) -> int:
        """
        Delete one or more keys.

        Args:
            *keys: One or more keys to delete

        Returns:
            int: Number of keys deleted
        """
        try:
            return self.client.delete(*keys)
        except Exception as e:
            logger.error(f"Error deleting keys: {e}")
            return 0

    def exists(self, key: str) -> bool:
        """
        Check if a key exists.

        Args:
            key: The key to check

        Returns:
            bool: True if key exists
        """
        try:
            return bool(self.client.exists(key))
        except Exception as e:
            logger.error(f"Error checking key {key}: {e}")
            return False

    # Alias methods for compatibility
    def set_value(self, key: str, value: Any, expiry: Optional[int] = None) -> bool:
        """Alias for set() method with expiry parameter."""
        return self.set(key, value, expire=expiry)

    def get_value(self, key: str) -> Optional[str]:
        """Get value as string (no JSON parsing)."""
        return self.get(key, parse_json=False)

    # Token blacklist methods
    def blacklist_token(self, token: str, expiry: int = 86400) -> bool:
        """
        Add a token to the blacklist.

        Args:
            token: JWT token to blacklist
            expiry: Expiration time in seconds (default: 24 hours)

        Returns:
            bool: True if successful
        """
        key = f"blacklist:token:{token}"
        return self.set(key, "blacklisted", expire=expiry)

    def is_token_blacklisted(self, token: str) -> bool:
        """
        Check if a token is blacklisted.

        Args:
            token: JWT token to check

        Returns:
            bool: True if token is blacklisted
        """
        key = f"blacklist:token:{token}"
        return self.exists(key)
