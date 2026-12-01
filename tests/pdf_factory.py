"""Build small PDFs for tests. Fixtures are generated so the suite stays redistributable."""

from __future__ import annotations

from pathlib import Path

import pymupdf


def write_pdf(
    path: Path,
    pages: list[list[str]],
    *,
    metadata: dict[str, str] | None = None,
    password: str | None = None,
    rotations: dict[int, int] | None = None,
) -> Path:
    """Write a digital PDF. ``pages`` is a list of text lines for each page."""

    document = pymupdf.open()
    try:
        for index, lines in enumerate(pages):
            page = document.new_page()
            y = 72.0
            for line in lines:
                page.insert_text((72, y), line, fontsize=12)
                y += 24
            if rotations and index in rotations:
                page.set_rotation(rotations[index])
        if metadata:
            document.set_metadata(metadata)
        save_options: dict[str, object] = {}
        if password is not None:
            save_options["encryption"] = pymupdf.PDF_ENCRYPT_AES_256
            save_options["owner_pw"] = password
            save_options["user_pw"] = password
        document.save(path, **save_options)
    finally:
        document.close()
    return path


def write_image_only_pdf(path: Path) -> Path:
    """Write a one-page PDF that contains a raster image and no text."""

    document = pymupdf.open()
    try:
        page = document.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), 0)
        pixmap.clear_with(80)
        page.insert_image(pymupdf.Rect(72, 72, 144, 144), pixmap=pixmap)
        document.save(path)
    finally:
        document.close()
    return path
