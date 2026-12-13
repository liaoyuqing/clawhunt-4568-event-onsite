"""AC3 只有审核通过的素材版本能作为品牌权益交付凭证。

断言清单：
1. approved 版本出现在 usable_for=benefit 查询结果，并写回权益；
2. pending_review 版本查不到，写权益回 422 asset_not_approved；
3. rejected 版本写权益回 422；
4. 不存在的版本回 404 asset_version_not_found。
"""

import uuid

from conftest import add_version, create_benefit, create_event, make_asset, review


def test_benefit_delivery_requires_approved(client, db):
    event = create_event(db)
    asset = make_asset(client, event.id, name="主赞助权益交付图", kind="poster")
    approved = add_version(client, asset["id"], "PROOF-V1")
    review(client, approved["id"], "approved")
    pending = add_version(client, asset["id"], "PROOF-V2")
    review(client, pending["id"], "pending_review")
    rejected = add_version(client, asset["id"], "PROOF-V3")
    review(client, rejected["id"], "rejected")

    usable = client.get(
        "/api/v1/assets/versions", params={"usable_for": "benefit", "event_id": str(event.id)}
    ).json()
    ids = [item["id"] for item in usable["items"]]
    assert approved["id"] in ids
    assert pending["id"] not in ids
    assert rejected["id"] not in ids

    benefit = create_benefit(db, event.id)
    ok = client.post(
        f"/api/v1/benefits/{benefit.id}/delivery-asset",
        json={"asset_version_id": approved["id"]},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["delivery_asset_version_id"] == approved["id"]
    assert ok.json()["delivery_asset_version_no"] == 1

    back = client.get(f"/api/v1/benefits/{benefit.id}").json()
    assert back["delivery_asset_version_id"] == approved["id"]

    bad = client.post(
        f"/api/v1/benefits/{benefit.id}/delivery-asset",
        json={"asset_version_id": pending["id"]},
    )
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "asset_not_approved"

    denied = client.post(
        f"/api/v1/benefits/{benefit.id}/delivery-asset",
        json={"asset_version_id": rejected["id"]},
    )
    assert denied.status_code == 422
    assert denied.json()["detail"]["code"] == "asset_not_approved"

    missing = client.post(
        f"/api/v1/benefits/{benefit.id}/delivery-asset",
        json={"asset_version_id": str(uuid.uuid4())},
    )
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "asset_version_not_found"
