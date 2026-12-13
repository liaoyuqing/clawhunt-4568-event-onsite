"""与其他 EVT 工单的对接点。

默认实现走本单内置桩（本地表），配置了远程地址后可替换为真实调用：
- EVT-05 人员与团队：list_confirmed_people(event_id)
- EVT-01 活动编号：event_exists(event_id)
- EVT-09 鉴权：resolve_actor(header_value)
- EVT-07 宣发任务：notify_draft_decision(payload)
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Person


class PeopleDirectory:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_confirmed(self, event_id) -> list[Person]:
        if get_settings().people_from_evt05:
            return self._from_evt05(event_id)
        return list(
            self.session.scalars(
                select(Person).where(Person.event_id == event_id, Person.deleted_at.is_(None))
            )
        )

    def name_of(self, person_id) -> str | None:
        person = self.session.get(Person, person_id)
        return person.name if person else None

    def _from_evt05(self, event_id):  # pragma: no cover - 真实对接时替换
        raise NotImplementedError("EVT05_BASE_URL 已配置，需接入 EVT-05 的 /people 接口")


def resolve_actor(header_value: str | None) -> str:
    """EVT-09 鉴权组件的桩：读取网关注入的操作者标识。"""
    if get_settings().auth_from_evt09:  # pragma: no cover - 真实对接时替换
        raise NotImplementedError("EVT09_BASE_URL 已配置，需接入 EVT-09 的鉴权中间件")
    return header_value or "system"
