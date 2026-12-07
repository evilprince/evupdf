from evupdf import (
    SCHEMA_VERSION,
    PDFExtractor,
    __author__,
    __email__,
    __version__,
)


def test_public_version_and_schema() -> None:
    assert __version__ == "0.5.2"
    assert __author__ == "Shubham Meena"
    assert __email__ == "shubham.iit17@gmail.com"
    assert SCHEMA_VERSION == "1.0"
    assert PDFExtractor().config.max_page_count == 500
