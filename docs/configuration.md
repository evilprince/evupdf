# Configuration

Pass an `ExtractorConfig` to `PDFExtractor`. There is no JSON config file in this version.

```python
from evupdf import ExtractorConfig, PDFExtractor

config = ExtractorConfig(
    max_file_size_bytes=50 * 1024 * 1024,
    max_page_count=500,
    max_page_dimension_points=14400,
    ocr_min_text_chars=20,
    preserve_coordinates=True,
)
extractor = PDFExtractor(config)
```

| Field | Default | Effect |
| --- | --- | --- |
| `max_file_size_bytes` | 52428800 | Reject larger files before they are opened. |
| `max_page_count` | 500 | Reject documents with more pages. |
| `max_page_dimension_points` | 14400 | Skip text extraction on a larger page and warn. |
| `ocr_min_text_chars` | 20 | Flag a page with fewer non-whitespace characters. `0` turns the flag off. |
| `preserve_coordinates` | `True` | Store a bounding box on each text block. |

`extract(..., preserve_coordinates=False)` overrides the config value for one call.

`extract(..., password="...")` supplies the user password for that file only. Passwords are not part of `ExtractorConfig`, and they are not written to the result.

Raw extraction does not read API keys and does not make network calls.
