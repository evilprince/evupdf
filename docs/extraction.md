# Extraction

`PDFExtractor.extract(path)` runs these steps:

1. Check that the path exists, is a file, ends in `.pdf`, is within the size limit, and contains a `%PDF` marker in the first 1024 bytes.
2. Hash the file with SHA-256.
3. Open it with PyMuPDF. Encrypted files must be opened with `password`.
4. Reject the document when `page_count` is over the configured limit.
5. Copy metadata. Empty strings become `null`. Recognized PDF dates become ISO 8601.
6. Read text blocks and bounding boxes from each page.
7. When a page is below `ocr_min_text_chars` and contains an image, read that image with Tesseract.
8. Flag a page that still has too little text.

A failure while reading one page does not discard the other pages. That page is returned with no blocks, `ocr_recommended` set, and a `page_extraction_failed` warning.

## Coordinates

Values are PDF points on the displayed page, after rotation:

- origin: top-left
- x: increases to the right
- y: increases downward
- box: `[x0, y0, x1, y1]`
- `width` and `height`: `page.rect` from PyMuPDF, in the same space

`reading_order` is the order PyMuPDF returned the blocks. It is not a column-aware reading order.

## Structured data

`result.data` is built from word positions. EvuPDF does not need a schema, a field dictionary, or a language model.

- Words on the same line with a wide gap become one key-value pair. The left text is the key and the right text is the value. A colon is accepted too, and a blank value is `null`.
- Several short labels stacked in two columns stay key-value pairs: `Name` beside `Ada` is `"Name": "Ada"`.
- A region with three or more aligned columns becomes one array in `data.tables`. The first row supplies the keys.
- A two-column region becomes a table when the first row is a heading and the rows beneath it are numbers, such as `Description` / `Amount` over `Laptop` / `80000`.
- Ruling lines also mark a table. Words inside that box are not copied into `fields`.
- A normal sentence stays in the page blocks. It is not given a made-up key.

The same tables are stored on `page.tables` with page number, id, and bounding box. Raw blocks remain in `page.blocks`.

## OCR recommendation

`ocr_recommended` is true when the page's extracted text has fewer non-whitespace characters than `ocr_min_text_chars`. A blank page and a very short page are flagged. An image-only page is read with Tesseract first. When that text is long enough, `ocr_recommended` is false, the warning is `ocr_applied`, and each block source engine is `tesseract`. `ExtractorConfig(ocr=False)` leaves the image unread. Setting `ocr_min_text_chars` to `0` also skips OCR.

## Warning codes

| Code | Meaning |
| --- | --- |
| `ocr_recommended` | The page still has little or no text. |
| `ocr_applied` | The page text was read from its image. |
| `ocr_unavailable` | The page is an image and Tesseract could not run. Reported once per file. |
| `page_extraction_failed` | Geometry or text for that page could not be read. |
| `page_dimension_exceeded` | The page is larger than `max_page_dimension_points`. Text was not extracted. |
| `metadata_unavailable` | The document information dictionary could not be read. |
| `table_extraction_failed` | Table detection failed on that page. Fields and blocks are still returned. |

Warnings are objects with `code`, `message`, and an optional `page_number`.
