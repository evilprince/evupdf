"""Embedded images are saved once and recorded beside the appraisal."""

from pathlib import Path

import pymupdf
from tests.pdf_factory import write_image_only_pdf

from evupdf import PDFExtractor


def test_a_unique_image_is_saved_with_its_page(tmp_path: Path) -> None:
    source = write_image_only_pdf(tmp_path / "photo.pdf")
    output_path = tmp_path / "images"

    records = PDFExtractor().extract_images(source, output_path)

    assert len(records) == 1
    record = records[0]
    assert record["page"] == 1
    assert record["pages"] == [1]
    assert record["width"] == 8
    assert record["height"] == 8
    assert record["path"] == (output_path / Path(record["path"]).name).as_posix()
    assert Path(record["path"]).is_file()
    assert Path(record["path"]).stat().st_size > 0


def test_a_repeated_image_is_stored_once(tmp_path: Path) -> None:
    source = tmp_path / "banner.pdf"
    document = pymupdf.open()
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 4, 6), 0)
    pixmap.clear_with(40)
    try:
        for _ in range(2):
            page = document.new_page()
            page.insert_image(pymupdf.Rect(72, 72, 144, 144), pixmap=pixmap)
        document.save(source)
    finally:
        document.close()

    output_path = tmp_path / "report" / "images"
    records = PDFExtractor().extract_images(source, output_path)

    assert len(records) == 1
    assert records[0]["page"] == 1
    assert records[0]["pages"] == [1, 2]
    assert records[0]["width"] == 4
    assert records[0]["height"] == 6
    name = Path(records[0]["path"]).name
    assert records[0]["path"] == (output_path / name).as_posix()
    assert name in {"page-1-1.png", "page-1-1.jpg"}
    assert Path(records[0]["path"]).is_file()
    assert len(list(output_path.iterdir())) == 1
