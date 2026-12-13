"""AC5 设备试播勾选缺件自动生成现场问题（带区域与负责人），重复勾选幂等。"""

from conftest import create_area, create_event, create_material, create_person


def test_missing_device_check_creates_issue_once(client, db):
    event = create_event(db)
    keeper = create_person(db, event.id, "陈晨", role="tech")
    area = create_area(db, event.id, "主舞台")
    material = create_material(
        client, event.id, name="主舞台投影仪", keeper=keeper.id,
        area_id=area.id, location="主舞台", is_device=True,
    )

    first = client.post(
        f"/api/v1/events/{event.id}/device-checks",
        json={"material_id": material["id"], "result": "missing", "round": 1, "note": "缺 HDMI 线"},
    )
    assert first.status_code == 201, first.text
    check = first.json()
    assert check["issue_id"], check

    issue = client.get(f"/api/v1/issues/{check['issue_id']}").json()
    assert issue["title"] == "主舞台投影仪 试播缺件"
    assert issue["area_name"] == "主舞台"
    assert issue["owner_name"] == "陈晨"
    assert issue["source"] == "device_check"
    assert issue["severity"] == "normal"
    assert issue["status"] == "open"

    again = client.post(
        f"/api/v1/events/{event.id}/device-checks",
        json={"material_id": material["id"], "result": "missing", "round": 1},
    )
    assert again.status_code == 201
    assert again.json()["id"] == check["id"]
    assert again.json()["issue_id"] == check["issue_id"]
    issues = client.get(f"/api/v1/events/{event.id}/issues").json()
    assert issues["counts"]["total"] == 1

    devices = client.get(f"/api/v1/devices/{event.id}").json()["items"]
    assert devices[0]["keeper_name"] == "陈晨"
    assert devices[0]["last_result"] == "missing"
    assert devices[0]["last_issue_id"] == check["issue_id"]

    ok = client.post(
        f"/api/v1/events/{event.id}/device-checks",
        json={"material_id": material["id"], "result": "ok", "round": 2},
    )
    assert ok.status_code == 201
    assert ok.json()["issue_id"] is None
    assert client.get(f"/api/v1/events/{event.id}/issues").json()["counts"]["total"] == 1


def test_non_device_material_not_in_device_list(client, db):
    event = create_event(db)
    create_material(client, event.id, name="桌牌", provider="organizer_stock")
    assert client.get(f"/api/v1/devices/{event.id}").json()["items"] == []
