"""AC6 紧急问题手机工作台置顶、完成须措施+确认人、未解决事项交接下一班。"""

from conftest import create_event, create_issue, create_person


def test_workbench_pinned_urgent_and_completion_rules(client, db):
    event = create_event(db)
    owner = create_person(db, event.id, "王强", role="tech")
    normal = create_issue(client, event.id, "指示牌歪了", owner=owner.id)
    urgent = create_issue(client, event.id, "主舞台断电", severity="urgent", owner=owner.id)
    later_urgent = create_issue(client, event.id, "签到机黑屏", severity="urgent")

    bench = client.get(f"/api/v1/events/{event.id}/issues", params={"view": "workbench"}).json()
    assert [item["id"] for item in bench["pinned"]] == [urgent["id"], later_urgent["id"], normal["id"]]
    assert bench["pinned"][0]["severity"] == "urgent"
    assert bench["counts"] == {"total": 3, "urgent": 2, "open": 3}

    empty = client.post(f"/api/v1/issues/{urgent['id']}/complete", json={})
    assert empty.status_code == 422
    assert empty.json()["detail"]["code"] == "completion_required"
    assert empty.json()["detail"]["missing"] == ["measures", "confirmed_by"]

    only_measures = client.post(
        f"/api/v1/issues/{urgent['id']}/complete", json={"measures": "换备用电源"}
    )
    assert only_measures.status_code == 422
    assert only_measures.json()["detail"]["missing"] == ["confirmed_by"]

    done = client.post(
        f"/api/v1/issues/{urgent['id']}/complete",
        json={"measures": "换备用电源并复测", "confirmed_by": "现场负责人 赵敏"},
    )
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["status"] == "resolved"
    assert body["measures"] == "换备用电源并复测"
    assert body["confirmed_by"] == "现场负责人 赵敏"
    assert body["confirmed_at"]

    bench = client.get(f"/api/v1/events/{event.id}/issues", params={"view": "workbench"}).json()
    assert urgent["id"] not in [item["id"] for item in bench["pinned"]]
    assert bench["counts"]["open"] == 2

    all_issues = client.get(f"/api/v1/events/{event.id}/issues").json()
    assert all_issues["counts"]["total"] == 3
