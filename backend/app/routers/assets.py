import base64
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Query, Response
from sqlalchemy import func, select

from ..deps import Actor, DbSession, bad_request, conflict, not_found
from ..models import (
    Asset,
    AssetReference,
    AssetVersion,
    Benefit,
    Event,
    ImpactItem,
    Org,
    OutboxEvent,
    utcnow,
)
from ..ports import resolve_actor
from ..schemas import (
    AssetCreate,
    AssetOut,
    AssetPatch,
    AssetVersionOut,
    BenefitDelivery,
    BenefitOut,
    ImpactDecision,
    ImpactItemOut,
    ImpactListOut,
    ReferenceCreate,
    ReferenceOut,
    VersionCreate,
    VersionReview,
)
from ..serializers import asset_out, version_out
from ..store import get_store

router = APIRouter(tags=["asset"])


def _event(db, event_id: uuid.UUID) -> Event:
    event = db.get(Event, event_id)
    if not event or event.deleted_at:
        raise not_found("event_not_found", "活动不存在")
    return event


def _asset(db, asset_id: uuid.UUID) -> Asset:
    asset = db.get(Asset, asset_id)
    if not asset or asset.deleted_at:
        raise not_found("asset_not_found", "素材不存在")
    return asset


def _version(db, version_id: uuid.UUID) -> AssetVersion:
    version = db.get(AssetVersion, version_id)
    if not version or version.deleted_at:
        raise not_found("asset_version_not_found", "素材版本不存在")
    return version


def _current_version(db, asset_id: uuid.UUID) -> AssetVersion | None:
    published = db.scalar(
        select(AssetVersion)
        .where(
            AssetVersion.asset_id == asset_id,
            AssetVersion.published_at.is_not(None),
            AssetVersion.deleted_at.is_(None),
        )
        .order_by(AssetVersion.version_no.desc())
    )
    if published:
        return published
    return db.scalar(
        select(AssetVersion)
        .where(AssetVersion.asset_id == asset_id, AssetVersion.deleted_at.is_(None))
        .order_by(AssetVersion.version_no.desc())
    )


@router.post("/events/{event_id}/assets", status_code=201)
def create_asset(event_id: uuid.UUID, payload: AssetCreate, db: DbSession, actor: Actor):
    _event(db, event_id)
    asset = Asset(
        event_id=event_id,
        created_by=actor,
        name=payload.name,
        kind=payload.kind,
        audience=payload.audience,
        language=payload.language,
        channel=payload.channel,
        org_id=payload.org_id,
        session_id=payload.session_id,
        benefit_id=payload.benefit_id,
    )
    db.add(asset)
    db.commit()
    return asset_out(db, asset)


@router.get("/events/{event_id}/assets")
def list_assets(event_id: uuid.UUID, db: DbSession):
    _event(db, event_id)
    rows = list(
        db.scalars(
            select(Asset)
            .where(Asset.event_id == event_id, Asset.deleted_at.is_(None))
            .order_by(Asset.created_at)
        )
    )
    return {"items": [asset_out(db, row) for row in rows]}


@router.get("/assets/versions")
def usable_versions(
    db: DbSession,
    event_id: uuid.UUID | None = Query(default=None),
    usable_for: str = Query(default="benefit"),
    kind: str | None = Query(default=None),
):
    if usable_for != "benefit":
        raise bad_request("unsupported_usage", "目前只支持 usable_for=benefit")
    stmt = (
        select(AssetVersion, Asset)
        .join(Asset, AssetVersion.asset_id == Asset.id)
        .where(
            AssetVersion.status == "approved",
            AssetVersion.deleted_at.is_(None),
            Asset.deleted_at.is_(None),
        )
        .order_by(AssetVersion.created_at)
    )
    if event_id:
        stmt = stmt.where(Asset.event_id == event_id)
    if kind:
        stmt = stmt.where(Asset.kind == kind)
    rows = db.execute(stmt).all()
    return {
        "usable_for": usable_for,
        "items": [
            {
                **AssetVersionOut.model_validate(version).model_dump(mode="json"),
                "asset_name": asset.name,
                "asset_kind": asset.kind,
            }
            for version, asset in rows
        ],
    }




@router.get("/assets/{asset_id}")
def get_asset(asset_id: uuid.UUID, db: DbSession):
    return asset_out(db, _asset(db, asset_id))


@router.patch("/assets/{asset_id}")
def patch_asset(asset_id: uuid.UUID, payload: AssetPatch, db: DbSession, actor: Actor):
    asset = _asset(db, asset_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(asset, key, value)
    asset.updated_at = utcnow()
    db.commit()
    return asset_out(db, asset)


@router.post("/assets/{asset_id}/versions", status_code=201)
def create_version(asset_id: uuid.UUID, payload: VersionCreate, db: DbSession, actor: Actor):
    asset = _asset(db, asset_id)
    if payload.file_bytes_b64:
        try:
            data = base64.b64decode(payload.file_bytes_b64, validate=True)
        except Exception as exc:  # noqa: BLE001
            raise bad_request("invalid_file_bytes", "文件内容不是合法的 base64") from exc
    elif payload.content_text is not None:
        data = payload.content_text.encode("utf-8")
    else:
        raise bad_request("empty_version", "新版本必须包含文件内容或文本内容")
    filename = payload.filename or f"{asset.kind}.txt"
    path, digest = get_store().save(data, filename)
    last_no = db.scalar(
        select(func.max(AssetVersion.version_no)).where(AssetVersion.asset_id == asset.id)
    )
    version = AssetVersion(
        asset_id=asset.id,
        version_no=(last_no or 0) + 1,
        status="draft",
        file_path=path,
        sha256=digest,
        content_text=payload.content_text,
        created_by=actor,
    )
    db.add(version)
    db.commit()
    return version_out(version)


@router.post("/assets/{asset_id}/publish")
def publish_version(asset_id: uuid.UUID, version_id: uuid.UUID, db: DbSession, actor: Actor):
    asset = _asset(db, asset_id)
    version = _version(db, version_id)
    if version.asset_id != asset.id:
        raise bad_request("version_asset_mismatch", "版本不属于该素材")
    if version.status != "approved":
        raise bad_request("asset_not_approved", "只有审核通过的版本才能发布")
    version.published_at = utcnow()
    version.updated_at = utcnow()
    refs = list(
        db.scalars(
            select(AssetReference).where(
                AssetReference.asset_id == asset.id,
                AssetReference.asset_version_id != version.id,
                AssetReference.deleted_at.is_(None),
            )
        )
    )
    created = 0
    for ref in refs:
        exists = db.scalar(
            select(ImpactItem).where(
                ImpactItem.reference_id == ref.id,
                ImpactItem.current_version_id == version.id,
            )
        )
        if exists:
            continue
        db.add(
            ImpactItem(
                event_id=asset.event_id,
                asset_id=asset.id,
                reference_id=ref.id,
                referenced_version_id=ref.asset_version_id,
                current_version_id=version.id,
            )
        )
        created += 1
    db.commit()
    return {
        "asset_id": asset.id,
        "version_id": version.id,
        "version_no": version.version_no,
        "impact_created": created,
        "impact_url": f"/assets/{asset.id}/impact",
    }


@router.post("/assets/{asset_id}/references", status_code=201)
def create_reference(asset_id: uuid.UUID, payload: ReferenceCreate, db: DbSession, actor: Actor):
    asset = _asset(db, asset_id)
    version = _version(db, payload.asset_version_id)
    if version.asset_id != asset.id:
        raise bad_request("version_asset_mismatch", "版本不属于该素材")
    ref = db.scalar(
        select(AssetReference).where(
            AssetReference.asset_id == asset.id,
            AssetReference.asset_version_id == version.id,
            AssetReference.ref_type == payload.ref_type,
            AssetReference.ref_id == payload.ref_id,
        )
    )
    if ref is None:
        ref = AssetReference(
            event_id=asset.event_id,
            asset_id=asset.id,
            asset_version_id=version.id,
            ref_type=payload.ref_type,
            ref_id=payload.ref_id,
            ref_name=payload.ref_name,
            published=payload.published,
            created_by=actor,
        )
        db.add(ref)
        db.commit()
    return ReferenceOut(
        id=ref.id,
        asset_id=ref.asset_id,
        asset_version_id=ref.asset_version_id,
        ref_type=ref.ref_type,
        ref_id=ref.ref_id,
        ref_name=ref.ref_name,
        published=ref.published,
    )


@router.get("/assets/{asset_id}/impact", response_model=ImpactListOut)
def impact_list(asset_id: uuid.UUID, db: DbSession):
    asset = _asset(db, asset_id)
    current = _current_version(db, asset.id)
    if current is None:
        return ImpactListOut(
            asset_id=asset.id, current_version_id=None, current_version_no=None, status="empty",
            open_count=0, items=[],
        )
    rows = list(
        db.scalars(
            select(ImpactItem)
            .where(
                ImpactItem.asset_id == asset.id,
                ImpactItem.current_version_id == current.id,
                ImpactItem.deleted_at.is_(None),
            )
            .order_by(ImpactItem.created_at)
        )
    )
    items = []
    for row in rows:
        ref = db.get(AssetReference, row.reference_id)
        old = db.get(AssetVersion, row.referenced_version_id)
        if not ref or not old:
            continue
        items.append(
            ImpactItemOut(
                id=row.id,
                reference_id=ref.id,
                ref_type=ref.ref_type,
                ref_id=ref.ref_id,
                ref_name=ref.ref_name,
                referenced_version_no=old.version_no,
                current_version_no=current.version_no,
                decision=row.decision,
                decided_by=row.decided_by,
                decided_at=row.decided_at,
            )
        )
    open_count = sum(1 for item in items if item.decision is None)
    status = "closed" if items and open_count == 0 else ("open" if items else "empty")
    return ImpactListOut(
        asset_id=asset.id,
        current_version_id=current.id,
        current_version_no=current.version_no,
        status=status,
        open_count=open_count,
        items=items,
    )


@router.patch("/impact-items/{item_id}")
def decide_impact(item_id: uuid.UUID, payload: ImpactDecision, db: DbSession, actor: Actor):
    item = db.get(ImpactItem, item_id)
    if not item or item.deleted_at:
        raise not_found("impact_item_not_found", "影响清单条目不存在")
    if item.decision:
        raise conflict("already_decided", "该条目已经有处置结果")
    item.decision = payload.decision
    item.decided_by = actor
    item.decided_at = utcnow()
    item.updated_at = utcnow()
    ref = db.get(AssetReference, item.reference_id)
    if ref and ref.ref_type == "draft":
        db.add(
            OutboxEvent(
                topic="evt07.draft_impact_decided",
                payload={
                    "asset_id": str(item.asset_id),
                    "reference_id": str(ref.id),
                    "draft_ref_id": ref.ref_id,
                    "decision": payload.decision,
                },
                created_by=actor,
            )
        )
    db.commit()
    current = _current_version(db, item.asset_id)
    remaining = db.scalar(
        select(func.count(ImpactItem.id)).where(
            ImpactItem.asset_id == item.asset_id,
            ImpactItem.current_version_id == item.current_version_id,
            ImpactItem.decision.is_(None),
        )
    )
    return {
        "id": item.id,
        "decision": item.decision,
        "decided_by": item.decided_by,
        "decided_at": item.decided_at,
        "current_version_no": current.version_no if current else None,
        "open_count": int(remaining or 0),
        "status": "closed" if int(remaining or 0) == 0 else "open",
    }


@router.post("/asset-versions/{version_id}/review")
def review_version(version_id: uuid.UUID, payload: VersionReview, db: DbSession, actor: Actor):
    version = _version(db, version_id)
    version.status = payload.status
    version.reviewed_by = actor
    version.reviewed_at = utcnow()
    version.updated_at = utcnow()
    db.commit()
    return version_out(version)


@router.get("/assets/{asset_id}/versions/{version_no}")
def get_version(asset_id: uuid.UUID, version_no: int, db: DbSession):
    asset = _asset(db, asset_id)
    version = db.scalar(
        select(AssetVersion).where(
            AssetVersion.asset_id == asset.id,
            AssetVersion.version_no == version_no,
            AssetVersion.deleted_at.is_(None),
        )
    )
    if not version:
        raise not_found("asset_version_not_found", "素材版本不存在")
    return version_out(version)


@router.get("/assets/{asset_id}/versions/{version_no}/file")
def get_version_file(asset_id: uuid.UUID, version_no: int, db: DbSession):
    asset = _asset(db, asset_id)
    version = db.scalar(
        select(AssetVersion).where(
            AssetVersion.asset_id == asset.id,
            AssetVersion.version_no == version_no,
            AssetVersion.deleted_at.is_(None),
        )
    )
    if not version:
        raise not_found("asset_version_not_found", "素材版本不存在")
    data = get_store().read(version.file_path)
    return Response(
        content=data,
        media_type="application/octet-stream",
        headers={"X-Content-Sha256": version.sha256, "X-Version-No": str(version.version_no)},
    )


@router.get("/benefits/{benefit_id}", response_model=BenefitOut)
def get_benefit(benefit_id: uuid.UUID, db: DbSession):
    benefit = db.get(Benefit, benefit_id)
    if not benefit or benefit.deleted_at:
        raise not_found("benefit_not_found", "权益不存在")
    version = db.get(AssetVersion, benefit.delivery_asset_version_id) if benefit.delivery_asset_version_id else None
    return BenefitOut(
        id=benefit.id,
        name=benefit.name,
        cooperation_id=benefit.cooperation_id,
        delivery_asset_version_id=benefit.delivery_asset_version_id,
        delivery_asset_version_no=version.version_no if version else None,
    )


@router.post("/benefits/{benefit_id}/delivery-asset", response_model=BenefitOut)
def set_delivery_asset(benefit_id: uuid.UUID, payload: BenefitDelivery, db: DbSession, actor: Actor):
    benefit = db.get(Benefit, benefit_id)
    if not benefit or benefit.deleted_at:
        raise not_found("benefit_not_found", "权益不存在")
    version = db.get(AssetVersion, payload.asset_version_id)
    if not version or version.deleted_at:
        raise not_found("asset_version_not_found", "素材版本不存在")
    asset = db.get(Asset, version.asset_id)
    if not asset or asset.event_id != benefit.event_id:
        raise bad_request("asset_event_mismatch", "素材与权益不属于同一活动")
    if version.status != "approved":
        raise bad_request(
            "asset_not_approved",
            "只有审核通过的素材版本才能作为权益交付凭证",
            version_status=version.status,
        )
    benefit.delivery_asset_version_id = version.id
    benefit.updated_at = utcnow()
    db.commit()
    return BenefitOut(
        id=benefit.id,
        name=benefit.name,
        cooperation_id=benefit.cooperation_id,
        delivery_asset_version_id=version.id,
        delivery_asset_version_no=version.version_no,
    )