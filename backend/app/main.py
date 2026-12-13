from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .routers import assets, events, issues, materials, shifts, summary

app = FastAPI(
    title="EVT-06 现场岗位、物料、现场问题与素材库",
    version="1.0.0",
    description="线下活动管理系统 EVT-06 工单：岗位班次、物料两张清单、现场问题、素材版本与替换影响清单。",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

API = "/api/v1"
app.include_router(events.router, prefix=API)
app.include_router(materials.router, prefix=API)
app.include_router(shifts.router, prefix=API)
app.include_router(issues.router, prefix=API)
app.include_router(assets.router, prefix=API)
app.include_router(summary.router, prefix=API)


@app.get("/health")
def health():
    return {"status": "ok", "schema": get_settings().db_schema, "service": "evt06"}


@app.get("/api/v1/meta/integration")
def integration():
    settings = get_settings()
    return {
        "ports": {
            "evt01_event": "stub" if not settings.evt01_base_url else "remote",
            "evt03_area_session": "local_table",
            "evt05_people": "stub" if not settings.people_from_evt05 else "remote",
            "evt07_post": "outbox",
            "evt09_auth": "stub" if not settings.auth_from_evt09 else "remote",
        },
        "asset_store": "local_dir",
        "schema": settings.db_schema,
    }


static_dir = Path(__file__).resolve().parent / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="console")