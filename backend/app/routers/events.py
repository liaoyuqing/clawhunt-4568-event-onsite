"""活动的只读目录：给前端选择活动、人员、区域，避免页面写死演示 ID。"""

import uuid

from fastapi import APIRouter
from sqlalchemy import select

from ..deps import DbSession, not_found
from ..models import Area, Event, Person
from ..schemas import AreaOut, EventOut, PersonOut

router = APIRouter(tags=["event"])


@router.get("/events")
def list_events(db: DbSession):
    rows = list(
        db.scalars(select(Event).where(Event.deleted_at.is_(None)).order_by(Event.created_at))
    )
    return {"items": [EventOut.model_validate(row) for row in rows]}


@router.get("/events/{event_id}")
def get_event(event_id: uuid.UUID, db: DbSession):
    event = db.get(Event, event_id)
    if not event or event.deleted_at:
        raise not_found("event_not_found", "活动不存在")
    return EventOut.model_validate(event)


@router.get("/events/{event_id}/people")
def list_people(event_id: uuid.UUID, db: DbSession):
    rows = list(
        db.scalars(
            select(Person)
            .where(Person.event_id == event_id, Person.deleted_at.is_(None))
            .order_by(Person.created_at)
        )
    )
    return {"items": [PersonOut.model_validate(row) for row in rows]}


@router.get("/events/{event_id}/areas")
def list_areas(event_id: uuid.UUID, db: DbSession):
    rows = list(
        db.scalars(
            select(Area)
            .where(Area.event_id == event_id, Area.deleted_at.is_(None))
            .order_by(Area.name)
        )
    )
    return {"items": [AreaOut.model_validate(row) for row in rows]}
