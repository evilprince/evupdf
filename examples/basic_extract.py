"""Extract a local PDF and write JSON beside it.

Usage:
    python examples/basic_extract.py path/to/file.pdf
"""

from __future__ import annotations

import sys
from pathlib import Path

from evupdf import PDFExtractor


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python examples/basic_extract.py path/to/file.pdf", file=sys.stderr)
        return 2

    source = Path(argv[1])
    result = PDFExtractor().extract(source)
    destination = source.with_suffix(".json")
    result.save_json(destination)
    print(result.data.model_dump_json(indent=2))
    print(result.text)
    print(f"Wrote {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
