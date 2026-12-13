import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EventOut(ORMModel):
    id: uuid.UUID
    name: str
    timezone: str
    start_at: datetime | None = None
    end_at: datetime | None = None


class AreaOut(ORMModel):
    id: uuid.UUID
    name: str


class SessionOut(ORMModel):
    id: uuid.UUID
    name: str
    area_id: uuid.UUID | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None


class PersonOut(ORMModel):
    id: uuid.UUID
    name: str
    role: str
    source: str


class OrgOut(ORMModel):
    id: uuid.UUID
    name: str
    kind: str


class AssignmentOut(BaseModel):
    id: uuid.UUID
    person_id: uuid.UUID
    person_name: str
    task: str | None = None
    successor_person_id: uuid.UUID | None = None
    successor_name: str | None = None


class ShiftOut(BaseModel):
    id: uuid.UUID
    name: str
    role: str
    duties: str | None = None
    area_id: uuid.UUID | None = None
    area_name: str | None = None
    session_id: uuid.UUID | None = None
    session_name: str | None = None
    start_at: datetime
    end_at: datetime
    required_count: int
    assigned_count: int
    missing: int
    status: str
    assignments: list[AssignmentOut] = []


class ShiftCreate(BaseModel):
    name: str
    role: str
    duties: str | None = None
    area_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    start_at: datetime
    end_at: datetime
    required_count: int = Field(default=1, ge=1)


class AssignmentCreate(BaseModel):
    person_id: uuid.UUID
    task: str | None = None
    successor_person_id: uuid.UUID | None = None


class SwapCreate(BaseModel):
    from_person_id: uuid.UUID | None = None
    to_person_id: uuid.UUID
    note: str | None = None


class MaterialOut(BaseModel):
    id: uuid.UUID
    name: str
    quantity: int
    purpose: str | None = None
    provider_type: str | None = None
    provider_label: str
    keeper_id: uuid.UUID | None = None
    keeper_name: str | None = None
    arrival_at: datetime | None = None
    location: str | None = None
    area_id: uuid.UUID | None = None
    status: str
    is_device: bool


class MaterialCreate(BaseModel):
    name: str
    quantity: int = 1
    purpose: str | None = None
    provider_type: Literal["organizer_stock", "partner", "contestant_self"]
    keeper_id: uuid.UUID | None = None
    arrival_at: datetime | None = None
    location: str | None = None
    area_id: uuid.UUID | None = None
    is_device: bool = False


class MaterialPatch(BaseModel):
    provider_type: Literal["organizer_stock", "partner", "contestant_self"] | None = None
    keeper_id: uuid.UUID | None = None
    status: str | None = None
    location: str | None = None


class CustodyCreate(BaseModel):
    keeper_to_id: uuid.UUID
    note: str | None = None


class CustodyOut(BaseModel):
    id: uuid.UUID
    material_id: uuid.UUID
    keeper_from_id: uuid.UUID | None = None
    keeper_from_name: str | None = None
    keeper_to_id: uuid.UUID
    keeper_to_name: str | None = None
    operated_by: str
    note: str | None = None
    at: datetime


class DeviceCheckCreate(BaseModel):
    material_id: uuid.UUID
    result: Literal["ok", "missing", "abnormal"]
    round: int = 1
    note: str | None = None


class DeviceCheckOut(BaseModel):
    id: uuid.UUID
    material_id: uuid.UUID
    material_name: str
    round: int
    result: str
    note: str | None = None
    issue_id: uuid.UUID | None = None
    checked_by: str | None = None
    created_at: datetime


class IssueCreate(BaseModel):
    title: str
    description: str | None = None
    severity: Literal["urgent", "normal"] = "normal"
    area_id: uuid.UUID | None = None
    area_name: str | None = None
    session_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None
    due_at: datetime | None = None


class IssueComplete(BaseModel):
    measures: str | None = None
    confirmed_by: str | None = None


class IssueOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None = None
    area_id: uuid.UUID | None = None
    area_name: str | None = None
    session_id: uuid.UUID | None = None
    severity: str
    status: str
    owner_id: uuid.UUID | None = None
    owner_name: str | None = None
    due_at: datetime | None = None
    measures: str | None = None
    confirmed_by: str | None = None
    confirmed_at: datetime | None = None
    source: str
    created_at: datetime


class HandoverCreate(BaseModel):
    to_shift_id: uuid.UUID | None = None
    next_owner_id: uuid.UUID | None = None
    issue_ids: list[uuid.UUID] | None = None
    note: str | None = None


class HandoverOut(BaseModel):
    id: uuid.UUID
    from_shift_id: uuid.UUID
    to_shift_id: uuid.UUID | None = None
    next_owner_id: uuid.UUID | None = None
    next_owner_name: str | None = None
    issue_ids: list[uuid.UUID] = []
    operated_by: str
    note: str | None = None
    created_at: datetime


class AssetCreate(BaseModel):
    name: str
    kind: Literal["copy", "poster", "qrcode", "logo"]
    audience: str | None = None
    language: str = "zh-CN"
    channel: str | None = None
    org_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    benefit_id: uuid.UUID | None = None


class AssetPatch(BaseModel):
    name: str | None = None
    audience: str | None = None
    language: str | None = None
    channel: str | None = None
    org_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    benefit_id: uuid.UUID | None = None


class VersionCreate(BaseModel):
    content_text: str | None = None
    file_bytes_b64: str | None = None
    filename: str | None = None


class VersionReview(BaseModel):
    status: Literal["pending_review", "approved", "rejected"]
    note: str | None = None


class AssetVersionOut(ORMModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    version_no: int
    status: str
    sha256: str
    content_text: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    published_at: datetime | None = None
    created_at: datetime


class AssetOut(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    name: str
    kind: str
    audience: str | None = None
    language: str
    channel: str | None = None
    org_id: uuid.UUID | None = None
    org_name: str | None = None
    session_id: uuid.UUID | None = None
    benefit_id: uuid.UUID | None = None
    current_version: AssetVersionOut | None = None
    versions: list[AssetVersionOut] = []


class ReferenceCreate(BaseModel):
    asset_version_id: uuid.UUID
    ref_type: Literal["poster", "guide", "draft"]
    ref_id: str
    ref_name: str
    published: bool = False


class ReferenceOut(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    asset_version_id: uuid.UUID
    ref_type: str
    ref_id: str
    ref_name: str
    published: bool


class ImpactItemOut(ORMModel):
    id: uuid.UUID
    reference_id: uuid.UUID
    ref_type: str
    ref_id: str
    ref_name: str
    referenced_version_no: int
    current_version_no: int
    decision: str | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None


class ImpactListOut(BaseModel):
    asset_id: uuid.UUID
    current_version_id: uuid.UUID | None = None
    current_version_no: int | None = None
    status: str
    open_count: int
    items: list[ImpactItemOut] = []


class ImpactDecision(BaseModel):
    decision: Literal["reissue", "reprint", "void"]


class BenefitOut(BaseModel):
    id: uuid.UUID
    name: str
    cooperation_id: uuid.UUID
    delivery_asset_version_id: uuid.UUID | None = None
    delivery_asset_version_no: int | None = None


class BenefitDelivery(BaseModel):
    asset_version_id: uuid.UUID


class SummaryOut(BaseModel):
    event_id: uuid.UUID
    shifts_total: int
    gaps: list[dict]
    unresolved_issues: int
    urgent_unresolved: int
    blockers: list[dict]
    pending_handovers: int