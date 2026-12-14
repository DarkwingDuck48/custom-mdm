"""Проверка регистрации CRUD-эндпоинтов members (без обращения к БД)."""

from mdm.main import app


def test_members_routes_registered() -> None:
    paths = app.openapi()["paths"]

    assert {"get", "post"} <= set(paths["/api/members"])
    assert {"get", "put", "delete"} <= set(paths["/api/members/{member_id}"])
    assert "post" in paths["/api/members/{parent_id}/children"]
