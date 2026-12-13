"""AC2 群二维码换新后两张海报进影响清单，逐份处置后清单关闭，旧图仍可按原版本查看。

断言清单：
1. 发布新版本后，引用旧版本的两张海报都出现在 items；
2. 逐份选择 reissue/reprint 后 status=closed、open_count=0；
3. 旧版本 GET 200 且 sha256 与发布前一致，文件字节不变；
4. 同一素材被同一海报引用两次只计一条。
"""

from conftest import add_version, create_event, make_asset, review


def _reference(client, asset_id, version_id, name, ref_id, ref_type="poster"):
    resp = client.post(
        f"/api/v1/assets/{asset_id}/references",
        json={
            "asset_version_id": version_id,
            "ref_type": ref_type,
            "ref_id": ref_id,
            "ref_name": name,
            "published": True,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_qr_replacement_impact_and_close(client, db):
    event = create_event(db)
    asset = make_asset(client, event.id, name="活动群二维码")
    v1 = add_version(client, asset["id"], "QR-CODE-V1")
    review(client, v1["id"], "approved")
    publish1 = client.post(
        f"/api/v1/assets/{asset['id']}/publish", params={"version_id": v1["id"]}
    )
    assert publish1.status_code == 200, publish1.text

    _reference(client, asset["id"], v1["id"], "主视觉海报 A", "poster-a")
    _reference(client, asset["id"], v1["id"], "签到引导海报 B", "poster-b")
    # 同一海报重复登记同一版本，只应计一条
    _reference(client, asset["id"], v1["id"], "主视觉海报 A", "poster-a")

    old_file = client.get(f"/api/v1/assets/{asset['id']}/versions/1/file")
    assert old_file.status_code == 200
    old_sha = old_file.headers["x-content-sha256"]
    assert old_file.content == b"QR-CODE-V1"

    v2 = add_version(client, asset["id"], "QR-CODE-V2")
    review(client, v2["id"], "approved")
    publish2 = client.post(
        f"/api/v1/assets/{asset['id']}/publish", params={"version_id": v2["id"]}
    )
    assert publish2.status_code == 200, publish2.text
    assert publish2.json()["impact_created"] == 2

    impact = client.get(f"/api/v1/assets/{asset['id']}/impact").json()
    assert impact["status"] == "open"
    assert impact["open_count"] == 2
    assert {item["ref_name"] for item in impact["items"]} == {"主视觉海报 A", "签到引导海报 B"}
    assert all(item["referenced_version_no"] == 1 for item in impact["items"])
    assert all(item["current_version_no"] == 2 for item in impact["items"])

    for item, decision in zip(impact["items"], ["reissue", "reprint"]):
        resp = client.patch(
            f"/api/v1/impact-items/{item['id']}", json={"decision": decision}
        )
        assert resp.status_code == 200, resp.text
    closed = client.get(f"/api/v1/assets/{asset['id']}/impact").json()
    assert closed["status"] == "closed"
    assert closed["open_count"] == 0

    old_version = client.get(f"/api/v1/assets/{asset['id']}/versions/1").json()
    assert old_version["sha256"] == old_sha
    old_file_again = client.get(f"/api/v1/assets/{asset['id']}/versions/1/file")
    assert old_file_again.status_code == 200
    assert old_file_again.headers["x-content-sha256"] == old_sha
    assert old_file_again.content == b"QR-CODE-V1"


def test_draft_decision_notifies_evt07(client, db):
    event = create_event(db)
    asset = make_asset(client, event.id, name="群二维码", kind="qrcode")
    v1 = add_version(client, asset["id"], "QR-1")
    review(client, v1["id"], "approved")
    client.post(f"/api/v1/assets/{asset['id']}/publish", params={"version_id": v1["id"]})
    _reference(client, asset["id"], v1["id"], "公众号待发布稿", "draft-1", ref_type="draft")
    v2 = add_version(client, asset["id"], "QR-2")
    review(client, v2["id"], "approved")
    client.post(f"/api/v1/assets/{asset['id']}/publish", params={"version_id": v2["id"]})
    item = client.get(f"/api/v1/assets/{asset['id']}/impact").json()["items"][0]
    client.patch(f"/api/v1/impact-items/{item['id']}", json={"decision": "reissue"})

    from sqlalchemy import select
    from app.models import OutboxEvent

    outbox = list(db.scalars(select(OutboxEvent)))
    assert outbox
    assert outbox[0].topic == "evt07.draft_impact_decided"
    assert outbox[0].payload["draft_ref_id"] == "draft-1"
