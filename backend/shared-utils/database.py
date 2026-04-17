"""
Enterprise GenAI Platform - Database Connection Utilities
Provides async PostgreSQL connection pooling and Redis client.
"""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

import asyncpg
import redis.asyncio as aioredis

from .logger import get_logger

logger = get_logger(__name__)

# ============================================================
# PostgreSQL Connection Pool
# ============================================================

_pg_pool: Optional[asyncpg.Pool] = None


async def get_pg_pool() -> asyncpg.Pool:
    """Get or create the PostgreSQL connection pool."""
    global _pg_pool
    if _pg_pool is None:
        dsn = (
            f"postgresql://{os.getenv('POSTGRES_USER', 'genai_admin')}"
            f":{os.getenv('POSTGRES_PASSWORD', 'supersecretpassword')}"
            f"@{os.getenv('POSTGRES_HOST', 'localhost')}"
            f":{os.getenv('POSTGRES_PORT', '5432')}"
            f"/{os.getenv('POSTGRES_DB', 'genai_platform')}"
        )
        try:
            _pg_pool = await asyncpg.create_pool(
                dsn=dsn,
                min_size=2,
                max_size=10,
                command_timeout=30,
                max_inactive_connection_lifetime=300,
            )
            logger.info("PostgreSQL connection pool created")
        except Exception as e:
            logger.error(f"Failed to create PostgreSQL pool: {e}")
            raise
    return _pg_pool


async def close_pg_pool():
    """Close the PostgreSQL connection pool."""
    global _pg_pool
    if _pg_pool:
        await _pg_pool.close()
        _pg_pool = None
        logger.info("PostgreSQL connection pool closed")


@asynccontextmanager
async def get_pg_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    """Context manager for acquiring a connection from the pool."""
    pool = await get_pg_pool()
    async with pool.acquire() as conn:
        yield conn


# ============================================================
# Redis Client
# ============================================================

_redis_client: Optional[aioredis.Redis] = None


async def get_redis_client() -> aioredis.Redis:
    """Get or create the Redis client."""
    global _redis_client
    if _redis_client is None:
        host = os.getenv("REDIS_HOST", "localhost")
        port = int(os.getenv("REDIS_PORT", "6379"))
        password = os.getenv("REDIS_PASSWORD", None)
        try:
            _redis_client = aioredis.Redis(
                host=host,
                port=port,
                password=password if password else None,
                decode_responses=True,
                max_connections=20,
                socket_timeout=5,
                retry_on_timeout=True,
            )
            await _redis_client.ping()
            logger.info("Redis client connected")
        except Exception as e:
            logger.warning(f"Redis connection failed (non-critical): {e}")
            _redis_client = None
            raise
    return _redis_client


async def close_redis_client():
    """Close the Redis client."""
    global _redis_client
    if _redis_client:
        await _redis_client.close()
        _redis_client = None
        logger.info("Redis client closed")
