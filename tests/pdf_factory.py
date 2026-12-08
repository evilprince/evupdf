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


def write_scanned_text_pdf(path: Path, text: str) -> Path:
    """Write a one-page PDF whose only content is a rendered image of ``text``."""

    source = pymupdf.open()
    try:
        page = source.new_page(width=400, height=120)
        page.insert_text((24, 64), text, fontsize=22)
        pixmap = page.get_pixmap(dpi=200)
    finally:
        source.close()

    document = pymupdf.open()
    try:
        page = document.new_page(width=400, height=120)
        page.insert_image(page.rect, pixmap=pixmap)
        document.save(path)
    finally:
        document.close()
    return path


def write_invoice_pdf(path: Path) -> Path:
    """Write a digital invoice with label/value lines and a ruled table."""

    document = pymupdf.open()
    try:
        page = document.new_page()
        page.insert_text((72, 72), "Invoice Number: INV-001")
        page.insert_text((72, 96), "Currency: INR")
        headers = ["Item", "Qty", "Amount"]
        body = [["Laptop", "2", "80000"], ["Mouse", "1", "500"]]
        x0, y0 = 72.0, 140.0
        widths = [160.0, 70.0, 90.0]
        row_height = 22.0
        rows = [headers, *body]
        shape = page.new_shape()
        total_width = sum(widths)
        for index in range(len(rows) + 1):
            y = y0 + index * row_height
            shape.draw_line((x0, y), (x0 + total_width, y))
        x = x0
        for width in [*widths, 0.0]:
            shape.draw_line((x, y0), (x, y0 + row_height * len(rows)))
            x += width
        shape.finish(color=(0, 0, 0), width=0.6)
        shape.commit()
        for row_index, row in enumerate(rows):
            x = x0
            for column, cell in enumerate(row):
                page.insert_text((x + 4, y0 + row_index * row_height + 15), cell, fontsize=10)
                x += widths[column]
        document.save(path)
    finally:
        document.close()
    return path


def write_layout_pdf(path: Path) -> Path:
    """Write pairs without colons and a borderless three-column table."""

    document = pymupdf.open()
    try:
        page = document.new_page()
        page.insert_text((72, 72), "This is a normal sentence with ordinary word spacing.")
        page.insert_text((72, 110), "Name")
        page.insert_text((300, 110), "Ada")
        page.insert_text((72, 134), "City")
        page.insert_text((300, 134), "Pune")
        rows = [("Item", "Qty", "Amount"), ("Laptop", "2", "80000"), ("Mouse", "1", "500")]
        columns = (72, 220, 340)
        y = 200.0
        for row in rows:
            for index, cell in enumerate(row):
                page.insert_text((columns[index], y), cell, fontsize=11)
            y += 22
        document.save(path)
    finally:
        document.close()
    return path


def write_parts_invoice_pdf(path: Path) -> Path:
    """Write a small auto-parts invoice with a ruled line table."""

    document = pymupdf.open()
    try:
        page = document.new_page()
        page.insert_text((72, 72), "Invoice Number: INV-9")
        page.insert_text((72, 96), "Counter: Front desk")
        headers = ["Part No", "Description", "Qty", "MRP", "Bin"]
        body = [["90915-YZZE1", "Oil Filter", "4", "850", "A1"]]
        x0, y0 = 72.0, 140.0
        widths = [110.0, 120.0, 40.0, 50.0, 40.0]
        row_height = 22.0
        rows = [headers, *body]
        shape = page.new_shape()
        total_width = sum(widths)
        for index in range(len(rows) + 1):
            y = y0 + index * row_height
            shape.draw_line((x0, y), (x0 + total_width, y))
        x = x0
        for width in [*widths, 0.0]:
            shape.draw_line((x, y0), (x, y0 + row_height * len(rows)))
            x += width
        shape.finish(color=(0, 0, 0), width=0.6)
        shape.commit()
        for row_index, row in enumerate(rows):
            x = x0
            for column, cell in enumerate(row):
                page.insert_text((x + 3, y0 + row_index * row_height + 15), cell, fontsize=9)
                x += widths[column]
        document.save(path)
    finally:
        document.close()
    return path
