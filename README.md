# EVT-06 线下活动现场执行台（现场岗位 · 物料 · 问题 · 素材替换影响）

本仓库是 ClawHunt EVT-06/10 工单的可运行实现：FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL 16 后端，React + TypeScript 前端（简体中文）。同一套接口同时服务桌面执行台与 375px 手机竖屏现场页。

## 功能与验收条件对应

| 验收条件 | 实现落点 | 页面 |
| --- | --- | --- |
| AC1 选手自备物料不进采购清单、可在布展核对表查看 | `GET /materials?view=purchase` 只返回 `organizer_stock`；`view=setup` 返回全量并给出未分类提醒 | 物料 · 采购清单 / 布展核对表 |
| AC2 素材换版生成替换影响清单，逐份决策后关闭，旧版仍可下载 | `POST /assets/{id}/publish` 给引用旧版本的每份物料建 `impact_item`；`PATCH /impact-items/{id}` 记 reissue/reprint/void；`GET /assets/{id}/versions/{no}/file` | 素材库 / 替换影响清单 |
| AC3 只有审核通过的版本可作权益交付凭证 | `GET /assets/versions?usable_for=benefit` 只列 approved；`POST /benefits/{id}/delivery-asset` 复核，未审 422 `asset_not_approved` | 素材库（审核、权益交付） |
| AC4 缺岗、同人重叠、换班留痕、手机看本人任务 | `GET /events/{id}/shifts` 返 `gaps`；排班重叠 409 `shift_overlap`；换班写 `swap_log`；`GET /me/shifts` 返本人任务与接手人 | 岗位排班 / 手机「我的班次」 |
| AC5 试播缺件自动建带区域与负责人的现场问题；保管人变更留痕 | `POST /events/{id}/device-checks`；`POST /materials/{id}/custody` | 手机「试播勾选」/ 物料 |
| AC6 紧急问题置顶、完成需措施与确认人、未解决交接下一班 | `GET /issues?view=workbench`；`POST /issues/{id}/complete`；`POST /shifts/{id}/handover`、`POST /shifts/{id}/close` | 现场问题 / 手机工作台 |
| AC7 手机竖屏三页可用 | `/#/m/shifts`、`/#/m/devices`、`/#/m/issues` | 手机底栏 |

另有汇总接口 `GET /events/{id}/summary`，返回到岗缺口、未解决/紧急问题数与阻塞项，供 EVT-10 总控大屏直接消费。

## 目录

```
backend/
  app/             FastAPI 应用（models、routers、store、seed）
  migrations/      Alembic 迁移，表 schema 由 DB_SCHEMA 决定（默认 evt4568）
  tests/           pytest，连真实 PostgreSQL 16，每个用例独立事务/清表
frontend/          Vite + React 18 + TypeScript，HashRouter
docs/INTEGRATION.md  与 EVT-01/03/05/07/09 的对接点、接口桩与替换方式
docs/screenshots/    12 张桌面与 375px 手机竖屏实测截图（说明见其中 README）
```

## 运行环境

- Python 3.11+
- Node.js 20+（仅构建前端）
- PostgreSQL 16，建议独立 schema，避免与同库其它工单共用 public

## 后端启动

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 数据库连接：把 <user>/<password>/<host>/<port>/<db> 换成实际值；schema 用独立值
export DATABASE_URL='postgresql+psycopg://<user>:<password>@<host>:<port>/<db>?options=-csearch_path%3D<schema>'
export DB_SCHEMA='<schema>'

python -c "from app.db import ensure_schema; ensure_schema()"
alembic upgrade head
python -m app.seed --fixture evt06_demo --reset
uvicorn app.main:app --host <bind-host> --port 8000
```

打开 `http://<host>:8000/` 是执行台（前端已随仓库提供构建产物），`/docs` 是 OpenAPI。`GET /health` 用于探活。

## 前端开发与构建

```bash
cd frontend
npm ci            # 使用随仓库提交的 package-lock.json；也可 npm install
npm run build     # tsc --noEmit && vite build，产物直接写入 backend/app/static
```

开发模式 `npm run dev` 时，Vite 把 `/api` 与 `/health` 代理到 `VITE_API_TARGET`（缺省指向本机后端）。修改 `vite.config.ts` 或设置该变量即可指向其它后端。

## 测试

测试必须连 PostgreSQL 16，且必须指向独立 schema；不要用 SQLite 替代（部分并发/唯一约束语义不同）。

```bash
cd backend
export DATABASE_URL='postgresql+psycopg://<user>:<password>@<host>:<port>/<db>?options=-csearch_path%3D<schema>'
export DB_SCHEMA='<schema>'
pytest -q tests
```

覆盖文件：`test_material_views.py`（两张物料清单）、`test_impact_list.py`（换版影响清单与旧版读取）、`test_asset_status.py`（审核门禁与权益交付）、`test_shift.py`（缺口、重叠、换班、交接关闭）、`test_device_check.py`（试播缺件建问题）、`test_custody.py`（保管人变更留痕）、`test_issue_flow.py`（手机工作台、完成校验、交接）、`test_summary.py`（汇总口径）。

## 数据与素材存储

- 素材文件默认写 `backend/var/assets/`，可用 `ASSET_STORE_DIR` 指向挂载盘或对象存储同步目录；`LocalAssetStore` 写入前算 sha256，同名不覆盖，新版本新文件。
- 换版只追加 `asset_version.version_no`，不更新旧行；旧版本文件与 sha256 永久保留，因此影响清单可以追溯到“当时那张图”。
- 迁移只创建 `DB_SCHEMA` 指定 schema 内的表（`evt4568` 默认），不写 public。`app/models.py` 的 SQLAlchemy 元数据、Alembic 迁移与 pytest 清表共用同一个 `DB_SCHEMA`，换名会在新 schema 真实建表；`DATABASE_URL` 的 `search_path` 应与 `DB_SCHEMA` 一致。

## 与其它 EVT 工单的对接

详见 `docs/INTEGRATION.md`。要点：

- EVT-01 活动、EVT-03 区域/场次：本单只读引用，表中保留 `event_id/area_id/session_id`，不重复建活动主数据。
- EVT-05 人员：`app/ports.py` 的 `PeoplePort` 是桩，默认读本单 `person` 表；配置 `EVT05_BASE_URL` 后可切远程。
- EVT-07 内容发布：影响清单决策写入 `outbox_event`（topic `evt07.draft_impact_decided`），由 EVT-07 消费，不在本单直接发帖。
- EVT-09 鉴权：`X-Actor-Id` 头由网关注入；未接网关时按 `app/deps.py` 的桩处理，不信任客户端自报角色。

## 接口桩与已知边界

- 鉴权为桩：生产必须由 EVT-09 网关覆盖 `X-Actor-Id`，本服务不自行签发令牌。
- 通知为桩：紧急问题只在工作台置顶，不直接发短信/IM；需要时由 EVT-07/通知服务消费 outbox。
- 素材审核人目前是自由文本；接 EVT-05 后可换成人员 id 并做权限校验。
- 分页为简化实现，演示数据量下全量返回；接入真实活动时按 `limit/offset` 扩展。

## 演示数据

`python -m app.seed --fixture evt06_demo --reset` 会清空本 schema 的业务表并写入一场虚构活动：6 名人员、3 个班次（开场技术值守缺 1 人）、5 件物料（含 2 台设备）、1 个已审核群二维码及 2 张引用它的海报、1 个权益交付素材、2 条现场问题（1 条紧急）。重复执行可复位演示状态。