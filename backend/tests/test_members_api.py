"""Проверка регистрации CRUD-эндпоинтов members (без обращения к БД)."""

from mdm.main import app


def test_members_routes_registered() -> None:
    paths = app.openapi()["paths"]

    assert {"get", "post"} <= set(paths["/api/members"])
    assert {"get", "put", "delete"} <= set(paths["/api/members/{member_id}"])
    assert "post" in paths["/api/members/{parent_id}/children"]
    assert {"get", "post"} <= set(paths["/api/members/{element_id}/applications"])
    assert "delete" in paths["/api/members/{element_id}/applications/{app_id}"]
    assert "get" in paths["/api/applications/{app_id}/members"]
    assert "get" in paths["/api/applications/{app_id}/roots"]
