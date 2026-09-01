import hashlib
import os
import tempfile
from pathlib import Path

from fastapi import UploadFile

CHUNK_SIZE = 64 * 1024


class UploadTooLargeError(Exception):
    def __init__(self, bytes_read: int) -> None:
        self.bytes_read = bytes_read
        super().__init__(f"upload exceeded cap after {bytes_read} bytes")


async def stream_upload_to_temp_file(
    upload: UploadFile, *, max_bytes: int, tmp_dir: Path
) -> tuple[Path, int, str]:
    """Streams `upload` to a temp file in fixed-size chunks — never reads
    the whole body into memory — enforcing `max_bytes` as it goes and
    hashing simultaneously. Returns (temp_path, size_bytes, sha256_hex).
    The temp file is deleted and the error re-raised if the cap is
    exceeded or any other error occurs."""
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=tmp_dir)
    tmp_path = Path(tmp_name)
    hasher = hashlib.sha256()
    total = 0

    try:
        with os.fdopen(fd, "wb") as f:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise UploadTooLargeError(total)
                hasher.update(chunk)
                f.write(chunk)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return tmp_path, total, hasher.hexdigest()
