import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, Request, status

from app.api.deps import TokenClaims, get_current_user
from app.db.redis import get_redis_client

_FIXED_WINDOW_LUA = """
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end
local ttl = redis.call("TTL", KEYS[1])
return {current, ttl}
"""


async def _enforce_rate_limit(
    redis_conn: aioredis.Redis,
    bucket_key: str,
    limit: int,
    window_seconds: int,
) -> None:
    try:
        count, ttl = await redis_conn.eval(_FIXED_WINDOW_LUA, 1, bucket_key, window_seconds)
    except aioredis.RedisError:
        # Local dev fallback if Redis is down; in strict prod you can raise 503 instead.
        return

    if int(count) > limit:
        retry_after = max(int(ttl), 1)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded ({limit} requests per {window_seconds}s). Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )


async def rate_limit_login(
    request: Request,
    redis_conn: aioredis.Redis = Depends(get_redis_client),
) -> None:
    client_ip = request.client.host if request.client else "unknown"
    key = f"rl:login:ip:{client_ip}"
    await _enforce_rate_limit(redis_conn, bucket_key=key, limit=10, window_seconds=60)


async def rate_limit_chat(
    current_user: TokenClaims = Depends(get_current_user),
    redis_conn: aioredis.Redis = Depends(get_redis_client),
) -> None:
    key = f"rl:chat:user:{current_user.user_id}"
    await _enforce_rate_limit(redis_conn, bucket_key=key, limit=30, window_seconds=60)
