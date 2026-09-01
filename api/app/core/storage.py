"""Storage backend abstraction. `LocalStorageBackend` writes to disk under
STORAGE_LOCAL_PATH; `S3Backend` is an unimplemented stub so that switching to
object storage later is a `STORAGE_BACKEND=s3` config change, not a rewrite
of every caller.
"""

import asyncio
import shutil
from pathlib import Path
from typing import BinaryIO, Protocol

from app.core.config import get_settings


class StorageBackend(Protocol):
    async def save(self, key: str, source_path: Path) -> None:
        """Move a local temp file into permanent storage under `key`."""
        ...

    async def open_read(self, key: str) -> BinaryIO:
        """Open a stored object for reading (e.g. to stream back to a client)."""
        ...


class LocalStorageBackend:
    def __init__(self, base_path: Path) -> None:
        self._base_path = base_path

    def _resolve(self, key: str) -> Path:
        # Storage keys are always server-generated (leads/{uuid}/{uuid}.{ext})
        # and never derived from client input, so this can't actually be
        # tricked into escaping the base path — checked anyway as defense
        # in depth against a future caller passing an unsanitized key.
        base = self._base_path.resolve()
        path = (base / key).resolve()
        if base not in path.parents:
            raise ValueError(f"storage key escapes base path: {key!r}")
        return path

    async def save(self, key: str, source_path: Path) -> None:
        def _move() -> None:
            dest = self._resolve(key)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source_path), str(dest))

        await asyncio.to_thread(_move)

    async def open_read(self, key: str) -> BinaryIO:
        def _open() -> BinaryIO:
            return open(self._resolve(key), "rb")

        return await asyncio.to_thread(_open)


class S3Backend:
    """Stub. Not implemented — out of scope for this assessment (local disk
    is sufficient). Exists to prove the `StorageBackend` protocol is the only
    thing callers depend on, so a real S3/R2 implementation slots in behind
    `STORAGE_BACKEND=s3` with no changes elsewhere."""

    def __init__(self, bucket: str) -> None:
        self._bucket = bucket

    async def save(self, key: str, source_path: Path) -> None:
        raise NotImplementedError("S3Backend is a stub; set STORAGE_BACKEND=local")

    async def open_read(self, key: str) -> BinaryIO:
        raise NotImplementedError("S3Backend is a stub; set STORAGE_BACKEND=local")


def get_storage_backend() -> StorageBackend:
    settings = get_settings()
    if settings.storage_backend == "local":
        return LocalStorageBackend(settings.storage_local_path)
    return S3Backend(bucket="not-configured")
