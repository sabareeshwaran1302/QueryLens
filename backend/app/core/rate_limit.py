import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


class RateLimiter:
    """Sliding-window rate limiter with Redis support and thread-safe memory fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._redis_client = None
        self._redis_checked = False

    def _get_redis(self):
        if self._redis_checked:
            return self._redis_client
        self._redis_checked = True
        settings = get_settings()
        try:
            import redis

            client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
            client.ping()
            self._redis_client = client
        except Exception:
            self._redis_client = None
        return self._redis_client

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> None:
        now = time.time()
        redis_client = self._get_redis()
        if redis_client is not None:
            try:
                redis_key = f"ql:rl:{key}"
                pipe = redis_client.pipeline()
                pipe.zremrangebyscore(redis_key, 0, now - window_seconds)
                pipe.zadd(redis_key, {f"{now}:{uuid.uuid4().hex}": now})
                pipe.zcard(redis_key)
                pipe.expire(redis_key, window_seconds)
                _, _, count, _ = pipe.execute()
                if count > max_requests:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Rate limit exceeded. Please retry shortly.",
                    )
                return
            except HTTPException:
                raise
            except Exception:
                # Fall back to in-memory limiter if Redis drops mid-request
                pass

        with self._lock:
            bucket = self._buckets[key]
            cutoff = now - window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(self._buckets) > 1024:
                stale_keys = [
                    k for k, v in self._buckets.items() if k != key and (not v or v[-1] <= cutoff)
                ]
                for stale_key in stale_keys:
                    del self._buckets[stale_key]
            if len(bucket) >= max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please retry shortly.",
                )
            bucket.append(now)


rate_limiter = RateLimiter()


def limit_auth_requests(request: Request) -> None:
    settings = get_settings()
    if settings.environment == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth:{client_ip}", settings.rate_limit_auth_per_minute, 60)


def limit_api_requests(request: Request) -> None:
    settings = get_settings()
    if settings.environment == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"api:{client_ip}", settings.rate_limit_api_per_minute, 60)
