import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (
    Area,
    Asset,
    AssetVersion,
    Issue,
    Person,
    Session as EventSession,
    Shift,
    ShiftAssignment,
)
from .schemas import (
    AssignmentOut,
    AssetOut,
    AssetVersionOut,
    IssueOut,
    MaterialOut,
    ShiftOut,
)

PROVIDER_LABELS = {
    "organizer_stock": "主办方备货",
    "partner": "合作方提供",
    "contestant_self": "选手自备",
    None: "未分类",
}


def person_name(session: Session, person_id: uuid.UUID | None) -> str | None:
    if not person_id:
        return None
    person = session.get(Person, person_id)
    return person.name if person else None


def area_name(session: Session, area_id: uuid.UUID | None) -> str | None:
    if not area_id:
        return None
    area = session.get(Area, area_id)
    return area.name if area else None


def version_out(version: AssetVersion | None) -> AssetVersionOut | None:
    if not version:
        return None
    return AssetVersionOut.model_validate(version)


def material_out(session: Session, material) -> MaterialOut:
    return MaterialOut(
        id=material.id,
        name=material.name,
        quantity=material.quantity,
        purpose=material.purpose,
        provider_type=material.provider_type,
        provider_label=PROVIDER_LABELS.get(material.provider_type, material.provider_type),
        keeper_id=material.keeper_id,
        keeper_name=person_name(session, material.keeper_id),
        arrival_at=material.arrival_at,
        location=material.location,
        area_id=material.area_id,
        status=material.status,
        is_device=material.is_device,
    )


def assignment_out(session: Session, assignment: ShiftAssignment) -> AssignmentOut:
    return AssignmentOut(
        id=assignment.id,
        person_id=assignment.person_id,
        person_name=person_name(session, assignment.person_id) or "",
        task=assignment.task,
        successor_person_id=assignment.successor_person_id,
        successor_name=person_name(session, assignment.successor_person_id),
    )


def shift_out(session: Session, shift: Shift) -> ShiftOut:
    assignments = list(
        session.scalars(
            select(ShiftAssignment).where(
                ShiftAssignment.shift_id == shift.id,
                ShiftAssignment.deleted_at.is_(None),
            )
        )
    )
    assigned = len(assignments)
    return ShiftOut(
        id=shift.id,
        name=shift.name,
        role=shift.role,
        duties=shift.duties,
        area_id=shift.area_id,
        area_name=area_name(session, shift.area_id),
        session_id=shift.session_id,
        session_name=(session.get(EventSession, shift.session_id).name if shift.session_id else None),
        start_at=shift.start_at,
        end_at=shift.end_at,
        required_count=shift.required_count,
        assigned_count=assigned,
        missing=max(shift.required_count - assigned, 0),
        status=shift.status,
        assignments=[assignment_out(session, item) for item in assignments],
    )


def issue_out(session: Session, issue: Issue) -> IssueOut:
    return IssueOut(
        id=issue.id,
        title=issue.title,
        description=issue.description,
        area_id=issue.area_id,
        area_name=issue.area_name or area_name(session, issue.area_id),
        session_id=issue.session_id,
        severity=issue.severity,
        status=issue.status,
        owner_id=issue.owner_id,
        owner_name=person_name(session, issue.owner_id),
        due_at=issue.due_at,
        measures=issue.measures,
        confirmed_by=issue.confirmed_by,
        confirmed_at=issue.confirmed_at,
        source=issue.source,
        created_at=issue.created_at,
    )


def asset_out(session: Session, asset: Asset) -> AssetOut:
    versions = list(
        session.scalars(
            select(AssetVersion)
            .where(AssetVersion.asset_id == asset.id, AssetVersion.deleted_at.is_(None))
            .order_by(AssetVersion.version_no)
        )
    )
    return AssetOut(
        id=asset.id,
        event_id=asset.event_id,
        name=asset.name,
        kind=asset.kind,
        audience=asset.audience,
        language=asset.language,
        channel=asset.channel,
        org_id=asset.org_id,
        org_name=None,
        session_id=asset.session_id,
        benefit_id=asset.benefit_id,
        current_version=version_out(versions[-1]) if versions else None,
        versions=[version_out(item) for item in versions],
    )


def count_open_issues(session: Session, event_id: uuid.UUID) -> int:
    return int(
        session.scalar(
            select(func.count(Issue.id)).where(
                Issue.event_id == event_id,
                Issue.status != "resolved",
                Issue.deleted_at.is_(None),
            )
        )
        or 0
    )