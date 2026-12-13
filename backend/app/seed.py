"""演示数据：只用虚构信息，覆盖七条验收条件的界面状态。

用法：python -m app.seed --fixture evt06_demo
"""

import argparse
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from .db import get_engine, get_session_factory
from .models import (
    Area,
    Asset,
    AssetReference,
    AssetVersion,
    Benefit,
    Cooperation,
    Event,
    Issue,
    Material,
    Org,
    Person,
    Session,
    Shift,
    ShiftAssignment,
)
from .store import get_store


def _utc(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


def reset(session) -> None:
    tables = [
        "impact_item", "asset_reference", "asset_version", "benefit", "asset",
        "outbox_event", "post", "custody_log", "device_check", "handover",
        "swap_log", "shift_assignment", "issue", "shift", "material",
        "person", "cooperation", "org", "session", "area", "event",
    ]
    for table in tables:
        session.execute(text(f'TRUNCATE TABLE "{table}" CASCADE'))
    session.commit()


def seed(session) -> dict:
    event = Event(
        id=uuid.uuid4(),
        name="云栖创意周 2026",
        timezone="Asia/Shanghai",
        start_at=_utc(2026, 12, 20, 1),
        end_at=_utc(2026, 12, 22, 13),
        created_by="seed",
    )
    session.add(event)
    session.flush()

    main_stage = Area(event_id=event.id, name="主舞台", created_by="seed")
    lobby = Area(event_id=event.id, name="签到大厅", created_by="seed")
    media = Area(event_id=event.id, name="媒体采访区", created_by="seed")
    session.add_all([main_stage, lobby, media])
    session.flush()

    opening = Session(
        event_id=event.id, area_id=main_stage.id, name="开幕式",
        start_at=_utc(2026, 12, 20, 2), end_at=_utc(2026, 12, 20, 4), created_by="seed",
    )
    session.add(opening)
    session.flush()

    brand = Org(event_id=event.id, name="星河咖啡（虚构）", kind="brand", created_by="seed")
    partner = Org(event_id=event.id, name="北辰影像（虚构）", kind="partner", created_by="seed")
    session.add_all([brand, partner])
    session.flush()

    coop = Cooperation(event_id=event.id, org_id=brand.id, name="主赞助合作", created_by="seed")
    session.add(coop)
    session.flush()

    people = {}
    for key, name, role in [
        ("lead", "林修远", "执行组长"),
        ("tech", "周予安", "技术"),
        ("media", "顾南乔", "媒体"),
        ("vol", "苏晚晴", "志愿者"),
        ("vol2", "陈望舒", "志愿者"),
        ("next", "沈既明", "夜班负责人"),
    ]:
        person = Person(event_id=event.id, name=name, role=role, created_by="seed")
        session.add(person)
        people[key] = person
    session.flush()

    shift_morning = Shift(
        event_id=event.id, area_id=main_stage.id, session_id=opening.id,
        name="开场技术值守", role="技术", duties="音乐、放映、演示文稿切换",
        start_at=_utc(2026, 12, 20, 1), end_at=_utc(2026, 12, 20, 5),
        required_count=2, created_by="seed",
    )
    shift_noon = Shift(
        event_id=event.id, area_id=lobby.id, name="签到引导", role="签到",
        start_at=_utc(2026, 12, 20, 5), end_at=_utc(2026, 12, 20, 9),
        required_count=2, created_by="seed",
    )
    shift_night = Shift(
        event_id=event.id, area_id=media.id, name="闭场交接班", role="机动",
        start_at=_utc(2026, 12, 20, 9), end_at=_utc(2026, 12, 21, 1),
        required_count=1, created_by="seed",
    )
    session.add_all([shift_morning, shift_noon, shift_night])
    session.flush()

    session.add_all([
        ShiftAssignment(
            shift_id=shift_morning.id, person_id=people["tech"].id,
            task="开场前 30 分钟完成投影与调音台试播", successor_person_id=people["next"].id,
            created_by="seed",
        ),
        ShiftAssignment(
            shift_id=shift_noon.id, person_id=people["vol"].id, task="维持签到队列顺序",
            created_by="seed",
        ),
        ShiftAssignment(
            shift_id=shift_night.id, person_id=people["next"].id, task="接收白班未解决事项",
            created_by="seed",
        ),
    ])

    poster_material = Material(
        event_id=event.id, name="参赛项目海报", quantity=2, purpose="项目展位陈列",
        provider_type="contestant_self", keeper_id=people["vol"].id,
        location="签到大厅", area_id=lobby.id, arrival_at=_utc(2026, 12, 19, 9),
        created_by="seed",
    )
    backdrop = Material(
        event_id=event.id, name="主舞台背景板", quantity=1, purpose="舞台主视觉",
        provider_type="organizer_stock", keeper_id=people["lead"].id,
        location="主舞台", area_id=main_stage.id, arrival_at=_utc(2026, 12, 19, 8),
        created_by="seed",
    )
    rollup = Material(
        event_id=event.id, name="合作方易拉宝", quantity=3, purpose="合作方露出",
        provider_type="partner", keeper_id=people["media"].id,
        location="签到大厅", area_id=lobby.id, created_by="seed",
    )
    projector = Material(
        event_id=event.id, name="主舞台投影仪", quantity=1, purpose="放映与演示",
        provider_type="organizer_stock", keeper_id=people["tech"].id,
        location="主舞台控制台", area_id=main_stage.id, is_device=True, created_by="seed",
    )
    mixer = Material(
        event_id=event.id, name="调音台", quantity=1, purpose="现场扩声",
        provider_type="partner", keeper_id=people["tech"].id,
        location="主舞台控制台", area_id=main_stage.id, is_device=True, created_by="seed",
    )
    session.add_all([poster_material, backdrop, rollup, projector, mixer])
    session.flush()

    qr = Asset(
        event_id=event.id, name="活动群二维码", kind="qrcode", audience="全体参与者",
        language="zh-CN", channel="现场物料", created_by="seed",
    )
    session.add(qr)
    session.flush()
    path1, sha1 = get_store().save(b"QR-CODE-2026-12-V1", "qr-v1.txt")
    qr_v1 = AssetVersion(
        asset_id=qr.id, version_no=1, status="approved", file_path=path1, sha256=sha1,
        content_text="QR-CODE-2026-12-V1", reviewed_by="内容负责人", reviewed_at=_utc(2026, 12, 18, 3),
        published_at=_utc(2026, 12, 18, 4), created_by="seed",
    )
    session.add(qr_v1)
    session.flush()
    poster_a = Asset(
        event_id=event.id, name="主视觉海报 A", kind="poster", audience="观众",
        language="zh-CN", channel="场馆", created_by="seed",
    )
    poster_b = Asset(
        event_id=event.id, name="签到引导海报 B", kind="poster", audience="参与者",
        language="zh-CN", channel="签到大厅", created_by="seed",
    )
    session.add_all([poster_a, poster_b])
    session.flush()
    session.add_all([
        AssetReference(
            event_id=event.id, asset_id=qr.id, asset_version_id=qr_v1.id,
            ref_type="poster", ref_id=str(poster_a.id), ref_name=poster_a.name,
            published=True, created_by="seed",
        ),
        AssetReference(
            event_id=event.id, asset_id=qr.id, asset_version_id=qr_v1.id,
            ref_type="poster", ref_id=str(poster_b.id), ref_name=poster_b.name,
            published=True, created_by="seed",
        ),
    ])

    logo_wall = Asset(
        event_id=event.id, name="合作方 Logo 墙", kind="logo", audience="媒体",
        language="zh-CN", channel="签到处", org_id=partner.id, created_by="seed",
    )
    session.add(logo_wall)

    copy_asset = Asset(
        event_id=event.id, name="主赞助权益交付图", kind="poster", audience="媒体",
        language="zh-CN", channel="权益交付", org_id=brand.id, created_by="seed",
    )
    session.add(copy_asset)
    session.flush()
    path2, sha2 = get_store().save(b"BENEFIT-PROOF-2026-V1", "benefit-v1.txt")
    copy_v1 = AssetVersion(
        asset_id=copy_asset.id, version_no=1, status="approved", file_path=path2, sha256=sha2,
        content_text="BENEFIT-PROOF-2026-V1", reviewed_by="内容负责人",
        reviewed_at=_utc(2026, 12, 18, 5), created_by="seed",
    )
    session.add(copy_v1)
    session.flush()
    benefit = Benefit(
        event_id=event.id, cooperation_id=coop.id, name="主赞助商权益·现场露出",
        delivery_asset_version_id=copy_v1.id, created_by="seed",
    )
    session.add(benefit)

    issues = [
        Issue(
            event_id=event.id, area_id=main_stage.id, area_name="主舞台",
            title="主舞台一侧断电", description="配电箱跳闸，灯光与投影中断",
            severity="urgent", status="open", owner_id=people["tech"].id,
            due_at=_utc(2026, 12, 20, 3), created_by="seed",
        ),
        Issue(
            event_id=event.id, area_id=lobby.id, area_name="签到大厅",
            title="签到平板网络不稳", description="高峰期扫码偶发超时",
            severity="normal", status="processing", owner_id=people["vol"].id,
            created_by="seed",
        ),
    ]
    session.add_all(issues)
    session.commit()
    return {
        "event_id": str(event.id),
        "person_id": str(people["tech"].id),
        "persons": {key: str(person.id) for key, person in people.items()},
        "areas": {"main_stage": str(main_stage.id), "lobby": str(lobby.id)},
        "qr_asset_id": str(qr.id),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", default="evt06_demo")
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()
    with get_engine().begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS evt4568"))
    session = get_session_factory()()
    try:
        if args.reset:
            reset(session)
        info = seed(session)
        print(info)
    finally:
        session.close()


if __name__ == "__main__":
    main()