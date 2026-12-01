# Extraction

`PDFExtractor.extract(path)` runs these steps:

1. Check that the path exists, is a file, ends in `.pdf`, is within the size limit, and contains a `%PDF` marker in the first 1024 bytes.
2. Hash the file with SHA-256.
3. Open it with PyMuPDF. Encrypted files must be opened with `password`.
4. Reject the document when `page_count` is over the configured limit.
5. Copy metadata. Empty strings become `null`. Recognized PDF dates become ISO 8601.
6. Read text blocks and bounding boxes from each page.
7. Flag pages whose visible text is below `ocr_min_text_chars`.

A failure while reading one page does not discard the other pages. That page is returned with no blocks, `ocr_recommended` set, and a `page_extraction_failed` warning.

## Coordinates

Values are PDF points on the displayed page, after rotation:

- origin: top-left
- x: increases to the right
- y: increases downward
- box: `[x0, y0, x1, y1]`
- `width` and `height`: `page.rect` from PyMuPDF, in the same space

`reading_order` is the order PyMuPDF returned the blocks. It is not a column-aware reading order.

## OCR recommendation

`ocr_recommended` is true when the page's extracted text has fewer non-whitespace characters than `ocr_min_text_chars`. Image-only and blank pages are flagged. A page of real text that happens to be very short is flagged too. The warning code is `ocr_recommended`. This version does not call Tesseract or any other OCR engine.

## Warning codes

| Code | Meaning |
| --- | --- |
| `ocr_recommended` | The page has little or no native text. |
| `page_extraction_failed` | Geometry or text for that page could not be read. |
| `page_dimension_exceeded` | The page is larger than `max_page_dimension_points`. Text was not extracted. |
| `metadata_unavailable` | The document information dictionary could not be read. |

Warnings are objects with `code`, `message`, and an optional `page_number`.
