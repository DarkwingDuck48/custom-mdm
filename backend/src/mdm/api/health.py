"""Health-check эндпоинты (liveness/readiness)."""

from collections.abc import Awaitable, Callable

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from mdm.platform.db import check_database
from mdm.platform.redis import check_redis

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness: процесс жив (без проверки внешних зависимостей)."""

    return {"status": "ok"}


@router.get("/health/ready")
async def readiness() -> JSONResponse:
    """Readiness: проверяет доступность БД и Redis; 503 при деградации."""

    checks: dict[str, str] = {}
    healthy = True

    dependencies: tuple[tuple[str, Callable[[], Awaitable[None]]], ...] = (
        ("database", check_database),
        ("redis", check_redis),
    )

    for name, check in dependencies:
        try:
            await check()
        except Exception as exc:  # noqa: BLE001 - health должен вернуть причину
            healthy = False
            checks[name] = f"error: {exc!s}"
        else:
            checks[name] = "ok"

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "ok" if healthy else "degraded", "checks": checks},
    )
