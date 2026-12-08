"""Send one PDF to the Evuedit inference agent and save the Gutachten JSON.

Set the server in the terminal, then pass the PDF:

    export EVUEDIT_SERVER_URL="http://127.0.0.1:8080"
    export EVUEDIT_CLIENT_TOKEN="issued-client-token"
    python examples/test_evuedit.py path/to/file.pdf

``--url`` and ``--token`` override those variables for one run. The token is
not printed and is not written into the JSON. The filled document is saved
under ``output/<pdf-name>.gutachten.json``.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path

from evupdf import PDFExtractor
from evupdf.exceptions import AgentResponseError, EvuPDFError


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Test a PDF against the Evuedit inference agent.")
    parser.add_argument("pdf", type=Path, help="Path to the PDF")
    parser.add_argument(
        "--url",
        default="",
        help="Evuedit server URL. Overrides EVUEDIT_SERVER_URL.",
    )
    parser.add_argument(
        "--token",
        default="",
        help="Issued client token. Overrides EVUEDIT_CLIENT_TOKEN.",
    )
    parser.add_argument(
        "--session",
        default="",
        help="Planner session name. Defaults to the file name.",
    )
    parser.add_argument(
        "--output",
        default="",
        help="Directory for extracted images. Pass this with the PDF path.",
    )
    args = parser.parse_args(argv[1:])

    url = args.url.strip() or os.environ.get("EVUEDIT_SERVER_URL", "").strip()
    token = args.token.strip() or os.environ.get("EVUEDIT_CLIENT_TOKEN", "").strip()
    if not token:
        token = os.environ.get("EVUEDIT_SERVER_TOKEN", "").strip()
    if not url or not token:
        print(
            "Set EVUEDIT_SERVER_URL and EVUEDIT_CLIENT_TOKEN, or pass --url and --token.",
            file=sys.stderr,
        )
        return 2

    source = args.pdf
    session = args.session.strip() or source.stem
    output = Path("output")
    asset_dir = args.output.strip()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            result = PDFExtractor().config(url, token).extract_gutachten(
                source,
                session=session,
                output_path=asset_dir or None,
            )
    except AgentResponseError as exc:
        destination = Path("output") / f"{source.stem}.planner.txt"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(exc.output, encoding="utf-8")
        print(exc, file=sys.stderr)
        print(f"Raw planner reply written to {destination}", file=sys.stderr)
        return 1
    except EvuPDFError as exc:
        print(exc, file=sys.stderr)
        return 1

    destination = output / f"{source.stem}.gutachten.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(result.data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    data = result.data
    prices = data.get("prices") if isinstance(data.get("prices"), dict) else {}
    print(f"pages: {result.document.page_count}")
    print(f"manufacturer: {data.get('Manufacturer') or ''}")
    print(f"model: {data.get('Car Model') or ''}")
    print(f"vin: {data.get('Vin Number') or ''}")
    print(f"spare parts: {len(data.get('spareParts') or [])}")
    print(f"repair cost: {prices.get('repaircost')}")
    print(f"residual price: {prices.get('residualPrice')}")
    print(f"images: {len(data.get('imageExtracted') or [])}")
    print(f"wrote {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
