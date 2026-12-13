# 与其它 EVT 工单的对接点

本服务把“活动主数据、人员、发布、鉴权”当作外部能力，自己只负责现场执行域：岗位班次、物料与保管、试播、现场问题、素材版本与替换影响。所有跨单引用都保留 id 字段，不复制外部主数据。

## 数据边界

| 外部域 | 本单用法 | 落地 |
| --- | --- | --- |
| EVT-01 活动 | `event_id` 外键式引用；活动名、时区、起止时间本地只读缓存 | `event` 表 |
| EVT-03 区域 / 场次 | `area_id`、`session_id` 引用；区域名冗余存 `issue.area_name` 以便问题列表不联表 | `area`、`session` 表 |
| EVT-05 人员 / 团队 | 排班、问题负责人、物料保管人都引用 `person_id`；默认读本单 `person` 表 | `app/ports.py::PeoplePort` |
| EVT-07 内容发布 | 影响清单决策写 outbox，由 EVT-07 消费后更新物料/海报 | `outbox_event`，topic `evt07.draft_impact_decided` |
| EVT-09 鉴权 | 网关注入 `X-Actor-Id`，服务端只做“有没有这个人”的校验 | `app/deps.py::get_actor` |

## 接口契约（前缀 /api/v1）

### 只读基础数据

- `GET /events`、`GET /events/{id}`
- `GET /events/{id}/people`、`GET /events/{id}/areas`

### 物料与保管（AC1、AC5）

- `GET /events/{id}/materials?view=purchase`：只返回 `provider_type=organizer_stock`，选手自备/合作方提供不出现。
- `GET /events/{id}/materials?view=setup`：全量；`provider_type` 为空时进 `warnings`，提示补齐来源。
- `POST /events/{id}/materials`：`provider_type` 可空；空值即“未确认来源”，不默认算自购。
- `POST /materials/{id}/custody`：body `{to_keeper_id, note}`，写 `custody_log`（from/to/at/note），同时更新 `material.keeper_id`。
- `GET /materials/{id}/custody`：当前保管人 + 全量交接记录。
- `POST /events/{id}/device-checks`：body `{material_id, round, result: ok|missing|abnormal, note}`；`missing|abnormal` 时同一事务内建 `issue`，`area_name` 取物料位置，`owner_id` 取当前保管人；`(material_id,event_id,round)` 唯一，重复提交返回已有记录与同一问题。
- `GET /devices/{event_id}`：设备清单 + 最近一次试播结果与未关闭问题。

### 岗位与交接（AC4、AC6）

- `GET /events/{id}/shifts`：`items[]` 含已排人；`gaps[]` 按班次给出 `required_count/assigned_count/missing`。
- `POST /events/{id}/shifts`、`POST /shifts/{id}/assignments`：同一人时间区间半开重叠返回 409 `shift_overlap`，`conflicts[]` 给出冲突班次；首尾相接（12:00 结束、12:00 开始）不算重叠。
- `POST /shifts/{id}/swap`：写 `swap_log`（from/to/at/reason），保留任务与接手人。
- `GET /shifts/{id}/swaps`、`GET /me/shifts?person_id=`：手机端看本人任务、接手人、已换出记录。
- `POST /shifts/{id}/handover`：把当前班未解决事项转给下一班，`issue.owner_id` 改为接手人、状态 `handed_over`，写 `handover`。
- `POST /shifts/{id}/close`：仍有未交接的未解决事项时 409 `handover_required`，`issue_ids` 列出阻塞项。

### 现场问题（AC6）

- `GET /events/{id}/issues?view=workbench`：`urgent` 置顶，最多 5 条 `pinned`，并返回 `counts {total, urgent, open}`。
- `POST /issues/{id}/complete`：必须同时给 `measures` 与 `confirmed_by`，缺项 422 `completion_required`，`missing[]` 指明字段。

### 素材与影响（AC2、AC3）

- `POST /events/{id}/assets`、`GET /events/{id}/assets`。
- `POST /assets/{id}/versions`：只追加 `version_no+1`，旧行不改。
- `POST /asset-versions/{id}/review`：`approved|rejected`，记审核人与时间。
- `POST /assets/{id}/publish`：发布指定版本；对每条引用旧版本的 `asset_reference` 建 `impact_item`，返回 `impact_created`。
- `GET /assets/{id}/impact`：清单按当前版本聚合，全部 `reissue|reprint|void` 后状态 `closed`。
- `PATCH /impact-items/{id}`：决策 `reissue|reprint|void`，写处理人/时间；`reissue` 同时向 outbox 写主题 `evt07.draft_impact_decided`。
- `GET /assets/{id}/versions/{no}`、`.../file`：旧版元数据与原始字节，响应头带 `X-Content-Sha256`、`X-Version-No`。
- `GET /assets/versions?usable_for=benefit`：只返回 approved，未审版本不出现。
- `POST /benefits/{id}/delivery-asset`：body `{asset_version_id}`，非 approved 422 `asset_not_approved`，不存在 404 `asset_version_not_found`。

### 汇总（供 EVT-10）

- `GET /events/{id}/summary`：
  `shifts_total`、`gaps[]`（每班缺几人）、`unresolved_issues`、`urgent_unresolved`、`blockers[]`（紧急未解决，含 `issue_id/area/title`）、`pending_handovers`。

## 接口桩替换方式

1. 人员：设置 `EVT05_BASE_URL` 后，`PeoplePort` 可切到远程；本单所有写接口仍只落 `person_id`。
2. 鉴权：设置 `EVT09_BASE_URL` 后由网关校验令牌并注入 `X-Actor-Id`；本服务不解析密码、不签发 token。
3. 发布：`outbox_event` 只追加，不在这里调用 EVT-07 的 HTTP 接口；EVT-07 按 `topic` 拉取即可，失败可重放。
4. 活动/区域：如 EVT-01/03 提供只读接口，可在 `ports.py` 增加对应 client，路由层不改。

## 失败与幂等约定

- 错误体统一 `{code, message, ...extra}`；`extra` 平铺，例如 `issue_ids`、`conflicts`、`missing`。
- 试播按 `(material_id,event_id,round)` 幂等；重复提交不重复建问题。
- 素材版本不可覆盖；同版本重复发布只影响一次（已有 impact 的不重复建）。
- 跨班交接后问题状态为 `handed_over`，仍计入未解决，直到下一班完成。
