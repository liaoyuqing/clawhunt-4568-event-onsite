import uuid

from fastapi import APIRouter
from sqlalchemy import func, select

from ..deps import DbSession, not_found
from ..models import Event, Handover, Issue, Person, Shift
from ..schemas import SummaryOut
from ..serializers import shift_out

router = APIRouter(tags=["summary"])


@router.get("/events/{event_id}/summary", response_model=SummaryOut)
def event_summary(event_id: uuid.UUID, db: DbSession):
    """按 EVT-01 约定给汇总：到岗缺口 + 未解决现场问题数（紧急问题为阻塞项）。"""
    event = db.get(Event, event_id)
    if not event or event.deleted_at:
        raise not_found("event_not_found", "活动不存在")
    shifts = list(
        db.scalars(
            select(Shift).where(Shift.event_id == event_id, Shift.deleted_at.is_(None))
        )
    )
    gaps = []
    for shift in shifts:
        item = shift_out(db, shift)
        if item.missing > 0:
            gaps.append(
                {
                    "shift_id": str(item.id),
                    "name": item.name,
                    "required_count": item.required_count,
                    "assigned_count": item.assigned_count,
                    "missing": item.missing,
                }
            )
    open_issues = list(
        db.scalars(
            select(Issue).where(
                Issue.event_id == event_id,
                Issue.status != "resolved",
                Issue.deleted_at.is_(None),
            )
        )
    )
    urgent = [item for item in open_issues if item.severity == "urgent"]
    pending_handovers = int(
        db.scalar(
            select(func.count(Handover.id)).where(
                Handover.event_id == event_id, Handover.created_at.is_not(None)
            )
        )
        or 0
    )
    return SummaryOut(
        event_id=event_id,
        shifts_total=len(shifts),
        gaps=gaps,
        unresolved_issues=len(open_issues),
        urgent_unresolved=len(urgent),
        blockers=[
            {
                "issue_id": str(item.id),
                "title": item.title,
                "owner": str(item.owner_id) if item.owner_id else None,
                "owner_name": (db.get(Person, item.owner_id).name if item.owner_id else None),
                "area": item.area_name,
            }
            for item in urgent
        ],
        pending_handovers=pending_handovers,
    )
