# Changelog

## 0.5.8 — 2026-12-11

### Changed

- Structured extraction requires `evuedit-client` 0.1.7.
- A Gutachten or other structured extraction sends a short `plan()` request to select the inference text tool. The page text goes to `extract_structured_pages()`, which chunks it under the 32,000-character prompt limit.
- `validationMetadata.overallConfidence` may be omitted. A value that is present must still be a number or null.

## 0.5.7 — 2026-12-09

### Changed

- The Gutachten prompt treats each printed name in SERIEN-AUSSTATTUNG and SONDER-ZUBEHÖR as one product. A name that is not printed is not added.

## 0.5.6 — 2026-12-08

### Changed

- The Gutachten prompt now asks for four sales-channel estimates. EvuPDF sets the Parts Auction maximum from the gross Restwert band and keeps the estimated ranges for the dealer, complete-vehicle auction, and private-buyer channels.

### Fixed

- A confidence written as words is stored as null. A contradiction written as a sentence is stored as a field and a values list. A German price such as `16.575,50` is stored as a number.

## 0.5.5 — 2026-12-08

### Added

- An image-only page is read with Tesseract. The text is stored with source engine `tesseract` and is included in the extraction sent to the inference agent. The default languages are German and English.

### Changed

- `finalPrice` is kept only when the appraisal prints the sum of the maximum part bids. `handlerPrice` and `privateHandlerPrice` are kept only when a whole-vehicle bid by a business buyer or an individual buyer is printed. Restwert no longer sets those prices.

## 0.5.4 — 2026-12-08

### Added

- `extract_gutachten(pdf, output_path=...)` writes each unique embedded image into the directory supplied with the PDF and adds `imageExtracted` to the appraisal. The paths are not sent to the inference agent.

## 0.5.3 — 2026-12-08

### Changed

- Structured extraction requires `evuedit-client` 0.1.2.

### Fixed

- A text field returned as true or false is stored as text.

## 0.5.2 — 2026-12-07

### Changed

- Structured extraction requires `evuedit-client` 0.1.1.
- The default query limit is 368,640 characters, sized to the Qwen2.5 full context of 131,072 tokens with 8,192 tokens reserved for the reply.

### Fixed

- A damage field returned as a list of parts is stored as one text value.
- A failed Evuedit connection keeps the server or network reason and still omits the client token.

## 0.5.1 — 2026-12-07

### Fixed

- Gutachten chunks that use a number and the same text for one field are merged. A real disagreement, such as two different years, stays on `validationMetadata.contradictions` and the appraisal is still returned.

## 0.5.0 — 2026-12-05

### Added

- `PDFExtractor.extract_gutachten()` sends an autoparts appraisal to the Evuedit inference agent with the English Gutachten schema.
- DAT `ERSATZTEILE` rows stay one part per line, with the printed ETN and a dot decimal price.
- The category checklist is built from returned products. The Teileauktion channel is set only when a residual price is present.
- Structured extraction calls `evuedit-client` 0.1.0. A suggested `evuinference` `generate_text` job is submitted and its text file is the appraisal JSON. Image and video jobs are not submitted.

### Fixed

- A mileage returned as a number is stored as text. A category returned as one string is stored as the matching tag or as a one-item category list.

## 0.4.0 — 2026-12-03

### Added

- `PDFExtractor.extract_structured()` sends raw pages to an existing Evuedit planner and validates the JSON it returns.
- `PDFExtractor().config(server_url, server_token)` stores the Evuedit server used by that call.
- Every planner call sends `agent: "inference"`. EvuPDF does not select another Evuedit agent.
- The planner call uses the confirmed `/v1/agent` WebSocket. A missing token leaves `extract()` unchanged.
- Large documents are split into page chunks. A page that does not fit raises an error instead of being truncated.
- Chunks that disagree on a value are reported together. A null field can be filled by a later chunk.

## 0.3.1 — 2026-12-02

### Changed

- The appraisal response uses English keys only. Printed text stays in the language on the page, and the German `translation` copy is no longer included.

## 0.3.0 — 2026-12-02

### Added

- `ExtractionResult.meta` returns the appraisal document in the `meta.json` shape.
- Printed labels fill the vehicle, owner, price, and spare-part keys. Unstated values stay empty.
- A residual price in the stated band sets `salesChannels.finalPrice`. Handler, auction, and private prices stay empty.

## 0.2.1 — 2026-12-02

### Fixed

- The README, installation guide, troubleshooting guide, and third-party notice name this release. The published 0.2.0 README still introduced the package as 0.1.0.

## 0.2.0 — 2026-12-02

### Added

- Auto-parts classification on `result.parts`, using printed headers and value patterns.
- Parts rows map to `part_number`, `description`, `quantity`, `unit_price`, and related fields.
- Unrecognized columns and header labels are kept instead of being guessed.
- `document_type` is `parts_invoice`, `parts_list`, or `unknown`.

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
- `data.fields` holds label/value pairs found from a colon or a wide gap. No schema is required.
- `data.tables` holds ruled tables, aligned columns, and a heading over numeric rows as arrays of objects.
