# Output schema

Raw extraction uses schema version `1.0`. `ExtractionResult` validates every result before it is returned. `to_json()` and `save_json()` write that model. Unknown fields are rejected if you load the JSON back with `ExtractionResult.model_validate_json`.

`document_id` is the first 16 hex characters of the file's SHA-256 digest. `file_hash` is the full digest, prefixed with `sha256:`. Use `file_hash` when you need a stable identity.

`result.text` is computed in Python from the blocks. It is intentionally absent from the JSON so the saved document stays the structured record.

```json
{
  "schema_version": "1.0",
  "document_id": "0123456789abcdef",
  "file_name": "invoice.pdf",
  "file_hash": "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "mime_type": "application/pdf",
  "page_count": 1,
  "metadata": {
    "title": null,
    "author": null,
    "creation_date": null,
    "modification_date": null,
    "subject": null,
    "keywords": null,
    "creator": null,
    "producer": null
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
      "tables": [
        {
          "table_id": "p1_t0",
          "page_number": 1,
          "bbox": [40.0, 160.0, 400.0, 240.0],
          "columns": ["Item", "Qty", "Amount"],
          "rows": [
            {"Item": "Laptop", "Qty": "2", "Amount": "80000"}
          ]
        }
      ]
    }
  ],
  "data": {
    "fields": {
      "Invoice Number": "INV-001"
    },
    "tables": [
      [
        {"Item": "Laptop", "Qty": "2", "Amount": "80000"}
      ]
    ]
  },
  "warnings": []
}
```

`data.fields` is a key-value object. `data.tables` is an array of tables, and each table is an array of row objects. A cell or a label with no value is `null`. There is no `data.text` field.

Missing metadata is `null`. A date that EvuPDF cannot parse is kept as the original string instead of being dropped or guessed.
