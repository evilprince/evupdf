# Troubleshooting

## `File not found` or `Expected a .pdf file`

`extract()` takes a filesystem path whose name ends in `.pdf` or `.PDF`. Pass the PDF itself, not a directory and not a JSON export.

## `does not have a %PDF header` or `Could not open`

The file is empty, truncated, or not a PDF. EvuPDF will not try to repair it. Export the file again from the application that created it.

## `is encrypted`

Open the call with the user password:

```python
PDFExtractor().extract("secret.pdf", password="user-password")
```

A wrong password raises the same `EncryptedPDFError`. The password is not included in the error text. An owner password that does not also open the document for reading will not unlock extraction.

## `exceeds the configured limit`

The file is larger than `max_file_size_bytes`, or it has more pages than `max_page_count`. Raise the matching `ExtractorConfig` field only for documents you trust. A page larger than `max_page_dimension_points` is skipped instead of failing the whole file, and the result includes `page_dimension_exceeded`.

## Text is missing on a page

Check `page.ocr_recommended` and warnings with code `ocr_recommended`. Scanned pages and pages that are only images have no native text in this version. OCR is not included in 0.5.2.

If the warning code is `page_extraction_failed`, the message names the page PyMuPDF could not read. Other pages are still present.

## `server_url and server_token are required`

`config()` needs both the Evuedit base URL and the issued client token. A blank token is rejected before any connection is opened.

## `Set EVUEDIT_SERVER_URL and EVUEDIT_CLIENT_TOKEN`

`extract_structured()` was called without `config(server_url, server_token)` and without those environment variables. Pass the URL and token to `config()`.

## `Planner connection failed`

The URL was reached and the bearer token was sent, but the WebSocket to `/v1/agent` did not return a plan. Check that the server is running, the URL is `http` or `https`, and the token is an issued client token. The token is not included in the error text.

## Boxes do not match another PDF tool

EvuPDF uses PyMuPDF's displayed-page coordinates: top-left origin, y downward, units in points, after rotation. Tools that report a bottom-left PDF user space will not match these numbers directly.

## `data.fields` or `data.tables` is empty

`fields` includes a label beside a value, either with a colon or with a wide gap. A normal sentence stays in the page blocks.

`tables` includes ruled tables, regions with three or more aligned columns, and a heading row above numeric values. A scanned page has no native text, so both collections stay empty and the page warning is `ocr_recommended`. The result does not substitute `{ "text": "" }` for the missing structure.
