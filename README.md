# EvuPDF

EvuPDF extracts text, page geometry, and metadata from digital PDFs. The result is a typed Python object with bounding boxes, a file hash, and JSON export. Core extraction works offline after installation. It does not call an AI provider.

```bash
pip install evupdf
```

```python
from evupdf import PDFExtractor

extractor = PDFExtractor()
result = extractor.extract("sample.pdf")

result.save_json("sample.json")
print(result.text)
```

Version 0.5.8 extracts digital PDFs and structures them from the layout. A wide gap or a colon becomes a key-value pair. Ruled lines, three or more aligned columns, or a heading over numeric rows become a table array. Parts invoices are classified from the printed column headers. No schema and no language model are required for that extraction. Pages with little or no native text are flagged because OCR may be needed. A page that is only an image is read with Tesseract when that program is installed. Embedded images are also saved when an output path is passed with the PDF. Structured extraction can call an existing Evuedit inference agent.

**Owner:** Shubham Meena (`evaevilp`) — shubham.iit17@gmail.com

## Documentation

| Guide | Use it for |
| --- | --- |
| [Installation](docs/installation.md) | Python version, `pip install`, and the PyMuPDF license |
| [Quickstart](docs/quickstart.md) | Extract a file, read pages and blocks, write JSON |
| [Configuration](docs/configuration.md) | File size, page count, OCR flag, and passwords |
| [Extraction](docs/extraction.md) | What `extract()` does, coordinates, and warning codes |
| [Output schema](docs/output-schema.md) | The version `1.0` JSON shape |
| [Troubleshooting](docs/troubleshooting.md) | Encrypted files, missing text, and limit errors |
| [Evuedit agent](docs/agent-integration.md) | Structured extraction with a server URL and client token |
| [Auto parts](docs/autoparts.md) | Parts invoices and lists, canonical fields, and unmapped columns |

## Install

Python 3.10 or newer is required.

```bash
pip install evupdf
```

PyMuPDF 1.x is installed with EvuPDF. PyMuPDF is dual-licensed under the AGPL-3.0 or a commercial Artifex license. EvuPDF's own code is MIT. Read `THIRD_PARTY_NOTICES.md` before shipping a product that depends on this package.

Install from a checkout while developing:

```bash
python -m pip install -e ".[dev]"
```

## Quickstart

`extract()` reads one local `.pdf` file:

```python
from evupdf import PDFExtractor

document = PDFExtractor().extract("invoice.pdf")
print(document.page_count)
print(document.pages[0].blocks[0].text)
print(document.pages[0].blocks[0].bbox)
document.save_json("invoice.json")
print(document.data.fields)
print(document.data.tables)
```

`data.fields` is an object of label/value pairs taken from the text on the page. `data.tables` is an array with one array of row objects per table. The keys are the words printed in the document, not names supplied in advance:

```json
{
  "fields": {
    "Invoice Number": "INV-001",
    "Currency": "INR"
  },
  "tables": [
    [
      {"Item": "Laptop", "Qty": "2", "Amount": "80000"},
      {"Item": "Mouse", "Qty": "1", "Amount": "500"}
    ]
  ]
}
```

A scanned page has no native text. When Tesseract is installed, EvuPDF reads the page image and uses that text for `fields` and `tables`. The block source is `tesseract`, and the page warning is `ocr_applied`. If Tesseract is missing, the collections stay empty and the page is flagged `ocr_recommended`. EvuPDF does not fill them with a `{ "text": "" }` placeholder.

## Auto parts

Parts invoices and lists are classified from those labels. No schema and no language model are required.

```python
parts = PDFExtractor().extract("parts-invoice.pdf").parts
print(parts.document_type)
print(parts.lines[0].part_number, parts.lines[0].quantity, parts.lines[0].unit_price)
```

`Part No`, `P/N`, `Article`, and `Item Code` become `part_number`. `Qty` becomes `quantity`. `MRP` and `Rate` become `unit_price`. A column that is not in the vocabulary stays in `line.extra` under the printed header. A value that does not fit the field, such as `Qty: as required`, stays `null` and the original text is kept in `extra`.

`document_type` is `parts_invoice` when a parts row has a price, `parts_list` when it does not, and `unknown` when no parts row was found. Details are in [docs/autoparts.md](docs/autoparts.md).

## Appraisal response

`result.meta` is the `meta.json` shape: vehicle, owner, prices, sales channel, and spare parts. The keys are English. Printed wording stays in the language on the page. `result.to_json()` stays the raw extraction. Missing values are null or empty.

```python
document = PDFExtractor().extract("gutachten.pdf").meta
```

## Structured extraction

Structured extraction is optional. It calls an existing Evuedit planner with the raw pages and checks the JSON against a schema you pass in. `extract()` does not use it. See [docs/agent-integration.md](docs/agent-integration.md).

```python
extractor = PDFExtractor().config("http://127.0.0.1:8080", "issued-client-token")
result = extractor.extract_structured(
    "invoice.pdf",
    schema={"invoice_number": "string", "total_amount": "number"},
    session="invoice-1024",
)
print(result.data)
```

An autoparts Gutachten uses the English appraisal schema. The inference agent receives the pages and the appraisal rules. EvuPDF then fills the category checklist from the returned products and sets the Parts Auction maximum from the printed Restwert band. The dealer, complete-vehicle auction, and private-buyer channels keep the estimated range from the reply. A missing Restwert stays null unless both the replacement value and the repair cost are printed. The call does not look up a parts catalog.

```python
result = extractor.extract_gutachten("gutachten.pdf", session="gutachten-1")
print(result.data["Manufacturer"], result.data["prices"]["repaircost"])
```

`config(server_url, server_token)` is the connection. The first argument is the Evuedit base URL. The second is the issued client token. Nothing else is required. `extract()` does not use them. `EVUEDIT_SERVER_URL` and `EVUEDIT_CLIENT_TOKEN` are a fallback when `config()` is not called.

A runnable script is in `examples/basic_extract.py`.

```bash
python examples/basic_extract.py invoice.pdf
```

Encrypted PDFs need the user password. The password is used to open the file and is not written into the result:

```python
document = PDFExtractor().extract("secret.pdf", password="user-password")
```

Set `preserve_coordinates=False` when bounding boxes are not needed.

## Coordinates

Bounding boxes and page width and height are in PDF points. One point is 1/72 inch. The origin is the top-left of the displayed page, x increases to the right, and y increases downward. Page numbers in the public result are 1-based. `rotation` is the page rotation in degrees.

`reading_order` follows PyMuPDF's content-stream order. EvuPDF does not yet reorder blocks into a layout-normalized reading order.

`source.confidence` is `null` for native text. EvuPDF does not invent a confidence score.

## Limits

`ExtractorConfig` controls how much work extraction will attempt:

```python
from evupdf import ExtractorConfig, PDFExtractor

extractor = PDFExtractor(
    ExtractorConfig(
        max_file_size_bytes=20 * 1024 * 1024,
        max_page_count=100,
        ocr_min_text_chars=20,
    )
)
```

The defaults are 50 MB, 500 pages, and a page dimension of 14,400 points (200 inches). A page with fewer than 20 non-whitespace characters is flagged with warning code `ocr_recommended`. That flag is a heuristic, not proof that the page is a scan.

If text extraction fails on one page, earlier and later pages are still returned. The failed page is empty and carries warning code `page_extraction_failed`.

## Errors

| Exception | When it is raised |
| --- | --- |
| `FileValidationError` | The path is missing, not a file, or does not end in `.pdf`. |
| `InvalidPDFError` | The file is empty, has no `%PDF` header, or cannot be parsed. |
| `EncryptedPDFError` | A password is required and was omitted or rejected. |
| `PDFTooLargeError` | The file exceeds `max_file_size_bytes`. |
| `TooManyPagesError` | The document exceeds `max_page_count`. |

All of these inherit from `EvuPDFError`.

## What this version does not do

- Tables whose columns neither line up nor have ruling lines
- A parts catalog lookup, a guessed dealer price, or a translated copy of the appraisal
- A command-line interface and an HTTP API

Those are later milestones. Image-page text uses the Tesseract program already installed on the machine. EvuPDF does not bundle that program.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check src tests examples
ruff format src tests examples
mypy
pytest
```

Tests generate small PDFs at runtime. Do not commit customer documents.

## License

EvuPDF source code is MIT, copyright Shubham Meena. See `LICENSE` and `THIRD_PARTY_NOTICES.md`.
