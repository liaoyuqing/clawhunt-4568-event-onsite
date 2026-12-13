import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    MetaData,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = os.environ.get("DB_SCHEMA", "evt4568")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    metadata = MetaData(schema=SCHEMA)


class BaseColumns:
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    created_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Event(Base, BaseColumns):
    __tablename__ = "event"
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Shanghai")
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Area(Base, BaseColumns):
    __tablename__ = "area"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class Session(Base, BaseColumns):
    __tablename__ = "session"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("area.id"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Org(Base, BaseColumns):
    __tablename__ = "org"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), default="brand")


class Cooperation(Base, BaseColumns):
    __tablename__ = "cooperation"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("org.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)


class Person(Base, BaseColumns):
    __tablename__ = "person"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="volunteer")
    source: Mapped[str] = mapped_column(String(32), default="evt05_stub")


class Shift(Base, BaseColumns):
    __tablename__ = "shift"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("area.id"))
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("session.id"))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(60), nullable=False)
    duties: Mapped[str | None] = mapped_column(Text)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    required_count: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="scheduled")


class ShiftAssignment(Base, BaseColumns):
    __tablename__ = "shift_assignment"
    __table_args__ = (UniqueConstraint("shift_id", "person_id", name="uq_shift_person"),)
    shift_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shift.id"), nullable=False, index=True)
    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), nullable=False, index=True)
    task: Mapped[str | None] = mapped_column(String(200))
    successor_person_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))


class SwapLog(Base, BaseColumns):
    __tablename__ = "swap_log"
    shift_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shift.id"), nullable=False, index=True)
    from_person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), nullable=False)
    to_person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), nullable=False)
    operated_by: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str | None] = mapped_column(String(200))


class Material(Base, BaseColumns):
    __tablename__ = "material"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    purpose: Mapped[str | None] = mapped_column(String(200))
    provider_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    keeper_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    arrival_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    location: Mapped[str | None] = mapped_column(String(120))
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("area.id"))
    status: Mapped[str] = mapped_column(String(20), default="preparing")
    is_device: Mapped[bool] = mapped_column(Boolean, default=False)


class CustodyLog(Base, BaseColumns):
    __tablename__ = "custody_log"
    material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("material.id"), nullable=False, index=True)
    keeper_from_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    keeper_to_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), nullable=False)
    operated_by: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str | None] = mapped_column(String(200))


class DeviceCheck(Base, BaseColumns):
    __tablename__ = "device_check"
    __table_args__ = (
        UniqueConstraint("material_id", "event_id", "round", name="uq_device_check_round"),
    )
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False)
    material_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("material.id"), nullable=False)
    round: Mapped[int] = mapped_column(Integer, default=1)
    result: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(String(200))
    checked_by: Mapped[str | None] = mapped_column(String(80))
    issue_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("issue.id"))


class Issue(Base, BaseColumns):
    __tablename__ = "issue"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    area_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("area.id"))
    area_name: Mapped[str | None] = mapped_column(String(120))
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("session.id"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16), default="normal")
    status: Mapped[str] = mapped_column(String(20), default="open")
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    measures: Mapped[str | None] = mapped_column(Text)
    confirmed_by: Mapped[str | None] = mapped_column(String(80))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(20), default="manual")
    source_ref: Mapped[str | None] = mapped_column(String(120))


class Handover(Base, BaseColumns):
    __tablename__ = "handover"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    from_shift_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shift.id"), nullable=False)
    to_shift_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("shift.id"))
    next_owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    issue_ids: Mapped[list] = mapped_column(JSONB, default=list)
    operated_by: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str | None] = mapped_column(String(200))


class Asset(Base, BaseColumns):
    __tablename__ = "asset"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    audience: Mapped[str | None] = mapped_column(String(60))
    language: Mapped[str] = mapped_column(String(16), default="zh-CN")
    channel: Mapped[str | None] = mapped_column(String(40))
    org_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org.id"))
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("session.id"))
    benefit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("benefit.id"))


class Benefit(Base, BaseColumns):
    __tablename__ = "benefit"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    cooperation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cooperation.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    # 指向 asset_version 的软引用：状态校验在应用层完成，避免与 asset.benefit_id 形成建表环
    delivery_asset_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))


class AssetVersion(Base, BaseColumns):
    __tablename__ = "asset_version"
    __table_args__ = (UniqueConstraint("asset_id", "version_no", name="uq_asset_version_no"),)
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("asset.id"), nullable=False, index=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    file_path: Mapped[str] = mapped_column(String(300), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    content_text: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(String(80))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AssetReference(Base, BaseColumns):
    __tablename__ = "asset_reference"
    __table_args__ = (
        UniqueConstraint("asset_id", "asset_version_id", "ref_type", "ref_id", name="uq_asset_ref"),
    )
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("asset.id"), nullable=False)
    asset_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asset_version.id"), nullable=False
    )
    ref_type: Mapped[str] = mapped_column(String(16), nullable=False)
    ref_id: Mapped[str] = mapped_column(String(80), nullable=False)
    ref_name: Mapped[str] = mapped_column(String(160), nullable=False)
    published: Mapped[bool] = mapped_column(Boolean, default=False)


class ImpactItem(Base, BaseColumns):
    __tablename__ = "impact_item"
    __table_args__ = (
        UniqueConstraint("reference_id", "current_version_id", name="uq_impact_ref_version"),
    )
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False, index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("asset.id"), nullable=False)
    reference_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asset_reference.id"), nullable=False
    )
    referenced_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asset_version.id"), nullable=False
    )
    current_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("asset_version.id"), nullable=False
    )
    decision: Mapped[str | None] = mapped_column(String(16))
    decided_by: Mapped[str | None] = mapped_column(String(80))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Post(Base, BaseColumns):
    """EVT-07 宣发任务的本地桩表，只保存待发布稿引用。"""

    __tablename__ = "post"
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft")


class OutboxEvent(Base, BaseColumns):
    """跨工单通知的本地出站记录（EVT-07 等），先落库再由适配器转发。"""

    __tablename__ = "outbox_event"
    topic: Mapped[str] = mapped_column(String(80), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))