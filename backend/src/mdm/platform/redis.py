"""Асинхронный клиент Redis (кэш, сессии, очередь, pub/sub)."""

from redis.asyncio import Redis

from mdm.platform.config import get_settings

_client: Redis | None = None


def get_redis() -> Redis:
    """Ленивая инициализация клиента Redis."""

    global _client
    if _client is None:
        _client = Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _client


async def check_redis() -> None:
    """Проверяет доступность Redis (``PING``); бросает исключение при ошибке."""

    await get_redis().ping()


async def dispose_redis() -> None:
    """Закрывает соединение с Redis (при остановке приложения)."""

    global _client
    if _client is not None:
        await _client.aclose()
    _client = None
