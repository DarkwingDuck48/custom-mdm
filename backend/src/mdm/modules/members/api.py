"""HTTP API модуля members: CRUD-эндпоинты для элементов и иерархии."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.logic.hierarchy import HierarchyService
from mdm.modules.members.logic.member import MemberService
from mdm.modules.members.logic.membership import MembershipService
from mdm.modules.members.schemas.edge import Edge
from mdm.modules.members.schemas.hierarchy import AddChild, AddChildRequest, GetChild
from mdm.modules.members.schemas.member import CreateMember, GetMember, UpdateMember
from mdm.modules.members.schemas.membership import AddMembership, Membership
from mdm.platform.db import get_session

router = APIRouter(prefix="/members", tags=["members"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


@router.get("", response_model=list[GetMember])
async def list_members(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[GetMember]:
    """Список элементов (пагинация ``limit``/``offset``)."""

    return await MemberService.get_all(session, limit=limit, offset=offset)


@router.get("/{member_id}", response_model=GetMember)
async def get_member(member_id: int, session: SessionDep) -> GetMember:
    """Элемент по идентификатору."""

    return await MemberService.get(session, member_id)


@router.post("", response_model=GetMember, status_code=status.HTTP_201_CREATED)
async def create_member(data: CreateMember, session: SessionDep) -> GetMember:
    """Создание элемента."""

    return await MemberService.create(session, data)


@router.put("/{member_id}", response_model=GetMember)
async def update_member(
    member_id: int, data: UpdateMember, session: SessionDep
) -> GetMember:
    """Обновление элемента (меняются только переданные поля)."""

    return await MemberService.update(session, member_id, data)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_member(member_id: int, session: SessionDep) -> None:
    """Удаление элемента."""

    await MemberService.delete(session, member_id)


@router.post(
    "/{parent_id}/children",
    response_model=GetChild,
    status_code=status.HTTP_201_CREATED,
)
async def add_child(
    parent_id: int, data: AddChildRequest, session: SessionDep
) -> GetChild:
    """Добавить элемент ``data.element_id`` ребёнком под родителя ``parent_id``.

    ``grandparent_id`` — вхождение родителя в дереве (``grandparent → parent``):
    по нему проверяется, что родитель не shared-вхождение (FR-2.4). Для корня
    (нет входящего ребра) не передаётся.
    """

    parent_edge = (
        Edge(parent_id=data.grandparent_id, element_id=parent_id)
        if data.grandparent_id is not None
        else None
    )
    child = AddChild(
        parent_id=parent_id,
        element_id=data.element_id,
        app_id=data.app_id,
        agg_weight=data.agg_weight,
        is_primary=data.is_primary,
    )
    return await HierarchyService.add_child(session, parent_edge, child)


# --- Членство элемента в приложении (share/unshare) ---


@router.post(
    "/{element_id}/applications",
    response_model=Membership,
    status_code=status.HTTP_201_CREATED,
)
async def share_member(
    element_id: int, data: AddMembership, session: SessionDep
) -> Membership:
    """Включить элемент ``element_id`` в приложение ``data.app_id``."""

    return await MembershipService.add_membership(
        session, Membership(app_id=data.app_id, element_id=element_id)
    )


@router.delete(
    "/{element_id}/applications/{app_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def unshare_member(element_id: int, app_id: int, session: SessionDep) -> None:
    """Убрать элемент ``element_id`` из приложения ``app_id`` (если он там был)."""

    await MembershipService.delete_membership(
        session, Membership(app_id=app_id, element_id=element_id)
    )


@router.get("/{element_id}/applications", response_model=list[Membership])
async def get_member_applications(
    element_id: int, session: SessionDep
) -> list[Membership]:
    """Приложения, в которые включён элемент."""

    return await MembershipService.get_member_applications(session, element_id)


# --- App-центричные выборки (отдельный роутер) ---

applications_router = APIRouter(prefix="/applications", tags=["applications"])


@applications_router.get("/{app_id}/members", response_model=list[GetMember])
async def get_application_members(app_id: int, session: SessionDep) -> list[GetMember]:
    """Элементы, включённые в приложение (развёрнутые, порядок по ``code``)."""

    return await MembershipService.get_application_members(session, app_id)


@applications_router.get("/{app_id}/roots", response_model=list[GetMember])
async def get_application_roots(app_id: int, session: SessionDep) -> list[GetMember]:
    """Корни дерева приложения — элементы без родителя (в т.ч. без детей)."""

    return await HierarchyService.get_roots(session, app_id)
