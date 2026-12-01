from __future__ import annotations

from evupdf.utils.dates import normalize_pdf_date


def test_parses_utc_pdf_date() -> None:
    assert normalize_pdf_date("D:20240115103000Z") == "2024-01-15T10:30:00+00:00"


def test_parses_numeric_and_quoted_offsets() -> None:
    assert normalize_pdf_date("D:20240115103000+0530") == "2024-01-15T10:30:00+05:30"
    assert normalize_pdf_date("D:20240115103000-08'00'") == "2024-01-15T10:30:00-08:00"


def test_parses_date_without_inventing_a_time_or_timezone() -> None:
    assert normalize_pdf_date("D:20240115") == "2024-01-15"
    assert normalize_pdf_date("20240601120000") == "2024-06-01T12:00:00"


def test_blank_values_are_none() -> None:
    assert normalize_pdf_date(None) is None
    assert normalize_pdf_date("   ") is None


def test_unparseable_values_are_preserved() -> None:
    assert normalize_pdf_date("not-a-date") == "not-a-date"
    assert normalize_pdf_date("D:20241301") == "D:20241301"
    assert normalize_pdf_date("D:20240230") == "D:20240230"
    assert normalize_pdf_date("D:20240115109900Z") == "D:20240115109900Z"
