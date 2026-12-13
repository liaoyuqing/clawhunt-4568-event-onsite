import hashlib
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from .config import get_settings


class AssetStore(ABC):
    """素材文件存储的可替换接口：换对象存储只实现本类，业务代码不动。"""

    @abstractmethod
    def save(self, data: bytes, filename: str) -> tuple[str, str]:
        """返回 (相对路径, sha256)，同名文件不得覆盖。"""

    @abstractmethod
    def read(self, relative_path: str) -> bytes:
        ...


class LocalAssetStore(AssetStore):
    def __init__(self, base_dir: str | None = None) -> None:
        self.base = Path(base_dir or get_settings().asset_store_dir)
        self.base.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, filename: str) -> tuple[str, str]:
        suffix = Path(filename).suffix or ".bin"
        digest = hashlib.sha256(data).hexdigest()
        target = self.base / f"{uuid.uuid4().hex}{suffix}"
        while target.exists():
            target = self.base / f"{uuid.uuid4().hex}{suffix}"
        target.write_bytes(data)
        return target.name, digest

    def read(self, relative_path: str) -> bytes:
        target = (self.base / relative_path).resolve()
        if self.base.resolve() not in target.parents:
            raise ValueError("素材路径越界")
        return target.read_bytes()


def get_store() -> AssetStore:
    return LocalAssetStore()
