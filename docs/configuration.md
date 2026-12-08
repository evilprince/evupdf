# Configuration

Pass an `ExtractorConfig` to `PDFExtractor`. There is no JSON config file in this version.

```python
from evupdf import ExtractorConfig, PDFExtractor

config = ExtractorConfig(
    max_file_size_bytes=50 * 1024 * 1024,
    max_page_count=500,
    max_page_dimension_points=14400,
    ocr_min_text_chars=20,
    ocr=True,
    ocr_language="deu+eng",
    ocr_dpi=300,
    preserve_coordinates=True,
)
extractor = PDFExtractor(config)
```

| Field | Default | Effect |
| --- | --- | --- |
| `max_file_size_bytes` | 52428800 | Reject larger files before they are opened. |
| `max_page_count` | 500 | Reject documents with more pages. |
| `max_page_dimension_points` | 14400 | Skip text extraction on a larger page and warn. |
| `ocr_min_text_chars` | 20 | Flag a page with fewer non-whitespace characters. `0` turns the flag off and skips OCR. |
| `ocr` | `True` | Read an image-only page with Tesseract. |
| `ocr_language` | `deu+eng` | Tesseract languages. English is tried when the first language is missing. |
| `ocr_dpi` | 300 | Resolution used to read an image page. |
| `preserve_coordinates` | `True` | Store a bounding box on each text block. |

`extract(..., preserve_coordinates=False)` overrides the config value for one call.

`extract(..., password="...")` supplies the user password for that file only. Passwords are not part of `ExtractorConfig`, and they are not written to the result.

Raw extraction does not read API keys and does not make network calls.

`extract_structured()` is the only call that contacts an agent. Pass the server URL and the issued client token:

```python
PDFExtractor().config("http://127.0.0.1:8080", "issued-client-token")
```

Those two values are the whole connection. The token is sent as a bearer token. It is not written to the result. When `config()` is not called, the same pair is read from `EVUEDIT_SERVER_URL` and `EVUEDIT_CLIENT_TOKEN`. The query limit is `max_query_chars`, default 368640 characters. Details are in [agent-integration.md](agent-integration.md).
