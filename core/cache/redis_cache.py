from .cache_interface import CacheInterface
from typing import Any, Optional
import pickle

# Try to import redis, but don't fail if it's not installed
try:
    import redis
except ImportError:
    redis = None

class RedisCache(CacheInterface):
    """Redis-based cache implementation."""

    def __init__(self, host: str = 'localhost', port: int = 6379, db: int = 0, password: Optional[str] = None, **kwargs):
        if redis is None:
            raise ImportError("Le package Redis n'est pas installé. Installez-le avec 'pip install redis'.")
        # Ensure default connection timeout so tests don't hang
        if "socket_timeout" not in kwargs:
            kwargs["socket_timeout"] = 3.0
        self.client = redis.Redis(host=host, port=port, db=db, password=password, **kwargs)

    def ping(self) -> bool:
        """Ping the Redis server to verify connectivity."""
        try:
            return bool(self.client.ping())
        except Exception as e:
            raise ConnectionError(f"Impossible d'atteindre le serveur Redis: {e}")

    def get(self, key: str) -> Any:
        try:
            value = self.client.get(key)
            if value is not None:
                try:
                    return pickle.loads(value)
                except pickle.UnpicklingError:
                    return value
            return None
        except Exception:
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        try:
            pickled_value = pickle.dumps(value)
            self.client.set(key, pickled_value, ex=ttl)
        except Exception:
            pass

    def delete(self, key: str) -> None:
        try:
            self.client.delete(key)
        except Exception:
            pass

    def clear(self) -> None:
        try:
            self.client.flushdb()
        except Exception:
            pass

    def exists(self, key: str) -> bool:
        try:
            return bool(self.client.exists(key))
        except Exception:
            return False

