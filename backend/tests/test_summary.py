"""汇总接口：到岗缺口、未解决现场问题数、紧急问题阻塞项。"""

from conftest import assign, create_event, create_issue, create_person, create_shift


def test_event_summary_blockers(client, db):
    event = create_event(db)
    p1 = create_person(db, event.id, "张伟")
    p2 = create_person(db, event.id, "李娜")
    shift = create_shift(client, event.id, "开场技术值守", required=2)
    assign(client, shift["id"], p1.id)
    urgent = create_issue(client, event.id, "主舞台断电", severity="urgent", owner=p1.id, area_name="主舞台")
    normal = create_issue(client, event.id, "指示牌歪了", owner=p2.id)
    resolved = create_issue(client, event.id, "已修复的问题", owner=p2.id)
    client.post(
        f"/api/v1/issues/{resolved['id']}/complete",
        json={"measures": "已复位", "confirmed_by": "赵敏"},
    )

    data = client.get(f"/api/v1/events/{event.id}/summary").json()
    assert data["shifts_total"] == 1
    assert data["gaps"][0]["missing"] == 1
    assert data["gaps"][0]["shift_id"] == shift["id"]
    assert data["unresolved_issues"] == 2
    assert data["urgent_unresolved"] == 1
    assert [item["issue_id"] for item in data["blockers"]] == [urgent["id"]]
    assert data["blockers"][0]["area"] == "主舞台"
    assert data["pending_handovers"] == 0
