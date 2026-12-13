"""AC5 物料换保管人留下原/新保管人与时间，禁止绕过交接直接改 keeper。"""

from conftest import create_event, create_material, create_person


def test_custody_log_and_direct_patch_rejected(client, db):
    event = create_event(db)
    p1 = create_person(db, event.id, "张伟")
    p2 = create_person(db, event.id, "李娜")
    material = create_material(client, event.id, name="备用话筒", keeper=p1.id, provider="partner")
    assert material["keeper_name"] == "张伟"

    resp = client.post(
        f"/api/v1/materials/{material['id']}/custody",
        json={"keeper_to_id": str(p2.id), "note": "后台交接"},
    )
    assert resp.status_code == 201, resp.text
    log = resp.json()
    assert log["keeper_from_name"] == "张伟"
    assert log["keeper_to_name"] == "李娜"
    assert log["note"] == "后台交接"
    assert log["at"]

    listed = client.get(f"/api/v1/materials/{material['id']}/custody").json()
    assert listed["current_keeper_id"] == str(p2.id)
    assert len(listed["items"]) == 1
    assert listed["items"][0]["keeper_from_id"] == str(p1.id)
    assert listed["items"][0]["keeper_to_id"] == str(p2.id)

    denied = client.patch(f"/api/v1/materials/{material['id']}", json={"keeper_id": str(p1.id)})
    assert denied.status_code == 409, denied.text
    assert denied.json()["detail"]["code"] == "use_custody_api"
