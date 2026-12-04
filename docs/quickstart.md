# Quickstart

```python
from evupdf import PDFExtractor

result = PDFExtractor().extract("sample.pdf")
result.save_json("sample.json")
print(result.text)
```

`result.text` joins non-empty page text with a blank line. Empty pages stay in `result.pages` and are omitted from this string. It is a convenience for Python callers and is not a field in the JSON. The JSON is the raw extraction record: file hash, metadata, pages, blocks, boxes, and warnings.

```python
page = result.pages[0]
print(page.page_number, page.width, page.height, page.rotation)
for block in page.blocks:
    print(block.block_id, block.bbox, block.text)
```

Block ids look like `p1_b0`: the 1-based page number and the block index on that page.

To try the example script from a checkout:

```bash
python examples/basic_extract.py sample.pdf
```

The script writes `sample.json` next to the PDF and prints the extracted text.

Structured extraction uses an Evuedit server. The connection is the URL and the issued client token:

```python
extractor = PDFExtractor().config("http://127.0.0.1:8080", "issued-client-token")
structured = extractor.extract_structured(
    "sample.pdf",
    schema={"invoice_number": "string"},
)
print(structured.data)
```

`extract()` does not open that connection. The planner request and the validation rules are in [agent-integration.md](agent-integration.md).
