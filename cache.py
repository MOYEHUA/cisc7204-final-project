"""Small in-memory cache keyed on the file identity.

The key contains the path, the size and the modification time, so editing a
file invalidates its entry without hashing the file on every interaction.
SHA-256 is recorded once per run by :mod:`hotel_analysis.pipeline`, never here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Generic, TypeVar

Cached = TypeVar("Cached")


@dataclass(frozen=True)
class FileKey:
    path: str
    size_bytes: int
    modified_ns: int


def file_key(path: Path | str) -> FileKey:
    resolved = Path(path).resolve()
    stat = resolved.stat()
    return FileKey(
        path=str(resolved),
        size_bytes=stat.st_size,
        modified_ns=stat.st_mtime_ns,
    )


class FrameCache(Generic[Cached]):
    """Minimal cache: one entry per file identity."""

    def __init__(self) -> None:
        self._entries: dict[FileKey, Cached] = {}
        self.hits = 0
        self.misses = 0

    def clear(self) -> None:
        self._entries.clear()
        self.hits = 0
        self.misses = 0

    def get_or_load(self, path: Path | str, loader: Callable[[Path], Cached]) -> Cached:
        key = file_key(path)
        if key in self._entries:
            self.hits += 1
            return self._entries[key]
        self.misses += 1
        value = loader(Path(key.path))
        self._entries[key] = value
        return value

    def __len__(self) -> int:
        return len(self._entries)
