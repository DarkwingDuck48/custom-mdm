"""
Модуль для хранения DML операций с таблицей Hierarchy.
Сессия передается явно, коммит для операции внешний, внутри модуля может быть выполнен только flush
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.models.hierarchy import HierarchyOrm
from mdm.modules.members.schemas.hierarchy import AddChild


async def add_child(session: AsyncSession, child: AddChild) -> HierarchyOrm:
    """Добавление ребенка в иерархию. Предполагается, что все предварительные проверки уже произведены.
    Функция не подразумевает разную логику для primary и shared элементов - все разделение в слое логики"""
    edge = HierarchyOrm(**child.model_dump())

    session.add(edge)
    await session.flush()
    return edge
