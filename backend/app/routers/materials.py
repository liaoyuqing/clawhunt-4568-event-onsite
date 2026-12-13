import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..deps import Actor, DbSession, conflict, not_found
from ..models import CustodyLog, DeviceCheck, Event, Issue, Material, utcnow
from ..schemas import (
    CustodyCreate,
    CustodyOut,
    DeviceCheckCreate,
    DeviceCheckOut,
    MaterialCreate,
    MaterialOut,
    MaterialPatch,
)
from ..serializers import material_out, person_name

router = APIRouter(tags=["material"])


def _event(db, event_id: uuid.UUID) -> Event:
    event = db.get(Event, event_id)
    if not event or event.deleted_at:
        raise not_found("event_not_found", "活动不存在")
    return event


def _material(db, material_id: uuid.UUID) -> Material:
    material = db.get(Material, material_id)
    if not material or material.deleted_at:
        raise not_found("material_not_found", "物料不存在")
    return material


@router.get("/events/{event_id}/materials")
def list_materials(
    event_id: uuid.UUID,
    db: DbSession,
    view: Literal["purchase", "setup", "all"] = Query(default="all"),
):
    """采购清单只含主办方备货；布展核对表含全部物料（同一份数据两个视图）。"""
    _event(db, event_id)
    stmt = select(Material).where(
        Material.event_id == event_id, Material.deleted_at.is_(None)
    )
    if view == "purchase":
        stmt = stmt.where(Material.provider_type == "organizer_stock")
    rows = list(db.scalars(stmt.order_by(Material.created_at, Material.name)))
    warnings = [
        {"material_id": str(item.id), "code": "provider_missing", "name": item.name}
        for item in rows
        if item.provider_type not in {"organizer_stock", "partner", "contestant_self"}
    ]
    if view == "purchase":
        # 未分类的历史数据不进采购清单，只在布展核对表提示
        warnings = []
    return {
        "view": view,
        "count": len(rows),
        "items": [material_out(db, item) for item in rows],
        "warnings": warnings,
    }


@router.post("/events/{event_id}/materials", status_code=201)
def create_material(event_id: uuid.UUID, payload: MaterialCreate, db: DbSession, actor: Actor):
    _event(db, event_id)
    material = Material(
        event_id=event_id,
        created_by=actor,
        name=payload.name,
        quantity=payload.quantity,
        purpose=payload.purpose,
        provider_type=payload.provider_type,
        keeper_id=payload.keeper_id,
        arrival_at=payload.arrival_at,
        location=payload.location,
        area_id=payload.area_id,
        is_device=payload.is_device,
    )
    db.add(material)
    db.commit()
    return material_out(db, material)


@router.patch("/materials/{material_id}")
def patch_material(material_id: uuid.UUID, payload: MaterialPatch, db: DbSession, actor: Actor):
    material = _material(db, material_id)
    data = payload.model_dump(exclude_unset=True)
    if "keeper_id" in data and data["keeper_id"] != material.keeper_id:
        # 保管人只能走交接接口，避免无留痕的改写
        raise conflict("use_custody_api", "变更保管人请调用 /materials/{id}/custody 以留下交接记录")
    for key, value in data.items():
        setattr(material, key, value)
    material.updated_at = utcnow()
    material.created_by = material.created_by or actor
    db.commit()
    return material_out(db, material)


@router.post("/materials/{material_id}/custody", status_code=201)
def change_custody(material_id: uuid.UUID, payload: CustodyCreate, db: DbSession, actor: Actor):
    material = _material(db, material_id)
    if not person_name(db, payload.keeper_to_id):
        raise not_found("person_not_found", "新保管人不存在")
    log = CustodyLog(
        material_id=material.id,
        keeper_from_id=material.keeper_id,
        keeper_to_id=payload.keeper_to_id,
        operated_by=actor,
        note=payload.note,
        created_by=actor,
    )
    material.keeper_id = payload.keeper_to_id
    material.updated_at = utcnow()
    db.add(log)
    db.commit()
    return CustodyOut(
        id=log.id,
        material_id=log.material_id,
        keeper_from_id=log.keeper_from_id,
        keeper_from_name=person_name(db, log.keeper_from_id),
        keeper_to_id=log.keeper_to_id,
        keeper_to_name=person_name(db, log.keeper_to_id),
        operated_by=log.operated_by,
        note=log.note,
        at=log.created_at,
    )


@router.get("/materials/{material_id}/custody")
def list_custody(material_id: uuid.UUID, db: DbSession):
    material = _material(db, material_id)
    logs = list(
        db.scalars(
            select(CustodyLog)
            .where(CustodyLog.material_id == material.id)
            .order_by(CustodyLog.created_at)
        )
    )
    return {
        "material_id": material.id,
        "current_keeper_id": material.keeper_id,
        "items": [
            CustodyOut(
                id=log.id,
                material_id=log.material_id,
                keeper_from_id=log.keeper_from_id,
                keeper_from_name=person_name(db, log.keeper_from_id),
                keeper_to_id=log.keeper_to_id,
                keeper_to_name=person_name(db, log.keeper_to_id),
                operated_by=log.operated_by,
                note=log.note,
                at=log.created_at,
            )
            for log in logs
        ],
    }


@router.post("/events/{event_id}/device-checks", status_code=201)
def create_device_check(event_id: uuid.UUID, payload: DeviceCheckCreate, db: DbSession, actor: Actor):
    _event(db, event_id)
    material = _material(db, payload.material_id)
    if material.event_id != event_id:
        raise not_found("material_not_found", "物料不属于该活动")
    if material.deleted_at:
        raise not_found("material_not_found", "物料不存在")

    existing = db.scalar(
        select(DeviceCheck).where(
            DeviceCheck.material_id == material.id,
            DeviceCheck.event_id == event_id,
            DeviceCheck.round == payload.round,
        )
    )
    if existing:
        return _device_out(db, existing)

    check = DeviceCheck(
        event_id=event_id,
        material_id=material.id,
        round=payload.round,
        result=payload.result,
        note=payload.note,
        checked_by=actor,
        created_by=actor,
    )
    issue = None
    if payload.result in {"missing", "abnormal"}:
        issue = Issue(
            event_id=event_id,
            area_id=material.area_id,
            area_name=material.location or "未标注位置",
            title=f"{material.name} 试播{'缺件' if payload.result == 'missing' else '异常'}",
            description=payload.note or "设备试播勾选为" + ("缺件" if payload.result == "missing" else "异常"),
            severity="normal",
            status="open",
            owner_id=material.keeper_id,
            source="device_check",
            source_ref=f"device:{material.id}:{payload.round}",
            created_by=actor,
        )
        db.add(issue)
        db.flush()
        check.issue_id = issue.id
    db.add(check)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(DeviceCheck).where(
                DeviceCheck.material_id == material.id,
                DeviceCheck.event_id == event_id,
                DeviceCheck.round == payload.round,
            )
        )
        if not existing:
            raise
        return _device_out(db, existing)
    return _device_out(db, check)


def _device_out(db, check: DeviceCheck) -> DeviceCheckOut:
    material = db.get(Material, check.material_id)
    return DeviceCheckOut(
        id=check.id,
        material_id=check.material_id,
        material_name=material.name if material else "",
        round=check.round,
        result=check.result,
        note=check.note,
        issue_id=check.issue_id,
        checked_by=check.checked_by,
        created_at=check.created_at,
    )


@router.get("/events/{event_id}/device-checks")
def list_device_checks(event_id: uuid.UUID, db: DbSession):
    _event(db, event_id)
    rows = list(
        db.scalars(
            select(DeviceCheck)
            .where(DeviceCheck.event_id == event_id)
            .order_by(DeviceCheck.created_at)
        )
    )
    return {"items": [_device_out(db, row) for row in rows]}


@router.get("/devices/{event_id}")
def device_candidates(event_id: uuid.UUID, db: DbSession):
    """试播勾选页：需要试播的设备与最近一次结果。"""
    _event(db, event_id)
    materials = list(
        db.scalars(
            select(Material)
            .where(
                Material.event_id == event_id,
                Material.deleted_at.is_(None),
                Material.is_device.is_(True),
            )
            .order_by(Material.name)
        )
    )
    checks = list(
        db.scalars(
            select(DeviceCheck)
            .where(DeviceCheck.event_id == event_id)
            .order_by(DeviceCheck.created_at.desc())
        )
    )
    latest: dict = {}
    for check in checks:
        latest.setdefault(check.material_id, check)
    return {
        "items": [
            {
                "material_id": item.id,
                "name": item.name,
                "location": item.location,
                "keeper_id": item.keeper_id,
                "keeper_name": person_name(db, item.keeper_id),
                "last_result": latest[item.id].result if item.id in latest else None,
                "last_issue_id": latest[item.id].issue_id if item.id in latest else None,
            }
            for item in materials
        ]
    }