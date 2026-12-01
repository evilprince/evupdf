# Changelog

## 0.1.0 — 2026-12-01

First usable release. Digital PDFs can be extracted offline, without an API key.

### Added

- `PDFExtractor.extract()` reads a local PDF with PyMuPDF and returns a validated result.
- Raw results include metadata, page size, rotation, text blocks, and bounding boxes.
- `ExtractionResult.to_json()` and `save_json()` write schema version `1.0`.
- Pages with little or no extractable text set `ocr_recommended` and add a warning. OCR is not run.
- Configurable file-size, page-count, and page-dimension limits.
- Typed errors for a missing file, a bad extension, a malformed PDF, an encrypted PDF, and documents over those limits.
- A password can unlock an encrypted PDF and is not copied into the result.
- Package author is Shubham Meena (`evaevilp`, shubham.iit17@gmail.com).
