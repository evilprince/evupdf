from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from evupdf.exceptions import FileValidationError
from evupdf.models import (
    BlockSource,
    DocumentMetadata,
    ExtractionResult,
    Page,
    TextBlock,
)


def _result(page_count: int = 1) -> ExtractionResult:
    pages = [
        Page(
            page_number=number,
            width=595.0,
            height=842.0,
            rotation=0,
            ocr_recommended=False,
            blocks=[
                TextBlock(
                    block_id=f"p{number}_b0",
                    text=f"Page {number}",
                    bbox=(72.0, 60.0, 140.0, 72.0),
                    reading_order=0,
                    source=BlockSource(engine="pymupdf", confidence=None),
                )
            ],
        )
        for number in range(1, page_count + 1)
    ]
    return ExtractionResult(
        document_id="abc123",
        file_name="sample.pdf",
        file_hash="sha256:" + "ab" * 32,
        page_count=page_count,
        metadata=DocumentMetadata(title="Sample"),
        pages=pages,
    )


def test_text_joins_blocks_and_pages() -> None:
    result = _result(page_count=2)

    assert result.pages[0].text == "Page 1"
    assert result.text == "Page 1\n\nPage 2"


def test_json_round_trip_keeps_null_confidence() -> None:
    result = _result()
    restored = ExtractionResult.model_validate_json(result.to_json())

    assert restored == result
    assert restored.to_dict()["pages"][0]["blocks"][0]["source"]["confidence"] is None
    assert "text" not in restored.to_dict()


def test_save_json_writes_utf8(tmp_path: Path) -> None:
    destination = tmp_path / "sample.json"
    _result().save_json(destination)

    assert destination.read_text(encoding="utf-8").rstrip().endswith("}")


def test_save_json_requires_an_existing_directory(tmp_path: Path) -> None:
    with pytest.raises(FileValidationError, match="Output directory does not exist"):
        _result().save_json(tmp_path / "missing" / "sample.json")


def test_page_count_must_match_pages() -> None:
    with pytest.raises(ValidationError, match="page_count"):
        ExtractionResult(
            document_id="abc123",
            file_name="sample.pdf",
            file_hash="sha256:abc",
            page_count=2,
            metadata=DocumentMetadata(),
            pages=[],
        )


def test_page_numbers_must_be_contiguous() -> None:
    page = Page(
        page_number=2,
        width=1,
        height=1,
        rotation=0,
        ocr_recommended=False,
    )
    with pytest.raises(ValidationError, match="Page numbers"):
        ExtractionResult(
            document_id="abc123",
            file_name="sample.pdf",
            file_hash="sha256:abc",
            page_count=1,
            metadata=DocumentMetadata(),
            pages=[page],
        )
