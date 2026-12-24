"""Calculs SHA-256 et copie en flux."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

DEFAULT_CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def copy_stream_and_hash(
    source: Path,
    destination: Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> tuple[str, int]:
    digest = hashlib.sha256()
    written = 0
    with Path(source).open("rb") as src, Path(destination).open("wb") as dst:
        while True:
            chunk = src.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
            dst.write(chunk)
            written += len(chunk)
        dst.flush()
        os.fsync(dst.fileno())
    return digest.hexdigest(), written
