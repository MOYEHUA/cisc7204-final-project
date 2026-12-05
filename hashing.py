"""Read-only input verification helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .errors import InputError

CHUNK_SIZE = 1 << 20


def sha256_file(path: Path | str) -> str:
    """Return the SHA-256 of the whole file, streamed in 1 MiB chunks.

    The file is opened read-only; nothing is written back to it.
    """

    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_file(path: Path | str) -> Path:
    """Return *path* as a Path, raising InputError when it is not a file."""

    resolved = Path(path)
    if not resolved.exists():
        raise InputError(
            f"Input file not found: {resolved}. "
            "Place the source files in the dataset directory above the project, "
            "or pass --data-dir pointing at the directory that contains them."
        )
    if not resolved.is_file():
        raise InputError(f"Input path is not a regular file: {resolved}")
    if resolved.stat().st_size == 0:
        raise InputError(f"Input file is empty: {resolved}")
    return resolved


def file_fingerprint(path: Path | str) -> dict:
    """Path, size and SHA-256 in one record, without modifying the file."""

    resolved = Path(path)
    stat = resolved.stat()
    return {
        "path": str(resolved),
        "size_bytes": stat.st_size,
        "sha256": sha256_file(resolved),
        "modified_time": stat.st_mtime,
    }
