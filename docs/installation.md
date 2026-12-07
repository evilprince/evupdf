# Installation

EvuPDF is maintained by Shubham Meena (`evaevilp`, shubham.iit17@gmail.com).

Python 3.10 or newer is required. The published package installs the extraction library and its required dependencies:

```bash
pip install evupdf
```

That command installs PyMuPDF 1.26 or newer, before 2.0. No separate OCR program, model download, or API key is required for digital PDF extraction.

From a source checkout:

```bash
python -m pip install -e ".[dev]"
```

The `dev` extra installs pytest, Ruff, and mypy. It is not needed to extract PDFs.

## PyMuPDF license

PyMuPDF is dual-licensed under the GNU AGPL-3.0 or a commercial license from Artifex. EvuPDF 0.5.1 depends on PyMuPDF 1.x, from 1.26 up to but not including 2.0, so the core install stays a text-extraction library. PyMuPDF 2.x also installs layout-model packages that this version does not use.

See `THIRD_PARTY_NOTICES.md` before you vendor or ship an application that imports EvuPDF.
