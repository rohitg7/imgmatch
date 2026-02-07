import abc
from pathlib import Path

from src.core.config import settings


class ObjectStore(abc.ABC):
    @abc.abstractmethod
    async def save(self, path: str, data: bytes) -> str: ...

    @abc.abstractmethod
    async def get(self, path: str) -> bytes: ...

    @abc.abstractmethod
    async def delete(self, path: str) -> bool: ...

    @abc.abstractmethod
    async def list(self, prefix: str) -> list[str]: ...

    @abc.abstractmethod
    async def exists(self, path: str) -> bool: ...


class LocalFileStorage(ObjectStore):
    def __init__(self, base_path: str | None = None) -> None:
        self.base = Path(base_path or settings.STORAGE_PATH)
        self.base.mkdir(parents=True, exist_ok=True)

    def _resolve(self, path: str) -> Path:
        return self.base / path

    async def save(self, path: str, data: bytes) -> str:
        full = self._resolve(path)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(data)
        return str(full)

    async def get(self, path: str) -> bytes:
        return self._resolve(path).read_bytes()

    async def delete(self, path: str) -> bool:
        target = self._resolve(path)
        if target.exists():
            target.unlink()
            return True
        return False

    async def list(self, prefix: str) -> list[str]:
        base = self._resolve(prefix)
        if not base.exists():
            return []
        return [str(p.relative_to(self.base)) for p in base.rglob("*") if p.is_file()]

    async def exists(self, path: str) -> bool:
        return self._resolve(path).exists()


def get_storage() -> ObjectStore:
    return LocalFileStorage()
