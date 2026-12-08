from __future__ import annotations

import pytest
from pydantic import ValidationError

from evupdf.config import ExtractorConfig


def test_defaults_are_positive() -> None:
    config = ExtractorConfig()

    assert config.max_file_size_bytes == 50 * 1024 * 1024
    assert config.max_page_count == 500
    assert config.ocr_min_text_chars == 20
    assert config.ocr is True
    assert config.ocr_language == "deu+eng"
    assert config.ocr_dpi == 300
    assert config.preserve_coordinates is True


def test_rejects_non_positive_limits() -> None:
    with pytest.raises(ValidationError):
        ExtractorConfig(max_file_size_bytes=0)
    with pytest.raises(ValidationError):
        ExtractorConfig(max_page_count=0)
    with pytest.raises(ValidationError):
        ExtractorConfig(ocr_min_text_chars=-1)


def test_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        ExtractorConfig(api_key="nope")  # type: ignore[call-arg]
