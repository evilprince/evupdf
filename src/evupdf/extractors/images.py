"""Save unique embedded images from a digital PDF."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from evupdf.exceptions import EncryptedPDFError

_SUFFIXES = {"jpeg": "jpg", "jpg": "jpg", "png": "png", "jp2": "jp2", "webp": "webp"}


def save_embedded_images(
    path: Path,
    output_path: Path,
    *,
    password: str | None = None,
) -> list[dict[str, Any]]:
    """Write each distinct embedded image once and return ``imageExtracted`` records.

    ``output_path`` is the directory supplied with the PDF. A picture repeated
    on several pages, such as a letterhead, is stored as one file. ``pages``
    lists every page where it appears. ``path`` is that output directory plus
    the file name.
    """

    output_path.mkdir(parents=True, exist_ok=True)
    document = pymupdf.open(path)
    try:
        if document.needs_pass and (password is None or not document.authenticate(password)):
            raise EncryptedPDFError(
                f"'{path.name}' is encrypted. Pass the user password to extract_images(), "
                "or export an unprotected copy of the PDF."
            )
        found = _unique_images(document)
    finally:
        document.close()

    records: list[dict[str, Any]] = []
    counts: dict[int, int] = {}
    for image in found:
        first = image["pages"][0]
        counts[first] = counts.get(first, 0) + 1
        name = f"page-{first}-{counts[first]}.{_suffix(image['ext'])}"
        target = output_path / name
        target.write_bytes(image["blob"])
        records.append(
            {
                "page": first,
                "pages": image["pages"],
                "path": target.as_posix(),
                "width": image["width"],
                "height": image["height"],
            }
        )
    return records


def _unique_images(document: pymupdf.Document) -> list[dict[str, Any]]:
    found: dict[int, dict[str, Any]] = {}
    order: list[int] = []
    for number, page in enumerate(document, start=1):
        for image in page.get_images(full=True):
            xref = int(image[0])
            if xref not in found:
                info = document.extract_image(xref)
                blob = info.get("image")
                if not isinstance(blob, (bytes, bytearray)) or not blob:
                    continue
                found[xref] = {
                    "pages": [],
                    "width": int(info["width"]),
                    "height": int(info["height"]),
                    "ext": str(info.get("ext") or "bin"),
                    "blob": bytes(blob),
                }
                order.append(xref)
            pages = found[xref]["pages"]
            if number not in pages:
                pages.append(number)
    return [found[xref] for xref in order]


def _suffix(ext: str) -> str:
    cleaned = ext.lower().lstrip(".")
    return _SUFFIXES.get(cleaned, "bin")
