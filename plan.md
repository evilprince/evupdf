# EvuPDF --- Product & Engineering Plan

**Status:** Draft implementation plan\
**Purpose:** Build a reusable Python package for PDF extraction and
document intelligence, installable with `pip` and usable directly from
Python or through a thin HTTP API for Node.js services.

------------------------------------------------------------------------

## 1. Product vision

EvuPDF is a modular PDF processing library that converts PDFs into
reliable, structured, traceable data.

It must work in two modes:

1.  **Extraction-only:** Extract text, pages, blocks, tables, images,
    layout coordinates and metadata without requiring an AI provider.
2.  **AI-assisted structuring:** Classify documents and transform
    extracted content into validated JSON using a pluggable inference
    provider and caller-supplied schema.

The core library must not be coupled to one LLM vendor, OCR engine, web
framework, database or storage provider.

### Initial target use cases

-   Invoices and purchase orders
-   Resumes and CVs
-   Contracts and agreements
-   Business proposals and reports
-   Bank statements
-   Research papers
-   General-purpose PDFs with unknown structure

The package must also support a generic-document mode when the document
type is unknown.

## 2. Product principles

1.  **No AI required for core extraction.** Basic extraction works
    offline after dependencies are installed.
2.  **Preserve source evidence.** Every extracted block should retain
    page number, bounding box and extraction method where available.
3.  **Do not silently invent data.** Missing values are `null`;
    uncertain values are explicitly marked.
4.  **Keep raw and semantic outputs separate.** Never replace raw
    extraction with AI-generated interpretation.
5.  **Provider independence.** LLM and OCR providers are adapters behind
    stable interfaces.
6.  **Optional dependencies.** Users install only the capabilities they
    need.
7.  **Predictable output.** Public result models are versioned and
    validated.
8.  **Secure by default.** Treat PDFs and extracted content as untrusted
    input; do not execute embedded content.
9.  **Useful errors.** Raise typed exceptions with actionable messages.
10. **Test with real-world PDFs.** Include digital, scanned, mixed,
    multi-column and table-heavy documents.

## 3. Scope

### MVP --- must have

-   Read a local PDF file.
-   Validate file existence, extension, readability and PDF integrity.
-   Extract document metadata and page count.
-   Extract page text and text blocks.
-   Preserve page dimensions and block bounding boxes.
-   Return a typed Python result object.
-   Export the raw result to JSON.
-   Detect pages with little or no extractable text and report that OCR
    may be needed.
-   Support an optional OCR adapter in the next milestone.
-   Provide a clean public API and package installation workflow.
-   Include unit tests, integration tests, examples and user
    documentation.

### Next milestones

-   OCR support with Tesseract first.
-   Table extraction.
-   Embedded image extraction.
-   Reading-order and layout normalization.
-   AI document classification and schema-based extraction.
-   DeepInfra and Ollama adapters, followed by additional providers.
-   FastAPI wrapper as a separate optional extra.
-   Async/batch processing, observability and performance improvements.

### Explicitly out of scope for the first release

-   Editing or generating PDFs.
-   Guaranteeing perfect table reconstruction for every PDF.
-   Training or fine-tuning models.
-   Building a hosted SaaS platform.
-   Database, queue or object-storage requirements in the core package.
-   Automatically trusting AI output without validation.

## 4. Proposed technology choices

  -----------------------------------------------------------------------
  Area                    Initial choice          Notes
  ----------------------- ----------------------- -----------------------
  Language                Python 3.10+            Confirm supported
                                                  versions in CI

  PDF text and layout     PyMuPDF                 Primary extraction
                                                  engine

  Table extraction        pdfplumber              Optional adapter;
                                                  evaluate Camelot for
                                                  suitable PDFs

  OCR                     Tesseract               Optional; external
                                                  binary must be
                                                  documented

  Advanced OCR            PaddleOCR               Later optional
                                                  integration

  Data models             Pydantic v2             Validate public results
                                                  and configuration

  JSON Schema             `jsonschema` or         Validate caller-defined
                          Pydantic-generated      output
                          schema                  

  HTTP wrapper            FastAPI                 Optional extra, not a
                                                  core dependency

  Tests                   pytest                  Unit and integration
                                                  tests

  Packaging               `pyproject.toml`        Build wheel and source
                                                  distribution

  Lint/format             Ruff                    Consistent code quality

  Type checking           mypy or pyright         Add to CI

  Documentation           Markdown initially      API reference and
                                                  runnable examples
  -----------------------------------------------------------------------

Do not assume that a model name is available from every inference
provider. Model IDs, provider support, context limits, JSON-mode
support, pricing and commercial-use terms must be configurable and
verified by the deployer.

## 5. Package architecture

Suggested repository layout:

``` text
evupdf/
├── pyproject.toml
├── README.md
├── LICENSE
├── CHANGELOG.md
├── PLAN.md
├── docs/
│   ├── installation.md
│   ├── quickstart.md
│   ├── configuration.md
│   ├── extraction.md
│   ├── ocr.md
│   ├── ai-structuring.md
│   ├── providers.md
│   ├── output-schema.md
│   └── troubleshooting.md
├── examples/
│   ├── basic_extract.py
│   ├── extract_tables.py
│   ├── custom_schema.py
│   └── fastapi_service.py
├── src/
│   └── evupdf/
│       ├── __init__.py
│       ├── client.py
│       ├── config.py
│       ├── exceptions.py
│       ├── result.py
│       ├── models/
│       │   ├── document.py
│       │   ├── page.py
│       │   ├── block.py
│       │   ├── table.py
│       │   └── extraction.py
│       ├── extractors/
│       │   ├── base.py
│       │   ├── pymupdf.py
│       │   ├── tables.py
│       │   └── images.py
│       ├── ocr/
│       │   ├── base.py
│       │   └── tesseract.py
│       ├── layout/
│       │   └── normalizer.py
│       ├── ai/
│       │   ├── base.py
│       │   ├── structurer.py
│       │   ├── prompts.py
│       │   └── providers/
│       │       ├── deepinfra.py
│       │       └── ollama.py
│       ├── validation/
│       │   └── schema.py
│       └── utils/
│           ├── files.py
│           └── hashing.py
└── tests/
    ├── unit/
    ├── integration/
    └── fixtures/
```

Keep the public API small. Internal modules may change; public classes
and methods should follow semantic versioning.

## 6. Public API design

Aim for a simple interface. These are target signatures, not a
requirement to implement every method in the first commit.

### Basic extraction

``` python
from evupdf import PDFExtractor

extractor = PDFExtractor()
document = extractor.extract("invoice.pdf")

print(document.text)
print(document.pages)
print(document.to_json())
```

### Extraction with optional features

``` python
document = extractor.extract(
    "document.pdf",
    extract_tables=True,
    extract_images=False,
    preserve_coordinates=True,
)
```

### AI structuring

``` python
from evupdf import PDFExtractor
from evupdf.ai.providers import DeepInfraProvider

provider = DeepInfraProvider(
    api_key=None,  # Read from EVUPDF_DEEPINFRA_API_KEY
    model="provider-model-id",
)

extractor = PDFExtractor(ai_provider=provider)

result = extractor.process(
    "invoice.pdf",
    structure=True,
    document_type="invoice",
    schema=invoice_schema,
)

print(result.structured_data)
```

### Configuration

Support Python configuration first. Add JSON configuration loading only
after the API and configuration model are stable.

Secrets must come from environment variables or an explicit
secret-management mechanism. Do not encourage committing API keys to
`config.json`.

## 7. Output data model

Maintain two distinct representations.

### 7.1 Raw extraction result

Example shape:

``` json
{
  "schema_version": "1.0",
  "document_id": "sha256-prefix-or-generated-id",
  "file_name": "invoice.pdf",
  "file_hash": "sha256:...",
  "mime_type": "application/pdf",
  "page_count": 1,
  "metadata": {
    "title": null,
    "author": null,
    "creation_date": null
  },
  "pages": [
    {
      "page_number": 1,
      "width": 595.0,
      "height": 842.0,
      "rotation": 0,
      "extraction_method": "pymupdf",
      "ocr_recommended": false,
      "blocks": [
        {
          "block_id": "p1_b0",
          "type": "text",
          "text": "Invoice Number: INV-001",
          "bbox": [40.0, 100.0, 300.0, 130.0],
          "reading_order": 0,
          "source": {
            "engine": "pymupdf",
            "confidence": null
          }
        }
      ],
      "tables": []
    }
  ],
  "warnings": []
}
```

Requirements: - Coordinates use a documented coordinate system and
units. - Page numbers are 1-based in the public API. - Preserve original
block order and provide normalized reading order separately when
available. - Do not label every text block as a heading or paragraph
unless a layout classifier supports that decision. - Keep OCR confidence
nullable; do not fabricate confidence for native PDF text. - Keep
warnings machine-readable where practical.

### 7.2 Semantic result

Example shape:

``` json
{
  "schema_version": "1.0",
  "document_type": "invoice",
  "summary": "Invoice for two laptop units.",
  "data": {
    "invoice_number": "INV-001",
    "invoice_date": null,
    "currency": "INR",
    "total_amount": 80000
  },
  "fields": {
    "invoice_number": {
      "value": "INV-001",
      "confidence": 0.99,
      "sources": [
        {
          "page_number": 1,
          "block_id": "p1_b0"
        }
      ]
    }
  },
  "warnings": [
    "Invoice date was not found."
  ]
}
```

Important: - `confidence` must be nullable unless the provider returns a
meaningful calibrated score. An LLM's self-reported confidence is not a
calibrated probability. - Use `sources` to point back to raw blocks. Do
not rely on page number alone. - Validate types and required fields. -
Distinguish `not_found`, `ambiguous` and `extracted` states if the
schema requires reliable auditability. - Never invent values to satisfy
a required schema field.

## 8. Processing pipeline

Implement the following stages independently:

1.  **Input validation:** Check file path, file size limits, PDF
    signature/readability and encrypted-file handling.
2.  **Metadata extraction:** Read title, author, page count, dimensions
    and other available metadata.
3.  **Native text extraction:** Extract words, spans and blocks with
    positions using PyMuPDF.
4.  **Page quality assessment:** Identify pages with little/no native
    text and flag possible scans. Treat this as a heuristic, not proof.
5.  **OCR (optional):** OCR only pages that need it; preserve OCR engine
    and confidence metadata.
6.  **Table extraction (optional):** Extract tables while retaining page
    and bounding-box provenance where supported.
7.  **Layout normalization:** Normalize block types and reading order
    without discarding original extraction.
8.  **Raw result assembly:** Build and validate the versioned raw
    document model.
9.  **AI classification (optional):** Determine document type or use the
    caller's supplied type.
10. **AI structuring (optional):** Send relevant text and schema to the
    configured provider.
11. **Semantic validation:** Validate JSON schema, source references and
    basic business rules.
12. **Result delivery:** Return typed objects and support JSON
    serialization.

For large documents, add page/section chunking and deterministic
merging. Do not send an entire large PDF's text to an LLM without
checking context limits.

## 9. Provider abstraction

Define a small provider interface, for example:

``` python
from typing import Protocol, Any

class LLMProvider(Protocol):
    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_content: str,
        schema: dict[str, Any],
        model: str | None = None,
    ) -> dict[str, Any]:
        ...
```

The exact interface may be synchronous for the first release. Add async
support without breaking the sync API later.

Provider requirements: - API key from environment by default. -
Configurable base URL and model identifier where appropriate. - Request
timeout and bounded retries. - Clear handling for rate limits, provider
errors and invalid JSON. - Do not log API keys or full sensitive
document content by default. - Record provider, model, latency and token
usage when returned by the provider. - Support schema-constrained output
only where the provider/model supports it; otherwise parse and validate
ordinary JSON with clear error reporting. - Do not claim every provider
supports the same schema features.

Initial adapters: - DeepInfra hosted inference. - Ollama local
inference. - Add more providers only after the base contract and tests
are stable.

## 10. Optional dependencies and installation

Use package extras so the core package remains lightweight.

Target installation commands:

``` bash
pip install evupdf
pip install "evupdf[tables]"
pip install "evupdf[ocr]"
pip install "evupdf[ai]"
pip install "evupdf[api]"
pip install "evupdf[all]"
```

The actual extras must match the dependencies declared in
`pyproject.toml`.

Document system-level requirements separately. For example, installing a
Python OCR wrapper does not necessarily install the Tesseract executable
itself.

## 11. CLI and HTTP wrapper

### CLI (useful, but after the library API)

Target command:

``` bash
evupdf extract invoice.pdf --output invoice.json
```

Later:

``` bash
evupdf structure invoice.pdf --document-type invoice --schema invoice.schema.json
```

### FastAPI wrapper

Keep the API wrapper optional and separate from core extraction. Initial
endpoints:

-   `POST /documents/extract` --- upload and extract.
-   `POST /documents/structure` --- structure an uploaded or previously
    extracted document.
-   `GET /health` --- health check.
-   `GET /capabilities` --- list installed optional capabilities.

Do not make a database, Redis or object storage mandatory. Those belong
in deployment integrations or a later service package.

Node.js integration should call this HTTP wrapper. Python applications
should import the library directly.

## 12. Security and reliability requirements

-   Set configurable maximum file size and page count.
-   Handle malformed, encrypted and password-protected PDFs safely.
-   Use temporary directories safely and clean up temporary files.
-   Avoid shell execution with untrusted filenames or PDF content.
-   Never execute JavaScript, attachments, links or embedded files from
    a PDF.
-   Protect against decompression/resource exhaustion and excessively
    large pages.
-   Make OCR and LLM calls opt-in.
-   Redact secrets from logs.
-   Make external network calls only when the caller enables an AI/OCR
    provider that requires them.
-   Clearly document where document content is sent when using hosted
    inference.
-   Provide configurable timeouts and retry limits.
-   Preserve warnings and partial results when one page fails, where
    safe.
-   Do not silently swallow exceptions.

## 13. Testing strategy

Create a small, redistributable fixture set with known expected outputs.
Do not commit confidential customer PDFs.

Required fixture categories: - Simple digitally generated PDF. -
Multi-page PDF. - Scanned PDF. - Mixed native-text and scanned pages. -
Table-heavy invoice. - Multi-column report. - Rotated page. - Unicode
and non-English text. - Encrypted PDF. - Malformed or truncated PDF. -
PDF with embedded images.

Tests: - Unit tests for models, configuration, normalization and
validation. - Extractor integration tests with expected page/block
content. - OCR tests skipped when OCR dependencies are not installed. -
Provider tests using mocked HTTP responses; no live API key required in
CI. - Schema validation tests for missing, invalid and extra fields. -
Security tests for oversized and malformed input. - Packaging test:
build wheel, install it into a clean environment and run the quickstart
example.

Measure extraction accuracy and performance on a fixed evaluation set.
Track: - Text coverage and character error rate for OCR. - Table cell
accuracy. - Reading-order accuracy. - Semantic field precision/recall. -
Invalid JSON rate. - Source-reference accuracy. - Processing time and
memory per page. - Input/output token usage and estimated inference
cost.

## 14. Milestones and acceptance criteria

### Milestone 0 --- Repository and package skeleton

Tasks: - Create `pyproject.toml` and `src/` layout. - Configure
supported Python versions, dependencies and extras. - Add Ruff, pytest
and CI. - Add package metadata, license placeholder and changelog. - Add
typed exception hierarchy.

Acceptance: - Package builds successfully. - Package installs in a clean
virtual environment. - CI runs linting and tests.

### Milestone 1 --- Core PDF extraction

Tasks: - Implement `PDFExtractor`. - Implement PyMuPDF adapter. -
Extract metadata, pages, blocks, text and bounding boxes. - Create
Pydantic raw result models. - Add JSON serialization. - Add
OCR-recommended heuristic and warnings.

Acceptance: - Digital PDF fixtures extract successfully. - Page
numbering and coordinates are documented and consistent. - Raw output
validates against the models. - Extraction works without AI, OCR or
network access.

### Milestone 2 --- Tables, images and OCR

Tasks: - Add table extractor adapter. - Add embedded image extraction. -
Add OCR interface and Tesseract adapter. - Add page-level
native-text/OCR selection. - Normalize outputs into common block and
table models.

Acceptance: - Scanned and mixed PDFs are handled when OCR is
installed. - OCR output identifies its source engine and confidence when
available. - Table output retains page provenance. - Missing optional
dependencies produce actionable errors.

### Milestone 3 --- AI structuring

Tasks: - Define provider interface. - Implement DeepInfra adapter. -
Implement Ollama adapter. - Add document classification and generic
mode. - Add caller-supplied JSON Schema support. - Add semantic result
models and source references. - Add chunking and deterministic merge
strategy.

Acceptance: - AI can be disabled without affecting raw extraction. -
Provider can be swapped without changing extraction code. - Invalid
model output is rejected or reported, not silently accepted. - Every
supported extracted field can include source references. - Missing and
ambiguous data are represented honestly.

### Milestone 4 --- Developer experience

Tasks: - Finalize public API. - Add CLI. - Add FastAPI optional extra
and example service. - Write installation, configuration and
troubleshooting documentation. - Add end-to-end examples for Python and
Node.js integration.

Acceptance: - A new user can install the package and complete basic
extraction by following the quickstart. - A Node.js service can call the
optional HTTP wrapper. - API keys are not required for extraction-only
use.

### Milestone 5 --- Release readiness

Tasks: - Run evaluation benchmark. - Review dependency licenses and
model licenses. - Add semantic versioning and changelog process. - Build
wheel and source distribution. - Test installation from built
artifacts. - Publish to TestPyPI first, then PyPI when approved.

Acceptance: - Release artifacts install cleanly. - Documentation
accurately lists supported capabilities and limitations. - License and
third-party notices are included. - No credentials or private PDF
fixtures are present in the repository.

## 15. Codex execution instructions

Use this plan as the source of truth. Implement incrementally; do not
attempt all milestones in one change.

### Working rules for Codex

1.  Start by inspecting the repository. Do not overwrite existing work
    or assume it is empty.
2.  Implement only Milestone 0 and Milestone 1 initially.
3.  Before coding, propose a concise task breakdown and identify any
    conflicts with existing files.
4.  Keep changes small, typed, tested and documented.
5.  Do not add OCR, LLM providers, FastAPI, databases or queues until
    the core extraction milestone passes.
6.  Keep optional dependencies out of core imports.
7.  Do not invent APIs for external providers. Use their current
    official documentation when implementing adapters.
8.  Do not hardcode model IDs, API keys, prices or provider-specific
    assumptions.
9.  Add tests with each feature and run the full test suite after
    changes.
10. Update README and changelog as public behavior changes.
11. If a design decision is ambiguous, explain the options and choose
    the simplest extensible approach; do not build speculative
    abstractions.
12. At the end of each milestone, report changed files, commands run,
    test results, known limitations and the next milestone.

### First Codex task

> Inspect the current repository and implement Milestone 0 plus
> Milestone 1 only. Create a clean installable Python package using a
> `src/evupdf` layout, PyMuPDF as the only required PDF extraction
> dependency, Pydantic models for the raw document/page/block results, a
> `PDFExtractor.extract()` API, JSON serialization, typed exceptions,
> tests and a quickstart README. Support digital PDFs only in this
> milestone. Detect pages with little or no extractable text and add an
> OCR recommendation warning, but do not implement OCR yet. Ensure the
> package builds and installs in a clean environment. Do not implement
> AI, provider integrations, tables, OCR, CLI, FastAPI, queues or
> storage in this first task.

## 16. Definition of done for the first usable release

A user should be able to:

``` bash
pip install evupdf
```

Then:

``` python
from evupdf import PDFExtractor

extractor = PDFExtractor()
result = extractor.extract("sample.pdf")

result.save_json("sample.json")
print(result.text)
```

The package should produce consistent, documented, page-aware JSON
without requiring an AI API key or network access.

------------------------------------------------------------------------

**Product direction:** EvuPDF should be a dependable extraction library
first and a document-intelligence toolkit second. Accuracy, provenance,
modularity and a stable developer experience are more important than
adding many AI integrations early.
