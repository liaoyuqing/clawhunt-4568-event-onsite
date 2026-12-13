import uuid

from fastapi import APIRouter, Query
from sqlalchemy import case, func, select

from ..deps import Actor, DbSession, bad_request, not_found
from ..models import Area, Event, Issue, Person, utcnow
from ..schemas import IssueComplete, IssueCreate
from ..serializers import issue_out, person_name

router = APIRouter(tags=["issue"])


def _event(db, event_id: uuid.UUID) -> Event:
    event = db.get(Event, event_id)
    if not event or event.deleted_at:
        raise not_found("event_not_found", "活动不存在")
    return event


def _issue(db, issue_id: uuid.UUID) -> Issue:
    issue = db.get(Issue, issue_id)
    if not issue or issue.deleted_at:
        raise not_found("issue_not_found", "现场问题不存在")
    return issue


@router.post("/events/{event_id}/issues", status_code=201)
def create_issue(event_id: uuid.UUID, payload: IssueCreate, db: DbSession, actor: Actor):
    _event(db, event_id)
    area_name = payload.area_name
    if payload.area_id and not area_name:
        area = db.get(Area, payload.area_id)
        area_name = area.name if area else None
    if payload.owner_id and not person_name(db, payload.owner_id):
        raise not_found("person_not_found", "负责人不存在")
    issue = Issue(
        event_id=event_id,
        area_id=payload.area_id,
        area_name=area_name,
        session_id=payload.session_id,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        status="open",
        owner_id=payload.owner_id,
        due_at=payload.due_at,
        source="manual",
        created_by=actor,
    )
    db.add(issue)
    db.commit()
    return issue_out(db, issue)


@router.get("/events/{event_id}/issues")
def list_issues(
    event_id: uuid.UUID,
    db: DbSession,
    view: str = Query(default="all"),
    status: str | None = Query(default=None),
    owner_id: uuid.UUID | None = Query(default=None),
):
    _event(db, event_id)
    stmt = select(Issue).where(Issue.event_id == event_id, Issue.deleted_at.is_(None))
    if view == "workbench":
        stmt = stmt.where(Issue.status != "resolved")
    if status:
        stmt = stmt.where(Issue.status == status)
    if owner_id:
        stmt = stmt.where(Issue.owner_id == owner_id)
    severity_order = case((Issue.severity == "urgent", 0), else_=1)
    rows = list(db.scalars(stmt.order_by(severity_order, Issue.created_at)))
    items = [issue_out(db, row) for row in rows]
    pinned = []
    if view == "workbench":
        pinned = [item.model_copy(update={"status": item.status}) for item in items[:5]]
        pinned_ids = {item.id for item in pinned}
        items = [
            item.model_copy(update={"status": item.status})
            for item in items
            if item.id not in pinned_ids
        ]
    counts = {
        "total": len(rows),
        "urgent": sum(1 for row in rows if row.severity == "urgent"),
        "open": sum(1 for row in rows if row.status != "resolved"),
    }
    return {"items": items, "pinned": pinned, "counts": counts}


@router.get("/issues/{issue_id}")
def get_issue(issue_id: uuid.UUID, db: DbSession):
    issue = _issue(db, issue_id)
    return issue_out(db, issue)


@router.post("/issues/{issue_id}/complete")
def complete_issue(issue_id: uuid.UUID, payload: IssueComplete, db: DbSession, actor: Actor):
    issue = _issue(db, issue_id)
    measures = (payload.measures or "").strip()
    confirmed_by = (payload.confirmed_by or "").strip()
    missing = []
    if not measures:
        missing.append("measures")
    if not confirmed_by:
        missing.append("confirmed_by")
    if missing:
        raise bad_request(
            "completion_required",
            "处理完成必须填写处理措施和确认人",
            missing=missing,
        )
    issue.measures = measures
    issue.confirmed_by = confirmed_by
    issue.confirmed_at = utcnow()
    issue.status = "resolved"
    issue.updated_at = utcnow()
    db.commit()
    return issue_out(db, issue)
