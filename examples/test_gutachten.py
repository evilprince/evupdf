"""Print the appraisal response for a PDF.

Usage:
    python examples/test_gutachten.py
    python examples/test_gutachten.py path/to/file.pdf

The default file is gutachten1 .pdf in the project root. The response is the
meta.json shape and is printed only. Nothing is written to disk.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

from evupdf import PDFExtractor

_DEFAULT_PDF = Path(__file__).resolve().parent.parent / "gutachten1 .pdf"


def main(argv: list[str]) -> int:
    if len(argv) > 2:
        print("Usage: python examples/test_gutachten.py [path/to/file.pdf]", file=sys.stderr)
        return 2

    source = Path(argv[1]) if len(argv) == 2 else _DEFAULT_PDF
    with contextlib.redirect_stdout(io.StringIO()):
        document = PDFExtractor().extract(source).meta
    json.dump(document, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
