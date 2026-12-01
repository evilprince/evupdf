from __future__ import annotations

import hashlib
from pathlib import Path

from evupdf.utils.hashing import sha256_file


def test_sha256_file_matches_hashlib(tmp_path: Path) -> None:
    path = tmp_path / "sample.bin"
    payload = b"evupdf-hash-check"
    path.write_bytes(payload)

    assert sha256_file(path) == hashlib.sha256(payload).hexdigest()
