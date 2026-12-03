"""Публичный интерфейс модуля members (для обращения из других модулей).

Другие модули импортируют сущности members только отсюда — внутренности
(``models``/``logic``/``repositories``) для них закрыты.
"""

from mdm.modules.members.logic.member import MemberService
from mdm.modules.members.schemas.member import GetMember, GetMemberWithAttrs

__all__ = ["GetMember", "GetMemberWithAttrs", "MemberService"]
