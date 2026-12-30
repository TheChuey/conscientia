"""Documents are read once until they change, and PDFs with normal text don't need Docling."""

from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from tools import document_text, logic_tools

pymupdf = pytest.importorskip("pymupdf")


@pytest.fixture
def reads(tmp_path, monkeypatch):
    """The files Docling (a stand-in) was asked to read."""
    from file_manager.interface_file_manager import file_backend
    (tmp_path / "docs").mkdir()
    asked = []

    def convert(path):
        asked.append(path)
        return SimpleNamespace(document=SimpleNamespace(export_to_markdown=lambda: f"Docling read {len(asked)}", pages=[1]))

    monkeypatch.setattr(document_text.document_texts, "folder", tmp_path / "kept")
    monkeypatch.setattr(logic_tools.workspace_files, "_get_docling_converter", lambda: SimpleNamespace(convert=convert))
    with file_backend.using_folder(str(tmp_path / "docs"), {}):
        yield SimpleNamespace(folder=tmp_path / "docs", asked=asked, read=logic_tools.workspace_files.read_document)


def _pdf(draw):
    with pymupdf.open() as document:
        draw(document.new_page())
        return document.tobytes()


def _table(page):
    for cell in range(9):
        page.insert_text((60 + cell % 3 * 67, 90 + cell // 3 * 30), f"v{cell}")
    for at in range(4):
        page.draw_line((50, 70 + at * 30), (250, 70 + at * 30))
        page.draw_line((50 + at * 66.6, 70), (50 + at * 66.6, 160))


def _scan(page):
    picture = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 50), False)
    picture.clear_with(200)
    page.insert_image(page.rect, pixmap=picture)


def test_a_document_is_read_again_only_after_it_changed(reads):
    (reads.folder / "a.docx").write_bytes(b"one")
    assert [reads.read("a.docx")[1] for _ in range(2)] == ["Docling read 1"] * 2
    (reads.folder / "b.docx").write_bytes(b"one")                # the same content under another name
    source, text = reads.read("b.docx")
    assert text == "Docling read 1" and source["pages"] == 1 and source["path"] == "b.docx"
    (reads.folder / "a.docx").write_bytes(b"two")
    assert reads.read("a.docx")[1] == "Docling read 2" and len(reads.asked) == 2


def test_a_pdf_with_normal_text_does_not_need_docling(reads):
    (reads.folder / "a.pdf").write_bytes(_pdf(lambda page: page.insert_text((60, 90), "Green tea has caffeine.")))
    source, text = reads.read("a.pdf")
    assert text == "Green tea has caffeine." and source["pages"] == 1 and not reads.asked


@pytest.mark.parametrize("draw", [_table, _scan])
def test_docling_reads_scans_and_tables(reads, draw):
    (reads.folder / "a.pdf").write_bytes(_pdf(draw))
    assert reads.read("a.pdf")[1] == "Docling read 1"


def test_the_least_used_texts_are_dropped_first(tmp_path, monkeypatch):
    monkeypatch.setattr(document_text, "MAX_KEPT", 2)
    texts = document_text.DocumentTexts(tmp_path)
    for number, name in enumerate((b"a", b"b")):
        texts.keep(name, ".docx", "text", 1)
        os.utime(texts._path(name, ".docx"), (number, number))
    texts.get(b"a", ".docx")
    texts.keep(b"c", ".docx", "text", 1)
    assert [bool(texts.get(name, ".docx")) for name in (b"a", b"b", b"c")] == [True, False, True]


def test_the_tool_catalog_does_not_load_it_as_a_plugin():
    from core_engine.logic_core_engine import ToolCatalog

    assert "document_text.py" in ToolCatalog.NON_PLUGIN_FILES
