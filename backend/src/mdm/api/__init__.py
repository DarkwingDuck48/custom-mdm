"""Сборка роутеров FastAPI (api → application → domain)."""

from fastapi import APIRouter

from mdm.api.health import router as health_router
from mdm.modules.members.api import applications_router
from mdm.modules.members.api import router as members_router


def build_api_router(prefix: str = "/api") -> APIRouter:
    """Собирает корневой роутер API из роутеров модулей."""

    router = APIRouter(prefix=prefix)
    router.include_router(health_router)
    router.include_router(members_router)
    router.include_router(applications_router)
    return router
