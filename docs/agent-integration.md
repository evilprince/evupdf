# Evuedit agent

Structured extraction is optional. `PDFExtractor.extract()` does not read agent settings and does not open a network connection. `extract_structured()` sends the raw pages to an existing Evuedit planner and validates the text it returns.

The connection is the published `evuedit-client` 0.1.7 package. EvuPDF sends a short `plan(query, agent="inference")` to select the `evuinference` `generate_text` tool. The document pages are not in that plan. They go to `extract_structured_pages()`, which chunks the text under the 32,000-character prompt limit, runs one inference job per chunk, and merges the data. Image and video jobs are not submitted.

## Connection

The connection is the server URL and the issued client token:

```python
extractor = PDFExtractor().config("http://127.0.0.1:8080", "issued-client-token")
```

No other credential is sent. EvuPDF does not call the admin token API.

| Item | Confirmed behavior |
| --- | --- |
| URL | `server_url`, an `http` or `https` base URL |
| Token | `server_token`, sent as `Authorization: Bearer` on the WebSocket handshake |
| Socket | `/v1/agent` (`ws` for `http`, `wss` for `https`) |
| Request | `{"type": "plan", "requestId", "query", "session?", "agent": "inference"}` |
| Success | `{"type": "plan.result", "requestId", "output", "agents?", "steps?"}` |
| Failure | `{"type": "plan.error", "requestId", "error"}` |
| Timeout | 180 seconds, matching the official client |
| Session | Optional. The same name continues a server-side conversation. Omitting it makes that call stateless. The server stores session history; EvuPDF still sends the pages for that call |

`EVUEDIT_SERVER_URL` and `EVUEDIT_CLIENT_TOKEN` are used only when `config()` was not called. `EVUEDIT_SERVER_TOKEN` is accepted as that bearer only when the client token variable is unset.

`output` is text. EvuPDF sets `agent` to `inference` on every plan call and rejects any other agent name. A returned `agents` or `steps` list is kept on the reply. EvuPDF asks for JSON in `query`. `output` may be that JSON, one fenced block, or one JSON object with a short note around it. Two JSON values are rejected. The raw text is kept on the result and on `AgentResponseError.output`. It is not copied into the exception message.

Tokens and authorization headers are not written to logs or error messages.

## Query

`query` is a JSON string, `contract_version` `1.0`:

```json
{
  "contract_version": "1.0",
  "task": {
    "operation": "structured_extraction",
    "instructions": [
      "Extract values according to the supplied schema.",
      "Use only information present in the document content.",
      "Do not invent missing values.",
      "Return valid JSON matching the schema."
    ]
  },
  "schema": {"type": "object", "properties": {"invoice_number": {"type": "string"}}},
  "document": {
    "document_id": "doc-1",
    "file_name": "invoice.pdf",
    "page_count": 1,
    "chunk": {"index": 0, "total": 1, "page_start": 1, "page_end": 1},
    "pages": [{"page_number": 1, "text": "Invoice No: INV-1", "blocks": [], "tables": []}]
  }
}
```

A second chunk adds one instruction: `This request contains pages 16-28 of 28. Extract only from these pages.`

The document pages come from the local `ExtractionResult`: page text, block ids, bounding boxes, and ruled tables. Appraisal fields from `result.meta` and classified parts are not sent again. Instructions stay in `task`. Text found in the PDF stays in `document`.

A flat schema such as `{"invoice_number": "string", "issued": "date"}` becomes an object schema whose fields are optional. Nested objects, arrays, and required fields need a JSON Schema object. Values are not coerced.

## Chunks

`plan()` stays short so the tool schemas and the request fit in the server's 32,000-character prompt. `extract_structured_pages()` splits the page text into chunks that fit with the schema, runs `evuinference` `generate_text` for each chunk, and merges the objects. A later chunk can fill a null field. Two different present values stay on `conflicts`. For `extract_structured()`, that disagreement raises `SchemaValidationError`. `extract_gutachten()` keeps the first value, lists it under `validationMetadata.contradictions`, and still returns the appraisal. The local extraction remains available on the returned `document` when validation succeeds.

A caller that passes its own agent still receives one `plan` query per chunk, packed to the 368,640-character limit. A single page that does not fit that limit raises `DocumentTooLargeError`.

## Call

```python
from evupdf import PDFExtractor

extractor = PDFExtractor().config("http://127.0.0.1:8080", "issued-client-token")
result = extractor.extract_structured(
    "invoice.pdf",
    schema={
        "type": "object",
        "properties": {"invoice_number": {"type": "string"}},
        "required": ["invoice_number"],
    },
    session="invoice-1024",
)
print(result.data)
print(result.document.page_count)
```

## Gutachten

`extract_gutachten()` sends the English appraisal schema and a fixed instruction list. The instructions tell the inference agent to copy printed values, to keep one Ersatzteile row per spare part, and to leave missing prices null. They refuse a parts-catalog lookup and a product that is not printed. Each printed name in SERIEN-AUSSTATTUNG and SONDER-ZUBEHÖR is one product. When Restwert is missing and both replacement and repair are printed, residualPrice is replacement minus repair.

EvuPDF checks the reply against the schema. It then replaces `PBCchecklist` from the returned `products`. `salesChannels.finalPrice` is the parts auction, channel `ChannelTeileauktion`. Its maximum is the gross Restwert times 1.30 up to €10,000, 1.25 above €10,000 through €15,000, and 1.20 above €15,000. €10,000 uses 1.30 and €15,000 uses 1.25. Below €1,000 that band is not applied. `handlerPrice` is `ChannelHändlerankauf`, `auctionPrice` is `ChannelFahrzeugauktion`, and `privateHandlerPrice` is `ChannelPrivatverkauf`. Those three keep the estimated minimum and maximum from the reply. There is no `translation` object.

Pass `output_path` with the PDF path to write each unique embedded image into that directory. `imageExtracted` is added to the appraisal after the reply is checked. It is not part of the schema sent to the inference agent. A repeated letterhead is one file, and `pages` lists every page where it appears. Each `path` is the output directory you passed plus the file name, for example `assets/gutachten-1/page-20-1.jpg`.

```python
result = extractor.extract_gutachten(
    "gutachten.pdf",
    session="gutachten-1",
    output_path="assets/gutachten-1",
)
```
