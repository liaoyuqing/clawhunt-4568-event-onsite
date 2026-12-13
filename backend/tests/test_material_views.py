"""AC1 海报提供方设为选手自备后，采购清单不含它、布展核对表仍能查到。

断言清单：
1. 改成 contestant_self 后同一 material id 仍在布展核对表；
2. 主办方采购清单少一条且不含该 id；
3. 布展核对表条数不变；
4. provider_type 为空的历史数据只出现在布展核对表并进 warnings。
"""

from conftest import create_area, create_event, create_person


def test_provider_switch(client, db):
    event = create_event(db)
    area = create_area(db, event.id, "签到大厅")
    keeper = create_person(db, event.id, "苏晚晴")
    poster = client.post(
        f"/api/v1/events/{event.id}/materials",
        json={
            "name": "参赛项目海报",
            "quantity": 2,
            "provider_type": "organizer_stock",
            "keeper_id": str(keeper.id),
            "location": "签到大厅",
            "area_id": str(area.id),
        },
    ).json()
    backdrop = client.post(
        f"/api/v1/events/{event.id}/materials",
        json={"name": "主舞台背景板", "provider_type": "organizer_stock"},
    ).json()

    before = client.get(f"/api/v1/events/{event.id}/materials", params={"view": "purchase"}).json()
    assert before["count"] == 2

    switched = client.patch(
        f"/api/v1/materials/{poster['id']}",
        json={"provider_type": "contestant_self"},
    )
    assert switched.status_code == 200, switched.text

    purchase = client.get(
        f"/api/v1/events/{event.id}/materials", params={"view": "purchase"}
    ).json()
    setup = client.get(
        f"/api/v1/events/{event.id}/materials", params={"view": "setup"}
    ).json()

    assert purchase["count"] == 1
    assert [item["id"] for item in purchase["items"]] == [backdrop["id"]]
    assert poster["id"] not in [item["id"] for item in purchase["items"]]
    assert poster["id"] in [item["id"] for item in setup["items"]]
    assert setup["count"] == 2
    assert {item["provider_type"] for item in setup["items"]} == {
        "contestant_self",
        "organizer_stock",
    }


def test_unclassified_material_only_in_setup(client, db):
    from app.models import Material

    event = create_event(db)
    legacy = Material(event_id=event.id, name="旧版横幅", provider_type=None, created_by="test")
    db.add(legacy)
    db.commit()

    purchase = client.get(
        f"/api/v1/events/{event.id}/materials", params={"view": "purchase"}
    ).json()
    setup = client.get(
        f"/api/v1/events/{event.id}/materials", params={"view": "setup"}
    ).json()

    assert purchase["count"] == 0
    assert setup["count"] == 1
    assert setup["warnings"][0]["code"] == "provider_missing"
    assert setup["warnings"][0]["material_id"] == str(legacy.id)
