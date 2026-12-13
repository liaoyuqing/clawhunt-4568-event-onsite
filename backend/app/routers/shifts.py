import uuid
from datetime import datetime, timezone

from fastapi import APIRouter
from sqlalchemy import select

from ..deps import Actor, DbSession, bad_request, conflict, not_found
from ..models import (
    Event,
    Handover,
    Issue,
    Person,
    Shift,
    ShiftAssignment,
    SwapLog,
    utcnow,
)
from ..schemas import (
    AssignmentCreate,
    HandoverCreate,
    HandoverOut,
    ShiftCreate,
    ShiftOut,
    SwapCreate,
)
from ..serializers import assignment_out, person_name, shift_out

router = APIRouter(tags=["shift"])


def _event(db, event_id: uuid.UUID) -> Event:
    event = db.get(Event, event_id)
    if not event or event.deleted_at:
        raise not_found("event_not_found", "活动不存在")
    return event


def _shift(db, shift_id: uuid.UUID) -> Shift:
    shift = db.get(Shift, shift_id)
    if not shift or shift.deleted_at:
        raise not_found("shift_not_found", "班次不存在")
    return shift


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """半开区间 [start, end)：首尾相接不算重叠，跨夜按 UTC 时间戳比较。"""
    return _aware(a_start) < _aware(b_end) and _aware(b_start) < _aware(a_end)


def _find_conflicts(db, person_id: uuid.UUID, shift: Shift) -> list[dict]:
    rows = db.execute(
        select(ShiftAssignment, Shift)
        .join(Shift, ShiftAssignment.shift_id == Shift.id)
        .where(
            ShiftAssignment.person_id == person_id,
            ShiftAssignment.deleted_at.is_(None),
            Shift.deleted_at.is_(None),
            Shift.id != shift.id,
        )
    ).all()
    return [
        {
            "shift_id": str(item.id),
            "name": item.name,
            "start_at": item.start_at.isoformat(),
            "end_at": item.end_at.isoformat(),
        }
        for _, item in rows
        if _overlaps(shift.start_at, shift.end_at, item.start_at, item.end_at)
    ]


@router.get("/events/{event_id}/shifts")
def list_shifts(event_id: uuid.UUID, db: DbSession):
    _event(db, event_id)
    rows = list(
        db.scalars(
            select(Shift)
            .where(Shift.event_id == event_id, Shift.deleted_at.is_(None))
            .order_by(Shift.start_at, Shift.name)
        )
    )
    items = [shift_out(db, row) for row in rows]
    gaps = [item for item in items if item.missing > 0]
    return {
        "items": items,
        "gaps": [
            {
                "shift_id": str(item.id),
                "name": item.name,
                "required_count": item.required_count,
                "assigned_count": item.assigned_count,
                "missing": item.missing,
            }
            for item in gaps
        ],
    }


@router.post("/events/{event_id}/shifts", status_code=201)
def create_shift(event_id: uuid.UUID, payload: ShiftCreate, db: DbSession, actor: Actor):
    _event(db, event_id)
    if _aware(payload.end_at) <= _aware(payload.start_at):
        raise bad_request("invalid_time_range", "结束时间必须晚于开始时间")
    shift = Shift(
        event_id=event_id,
        created_by=actor,
        name=payload.name,
        role=payload.role,
        duties=payload.duties,
        area_id=payload.area_id,
        session_id=payload.session_id,
        start_at=payload.start_at,
        end_at=payload.end_at,
        required_count=payload.required_count,
    )
    db.add(shift)
    db.commit()
    return shift_out(db, shift)


@router.post("/shifts/{shift_id}/assignments", status_code=201)
def assign_person(shift_id: uuid.UUID, payload: AssignmentCreate, db: DbSession, actor: Actor):
    shift = _shift(db, shift_id)
    if shift.status == "closed":
        raise conflict("shift_closed", "班次已结束，不能再排人")
    person = db.get(Person, payload.person_id)
    if not person or person.deleted_at:
        raise not_found("person_not_found", "人员不存在")
    if person.event_id != shift.event_id:
        raise bad_request("person_event_mismatch", "人员不属于该活动")
    conflicts = _find_conflicts(db, person.id, shift)
    if conflicts:
        raise conflict("shift_overlap", "同一人两个班次时间重叠", conflicts=conflicts)
    assignment = db.scalar(
        select(ShiftAssignment).where(
            ShiftAssignment.shift_id == shift.id,
            ShiftAssignment.person_id == person.id,
            ShiftAssignment.deleted_at.is_(None),
        )
    )
    if assignment:
        assignment.task = payload.task or assignment.task
        assignment.successor_person_id = payload.successor_person_id
    else:
        assignment = ShiftAssignment(
            shift_id=shift.id,
            person_id=person.id,
            task=payload.task,
            successor_person_id=payload.successor_person_id,
            created_by=actor,
        )
        db.add(assignment)
    db.commit()
    return assignment_out(db, assignment)


@router.post("/shifts/{shift_id}/swap", status_code=201)
def swap_shift(shift_id: uuid.UUID, payload: SwapCreate, db: DbSession, actor: Actor):
    shift = _shift(db, shift_id)
    if shift.status == "closed":
        raise conflict("shift_closed", "班次已结束，不能再换班")
    assignment = db.scalar(
        select(ShiftAssignment).where(
            ShiftAssignment.shift_id == shift.id,
            ShiftAssignment.person_id == payload.from_person_id,
            ShiftAssignment.deleted_at.is_(None),
        )
    ) if payload.from_person_id else db.scalar(
        select(ShiftAssignment).where(
            ShiftAssignment.shift_id == shift.id, ShiftAssignment.deleted_at.is_(None)
        )
    )
    if not assignment:
        raise not_found("assignment_not_found", "该班次没有可换的到岗人")
    to_person = db.get(Person, payload.to_person_id)
    if not to_person or to_person.deleted_at:
        raise not_found("person_not_found", "接手人不存在")
    conflicts = _find_conflicts(db, to_person.id, shift)
    if conflicts:
        raise conflict("shift_overlap", "接手人在该时段已有班次", conflicts=conflicts)
    from_person_id = assignment.person_id
    assignment.person_id = to_person.id
    assignment.successor_person_id = None
    log = SwapLog(
        shift_id=shift.id,
        from_person_id=from_person_id,
        to_person_id=to_person.id,
        operated_by=actor,
        note=payload.note,
        created_by=actor,
    )
    db.add(log)
    db.commit()
    return {
        "id": log.id,
        "shift_id": shift.id,
        "from_person_id": log.from_person_id,
        "from_person_name": person_name(db, log.from_person_id),
        "to_person_id": log.to_person_id,
        "to_person_name": person_name(db, to_person.id),
        "operated_by": log.operated_by,
        "at": log.created_at,
    }


@router.get("/shifts/{shift_id}/swaps")
def list_swaps(shift_id: uuid.UUID, db: DbSession):
    _shift(db, shift_id)
    rows = list(
        db.scalars(
            select(SwapLog).where(SwapLog.shift_id == shift_id).order_by(SwapLog.created_at)
        )
    )
    return {
        "items": [
            {
                "id": row.id,
                "from_person_id": row.from_person_id,
                "from_person_name": person_name(db, row.from_person_id),
                "to_person_id": row.to_person_id,
                "to_person_name": person_name(db, row.to_person_id),
                "operated_by": row.operated_by,
                "at": row.created_at,
                "note": row.note,
            }
            for row in rows
        ]
    }


@router.get("/me/shifts")
def my_shifts(db: DbSession, person_id: uuid.UUID, event_id: uuid.UUID | None = None):
    person = db.get(Person, person_id)
    if not person or person.deleted_at:
        raise not_found("person_not_found", "人员不存在")
    stmt = (
        select(ShiftAssignment, Shift)
        .join(Shift, ShiftAssignment.shift_id == Shift.id)
        .where(
            ShiftAssignment.person_id == person_id,
            ShiftAssignment.deleted_at.is_(None),
            Shift.deleted_at.is_(None),
        )
        .order_by(Shift.start_at)
    )
    if event_id:
        stmt = stmt.where(Shift.event_id == event_id)
    rows = db.execute(stmt).all()
    swaps = list(
        db.scalars(
            select(SwapLog).where(SwapLog.from_person_id == person_id).order_by(SwapLog.created_at)
        )
    )
    return {
        "person_id": person_id,
        "person_name": person.name,
        "items": [
            {
                "shift_id": shift.id,
                "shift_name": shift.name,
                "role": shift.role,
                "duties": shift.duties,
                "start_at": shift.start_at,
                "end_at": shift.end_at,
                "task": assignment.task,
                "successor_person_id": assignment.successor_person_id,
                "successor_name": person_name(db, assignment.successor_person_id),
            }
            for assignment, shift in rows
        ],
        "released": [
            {
                "shift_id": row.shift_id,
                "to_person_id": row.to_person_id,
                "to_person_name": person_name(db, row.to_person_id),
                "at": row.created_at,
            }
            for row in swaps
        ],
    }


@router.post("/shifts/{shift_id}/handover", status_code=201)
def handover_shift(shift_id: uuid.UUID, payload: HandoverCreate, db: DbSession, actor: Actor):
    shift = _shift(db, shift_id)
    assigned_ids = list(
        db.scalars(
            select(ShiftAssignment.person_id).where(
                ShiftAssignment.shift_id == shift.id, ShiftAssignment.deleted_at.is_(None)
            )
        )
    )
    stmt = select(Issue).where(
        Issue.event_id == shift.event_id,
        Issue.status != "resolved",
        Issue.deleted_at.is_(None),
    )
    if payload.issue_ids:
        stmt = stmt.where(Issue.id.in_(payload.issue_ids))
    else:
        if not assigned_ids:
            raise bad_request("no_unresolved_issue", "该班次没有未解决事项需要交接")
        stmt = stmt.where(Issue.owner_id.in_(assigned_ids))
    issues = list(db.scalars(stmt))
    if not issues and not payload.issue_ids:
        return {
            "id": None,
            "from_shift_id": shift.id,
            "to_shift_id": payload.to_shift_id,
            "next_owner_id": payload.next_owner_id,
            "next_owner_name": person_name(db, payload.next_owner_id),
            "issue_ids": [],
            "operated_by": actor,
            "note": payload.note,
            "created_at": utcnow(),
        }
    next_owner = payload.next_owner_id
    if not next_owner and payload.to_shift_id:
        next_owner = db.scalar(
            select(ShiftAssignment.person_id).where(
                ShiftAssignment.shift_id == payload.to_shift_id,
                ShiftAssignment.deleted_at.is_(None),
            )
        )
    record = Handover(
        event_id=shift.event_id,
        from_shift_id=shift.id,
        to_shift_id=payload.to_shift_id,
        next_owner_id=next_owner,
        issue_ids=[str(item.id) for item in issues],
        operated_by=actor,
        note=payload.note,
        created_by=actor,
    )
    for issue in issues:
        if next_owner:
            issue.owner_id = next_owner
        issue.status = "handed_over"
        issue.updated_at = utcnow()
    db.add(record)
    db.commit()
    return HandoverOut(
        id=record.id,
        from_shift_id=record.from_shift_id,
        to_shift_id=record.to_shift_id,
        next_owner_id=record.next_owner_id,
        next_owner_name=person_name(db, record.next_owner_id),
        issue_ids=[uuid.UUID(item) for item in record.issue_ids],
        operated_by=record.operated_by,
        note=record.note,
        created_at=record.created_at,
    )


@router.post("/shifts/{shift_id}/close")
def close_shift(shift_id: uuid.UUID, db: DbSession, actor: Actor):
    shift = _shift(db, shift_id)
    assigned_ids = list(
        db.scalars(
            select(ShiftAssignment.person_id).where(
                ShiftAssignment.shift_id == shift.id, ShiftAssignment.deleted_at.is_(None)
            )
        )
    )
    handed = list(
        db.scalars(
            select(Handover).where(Handover.from_shift_id == shift.id)
        )
    )
    handed_ids = {item for record in handed for item in record.issue_ids}
    pending = []
    if assigned_ids:
        issues = list(
            db.scalars(
                select(Issue).where(
                    Issue.event_id == shift.event_id,
                    Issue.status != "resolved",
                    Issue.owner_id.in_(assigned_ids),
                    Issue.deleted_at.is_(None),
                )
            )
        )
        pending = [str(item.id) for item in issues if str(item.id) not in handed_ids]
    if pending:
        raise conflict(
            "handover_required",
            "仍有未解决事项未交接给下一班，不能关闭班次",
            issue_ids=pending,
        )
    shift.status = "closed"
    shift.updated_at = utcnow()
    db.commit()
    return {"shift_id": shift.id, "status": shift.status}


@router.get("/events/{event_id}/handovers")
def list_handovers(event_id: uuid.UUID, db: DbSession):
    _event(db, event_id)
    rows = list(
        db.scalars(
            select(Handover)
            .where(Handover.event_id == event_id)
            .order_by(Handover.created_at)
        )
    )
    return {
        "items": [
            HandoverOut(
                id=row.id,
                from_shift_id=row.from_shift_id,
                to_shift_id=row.to_shift_id,
                next_owner_id=row.next_owner_id,
                next_owner_name=person_name(db, row.next_owner_id),
                issue_ids=[uuid.UUID(item) for item in row.issue_ids],
                operated_by=row.operated_by,
                note=row.note,
                created_at=row.created_at,
            )
            for row in rows
        ]
    }
