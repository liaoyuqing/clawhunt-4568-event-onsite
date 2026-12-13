import os
from functools import lru_cache
from pathlib import Path


class Settings:
    """运行配置全部来自环境变量，代码里不保存任何密钥。"""

    def __init__(self) -> None:
        self.database_url = os.environ.get("DATABASE_URL", "")
        self.db_schema = os.environ.get("DB_SCHEMA", "evt4568")
        base = Path(__file__).resolve().parent.parent
        self.asset_store_dir = os.environ.get("ASSET_STORE_DIR", str(base / "var" / "assets"))
        # EVT-05 人员/团队、EVT-01 活动、EVT-09 鉴权：默认走本单内置桩，配了地址才切远程
        self.evt05_base_url = os.environ.get("EVT05_BASE_URL", "")
        self.evt01_base_url = os.environ.get("EVT01_BASE_URL", "")
        self.evt09_base_url = os.environ.get("EVT09_BASE_URL", "")
        self.evt07_base_url = os.environ.get("EVT07_BASE_URL", "")

    @property
    def people_from_evt05(self) -> bool:
        return bool(self.evt05_base_url)

    @property
    def auth_from_evt09(self) -> bool:
        return bool(self.evt09_base_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
