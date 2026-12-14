"""Точка входа backend-приложения: app factory FastAPI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from mdm.api import build_api_router
from mdm.platform.config import get_settings
from mdm.platform.db import dispose_engine
from mdm.platform.redis import dispose_redis
from mdm.shared.common.errors import AlreadyExistsError, InvariantError, NotFoundError


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Управляет жизненным циклом разделяемых ресурсов (БД, Redis)."""

    yield
    await dispose_engine()
    await dispose_redis()


async def _handle_not_found(_request: Request, exc: Exception) -> JSONResponse:
    """Доменная ошибка «не найдено» → HTTP 404."""

    return JSONResponse(status_code=404, content={"detail": str(exc)})


async def _handle_already_exists(_request: Request, exc: Exception) -> JSONResponse:
    """Доменная ошибка «уже существует» → HTTP 409."""

    return JSONResponse(status_code=409, content={"detail": str(exc)})


async def _handle_invariant(_request: Request, exc: Exception) -> JSONResponse:
    """Нарушение доменного инварианта → HTTP 409."""

    return JSONResponse(status_code=409, content={"detail": str(exc)})


def create_app() -> FastAPI:
    """Собирает приложение FastAPI из модулей (app factory)."""

    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        lifespan=lifespan,
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.add_exception_handler(NotFoundError, _handle_not_found)
    app.add_exception_handler(AlreadyExistsError, _handle_already_exists)
    app.add_exception_handler(InvariantError, _handle_invariant)

    app.include_router(build_api_router(settings.api_prefix))
    return app


app = create_app()


def main() -> None:
    """Запуск dev-сервера (console script ``backend``)."""

    import uvicorn

    uvicorn.run("mdm.main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()
