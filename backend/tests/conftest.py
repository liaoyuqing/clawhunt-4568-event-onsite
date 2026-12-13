import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

if not os.environ.get("DATABASE_URL"):
    raise RuntimeError("测试需要 DATABASE_URL 指向 PostgreSQL 16 的独立 schema（DB_SCHEMA）")

from app.db import get_engine, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


def _truncate() -> None:
    names = [f'"{table.schema}"."{table.name}"' for table in Base.metadata.sorted_tables]
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE TABLE " + ", ".join(names) + " CASCADE"))


@pytest.fixture(scope="session", autouse=True)
def migrated() -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(BACKEND)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND),
        env=env,
        check=True,
    )


@pytest.fixture()
def client():
    _truncate()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db():
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()



def utc(*args) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


def create_event(db, name="测试活动"):
    from app.models import Event

    event = Event(name=name, created_by="test")
    db.add(event)
    db.commit()
    return event


def create_person(db, event_id, name, role="volunteer"):
    from app.models import Person

    person = Person(event_id=event_id, name=name, role=role, created_by="test")
    db.add(person)
    db.commit()
    return person


def create_area(db, event_id, name):
    from app.models import Area

    area = Area(event_id=event_id, name=name, created_by="test")
    db.add(area)
    db.commit()
    return area


def create_benefit(db, event_id):
    from app.models import Benefit, Cooperation, Org

    org = Org(event_id=event_id, name="测试品牌", created_by="test")
    db.add(org)
    db.flush()
    coop = Cooperation(event_id=event_id, org_id=org.id, name="测试合作", created_by="test")
    db.add(coop)
    db.flush()
    benefit = Benefit(event_id=event_id, cooperation_id=coop.id, name="测试权益", created_by="test")
    db.add(benefit)
    db.commit()
    return benefit


def make_asset(client, event_id, name="群二维码", kind="qrcode") -> dict:
    resp = client.post(
        f"/api/v1/events/{event_id}/assets",
        json={"name": name, "kind": kind},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def add_version(client, asset_id, text_content: str) -> dict:
    resp = client.post(
        f"/api/v1/assets/{asset_id}/versions",
        json={"content_text": text_content, "filename": "asset.txt"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def review(client, version_id, status="approved") -> dict:
    resp = client.post(
        f"/api/v1/asset-versions/{version_id}/review",
        json={"status": status},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()

def create_shift(
    client,
    event_id,
    name="班次",
    role="volunteer",
    start="2026-12-20T10:00:00+00:00",
    end="2026-12-20T12:00:00+00:00",
    required=1,
    duties=None,
):
    resp = client.post(
        f"/api/v1/events/{event_id}/shifts",
        json={
            "name": name,
            "role": role,
            "start_at": start,
            "end_at": end,
            "required_count": required,
            "duties": duties,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def assign(client, shift_id, person_id, task=None, successor=None):
    resp = client.post(
        f"/api/v1/shifts/{shift_id}/assignments",
        json={"person_id": str(person_id), "task": task,
              "successor_person_id": str(successor) if successor else None},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_material(client, event_id, name="设备", provider="partner", keeper=None,
                    area_id=None, location=None, is_device=False):
    resp = client.post(
        f"/api/v1/events/{event_id}/materials",
        json={
            "name": name,
            "provider_type": provider,
            "keeper_id": str(keeper) if keeper else None,
            "area_id": str(area_id) if area_id else None,
            "location": location,
            "is_device": is_device,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_issue(client, event_id, title, severity="normal", owner=None, area_name=None):
    resp = client.post(
        f"/api/v1/events/{event_id}/issues",
        json={
            "title": title,
            "severity": severity,
            "owner_id": str(owner) if owner else None,
            "area_name": area_name,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()