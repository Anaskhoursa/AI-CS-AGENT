from collections.abc import AsyncGenerator

import redis.asyncio as aioredis

from app.core.config import settings

redis_client: aioredis.Redis = aioredis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)


async def get_redis_client() -> AsyncGenerator[aioredis.Redis, None]:
    yield redis_client


async def close_redis() -> None:
    await redis_client.aclose()
