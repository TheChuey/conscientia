"""The text of documents that were read before, and a quick reader for PDFs.

Docling reads a page in about a second or more, so its results are kept by the file's content: a document is read again
only after it changed, wherever it is and whatever it is called. The texts are in ``tools/data/document_text/``
(gitignored), the least used ones are dropped first.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
from pathlib import Path

READER_VERSION = "1"  # a change to how documents are read makes the kept texts invalid
MAX_KEPT = 1000
_pdf_lock = threading.Lock()  # PyMuPDF can't be used from two threads at once


class DocumentTexts:
    """Keeps (text, pages) for a document's bytes. A problem with the folder only means that the document is read again."""

    def __init__(self, folder: Path | None = None) -> None:
        self.folder = Path(folder) if folder else Path(__file__).resolve().parent / "data" / "document_text"

    def _path(self, content: bytes, extension: str) -> Path:
        return self.folder / f"{hashlib.sha256(READER_VERSION.encode() + extension.encode() + content).hexdigest()}.json"

    def get(self, content: bytes, extension: str) -> tuple[str, int] | None:
        path = self._path(content, extension)
        try:
            found = json.loads(path.read_text(encoding="utf-8"))
            result = str(found["text"]), int(found["pages"])
            os.utime(path)  # used now, so it is dropped last
            return result
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def keep(self, content: bytes, extension: str, text: str, pages: int) -> None:
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            handle, temporary = tempfile.mkstemp(dir=self.folder, suffix=".tmp")
            try:
                with os.fdopen(handle, "w", encoding="utf-8") as stream:
                    json.dump({"text": text, "pages": pages}, stream, ensure_ascii=False)
                os.replace(temporary, self._path(content, extension))
            finally:
                Path(temporary).unlink(missing_ok=True)
            kept = sorted(self.folder.glob("*.json"), key=lambda path: path.stat().st_mtime)
            for path in kept[:-MAX_KEPT]:
                path.unlink(missing_ok=True)
        except OSError:
            pass


def quick_pdf(content: bytes) -> tuple[str, int] | None:
    """(text, pages) of a PDF whose pages all have normal text, or None when Docling should read it: a scanned page,
    a table with drawn lines (Docling keeps its rows and columns), or letters that can't be told."""
    try:
        import pymupdf
    except ImportError:
        return None
    try:
        with _pdf_lock, pymupdf.open(stream=content, filetype="pdf") as document:
            if document.needs_pass:
                return None
            pages = []
            for page in document:
                text = page.get_text().strip()
                area = abs(page.rect) or 1
                pictures = sum(abs(pymupdf.Rect(item["bbox"]) & page.rect) for item in page.get_image_info())
                if pictures > area / 2 and len(text) < 200:
                    return None
                if not text and (pictures or page.get_drawings()):
                    return None
                if text.count("\ufffd") > len(text) / 50:
                    return None
                if len(page.get_drawings()) > 3 and page.find_tables().tables:
                    return None
                pages.append(text)
            text = "\n\n".join(filter(None, pages))
            return (text, len(pages)) if text else None
    except Exception:
        return None


document_texts = DocumentTexts()
