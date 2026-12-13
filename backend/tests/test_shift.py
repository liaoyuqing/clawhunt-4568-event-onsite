"""AC4 排班缺岗提示、同人重叠拦截、换班留痕、手机端本人任务与接手人。"""

from conftest import assign, create_event, create_issue, create_person, create_shift, utc


def test_shift_gaps_and_overlap(client, db):
    event = create_event(db)
    p1 = create_person(db, event.id, "张伟")
    p2 = create_person(db, event.id, "李娜")
    a = create_shift(client, event.id, "开场技术值守", required=2)
    b = create_shift(client, event.id, "签到引导", start="2026-12-20T11:00:00+00:00", end="2026-12-20T13:00:00+00:00")

    gaps = client.get(f"/api/v1/events/{event.id}/shifts").json()["gaps"]
    assert [(g["shift_id"], g["missing"]) for g in gaps] == [(a["id"], 2), (b["id"], 1)], gaps

    assign(client, a["id"], p1.id)
    gaps = client.get(f"/api/v1/events/{event.id}/shifts").json()["gaps"]
    assert gaps[0]["missing"] == 1
    assign(client, a["id"], p2.id)
    remaining = client.get(f"/api/v1/events/{event.id}/shifts").json()["gaps"]
    assert remaining == [
        {"shift_id": b["id"], "name": "签到引导", "required_count": 1,
         "assigned_count": 0, "missing": 1}
    ], remaining

    conflict = client.post(
        f"/api/v1/shifts/{b['id']}/assignments", json={"person_id": str(p1.id)}
    )
    assert conflict.status_code == 409, conflict.text
    body = conflict.json()["detail"]
    assert body["code"] == "shift_overlap"
    assert body["conflicts"][0]["shift_id"] == a["id"]

    # 半开区间：12:00 结束的班与 12:00 开始的班首尾相接，不算重叠
    c = create_shift(client, event.id, "下午场", start="2026-12-20T12:00:00+00:00", end="2026-12-20T14:00:00+00:00")
    ok = client.post(f"/api/v1/shifts/{c['id']}/assignments", json={"person_id": str(p1.id)})
    assert ok.status_code == 201, ok.text


def test_swap_log_and_my_shift(client, db):
    event = create_event(db)
    p1 = create_person(db, event.id, "张伟")
    p2 = create_person(db, event.id, "李娜")
    p3 = create_person(db, event.id, "王强")
    shift = create_shift(client, event.id, "主舞台值守", required=1)
    assign(client, shift["id"], p1.id, task="盯主舞台电源与话筒")

    resp = client.post(
        f"/api/v1/shifts/{shift['id']}/swap",
        json={"from_person_id": str(p1.id), "to_person_id": str(p3.id), "note": "张伟临时去后台"},
    )
    assert resp.status_code == 201, resp.text
    log = resp.json()
    assert log["from_person_name"] == "张伟"
    assert log["to_person_name"] == "王强"

    logs = client.get(f"/api/v1/shifts/{shift['id']}/swaps").json()["items"]
    assert len(logs) == 1
    assert logs[0]["from_person_id"] == str(p1.id)
    assert logs[0]["to_person_id"] == str(p3.id)
    assert logs[0]["note"] == "张伟临时去后台"

    old = client.get(f"/api/v1/me/shifts", params={"person_id": str(p1.id)}).json()
    assert old["items"] == []
    assert old["released"][0]["to_person_name"] == "王强"

    new = client.get(f"/api/v1/me/shifts", params={"person_id": str(p3.id)}).json()
    assert new["items"][0]["shift_name"] == "主舞台值守"
    assert new["items"][0]["task"] == "盯主舞台电源与话筒"
    assert new["items"][0]["successor_person_id"] is None

    handler = client.get(f"/api/v1/me/shifts", params={"person_id": str(p2.id)}).json()
    assert handler["items"] == [] and handler["released"] == []


def test_close_requires_handover(client, db):
    event = create_event(db)
    p1 = create_person(db, event.id, "张伟")
    p2 = create_person(db, event.id, "李娜")
    a = create_shift(client, event.id, "早班", required=1)
    b = create_shift(client, event.id, "晚班", start="2026-12-20T12:00:00+00:00", end="2026-12-20T14:00:00+00:00")
    assign(client, a["id"], p1.id)
    assign(client, b["id"], p2.id)
    issue = create_issue(client, event.id, "对讲机没电", owner=p1.id)

    blocked = client.post(f"/api/v1/shifts/{a['id']}/close")
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["detail"]["code"] == "handover_required"
    assert blocked.json()["detail"]["issue_ids"] == [issue["id"]]

    hand = client.post(
        f"/api/v1/shifts/{a['id']}/handover",
        json={"to_shift_id": b["id"], "next_owner_id": str(p2.id), "note": "晚班接手"},
    )
    assert hand.status_code == 201, hand.text
    record = hand.json()
    assert record["next_owner_name"] == "李娜"
    assert record["issue_ids"] == [issue["id"]]

    moved = client.get(f"/api/v1/issues/{issue['id']}").json()
    assert moved["owner_name"] == "李娜"
    assert moved["status"] == "handed_over"

    closed = client.post(f"/api/v1/shifts/{a['id']}/close")
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "closed"

    listed = client.get(f"/api/v1/events/{event.id}/handovers").json()["items"]
    assert listed[0]["issue_ids"] == [issue["id"]]