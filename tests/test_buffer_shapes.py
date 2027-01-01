"""Shapes: what a buffer turns its data into for the box after it. Finding data in messy text, the arrows, and runs
with a stubbed model."""

from __future__ import annotations

import pytest

import orchestration.logic_orchestration as lo
from parts.logic_parts import PartResult
from squads import logic_buffer_shapes as shapes
from squads.logic_squad_folders import normalize_pipeline, validate_pipeline
from squads.logic_squads import squad_architect
from squads.schemas_squads import ArrowCheckRequest, BufferDraft
from tests.test_squad_buffer import AGENT, READ, WRITE, _buffer, squad  # noqa: F401 (squad is a fixture)


def _urls(text, **options):
    return [record["url"] for record in shapes.addresses_in(text, **options)]


def _section(text="", kind="text", box=AGENT, records=None, **fields):
    held = {"kind": kind, "box": box, "name": box, "title": fields.get("title", "Doc"), "text": text}
    return {**held, "records": records} if records is not None else {**held, "fields": fields}


# --- Finding data in text ------------------------------------------------------------------------------

@pytest.mark.parametrize("text, found", [
    ("See https://a.org/tea. Then (https://b.org/x), and <https://c.org/y>!", ["https://a.org/tea", "https://b.org/x", "https://c.org/y"]),
    ("https://en.wikipedia.org/wiki/Tea_(plant) and (see https://en.wikipedia.org/wiki/Tea_(plant))", ["https://en.wikipedia.org/wiki/Tea_(plant)"]),
    ("**https://a.org/x** \"https://b.org/y\", `https://c.org/z`", ["https://a.org/x", "https://b.org/y", "https://c.org/z"]),
    ("Go to www.a.org/tea; mail me@www.b.org", ["https://www.a.org/tea"]),
    ("https://a.org/x http://www.a.org/x/ https://a.org/x#top", ["https://a.org/x"]),
    ("https://a.org/find?q=tea&page=2, https://a.org/find?q=tea&page=3", ["https://a.org/find?q=tea&page=2", "https://a.org/find?q=tea&page=3"]),
    ("no address, only a.txt and http://", []),
])
def test_addresses_are_found_without_the_sentence_around_them(text, found):
    assert _urls(text) == found


def test_a_markdown_link_gives_its_title_and_only_pdfs_go_to_a_pdf_reader():
    assert shapes.addresses_in("[All about tea](https://a.org/tea_(1))") == [
        {"url": "https://a.org/tea_(1)", "pdf_url": "https://a.org/tea_(1)", "title": "All about tea"}]
    text = "https://a.org/page https://a.org/r.pdf?v=2 https://arxiv.org/pdf/2401.1"
    assert _urls(text, pdf_only=True) == ["https://a.org/r.pdf?v=2", "https://arxiv.org/pdf/2401.1"]


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "work"
    (root / "notes").mkdir(parents=True)
    for name in ("a.py", "ladder safety.txt", "notes/tea plan v1.2.md", "safety.txt"):
        (root / name).write_text("x")
    (tmp_path / "secret.txt").write_text("x")
    return root


@pytest.mark.parametrize("text, found", [
    ("Read a.py, then missing.py.", ["a.py"]),
    ("Please read the ladder safety.txt file first", ["ladder safety.txt"]),
    ("- `ladder safety.txt`\n- \"notes/tea plan v1.2.md\"\n- a.py", ["ladder safety.txt", "notes/tea plan v1.2.md", "a.py"]),
    ("notes\\tea plan v1.2.md and a.py and a.py", ["notes/tea plan v1.2.md", "a.py"]),
    ("../secret.txt /etc/passwd.txt https://x.org/a.py", []),
    ("/workspace/a.py", ["a.py"]),
])
def test_only_files_that_exist_in_the_folder_are_found(folder, text, found):
    assert [record["file_path"] for record in shapes.files_in(text, folder)] == found


def test_a_file_that_text_was_read_from_counts_and_a_box_gets_only_the_types_it_reads(folder):
    read = _section("The text names safety.txt", box=READ, file_path="a.py", title="a.py")
    assert [r["file_path"] for r in shapes.shaped([read], box="file-reader", input_kind="file_path", folder=folder).records] == ["a.py"]
    named = _section("a.py and safety.txt")
    assert [r["file_path"] for r in shapes.shaped([named], box="code-reviewer", input_kind="file_path", folder=folder).records] == ["a.py"]


def test_lines_become_searches_but_paragraphs_and_headings_do_not():
    text = "# Plan\nHere are the searches:\n1. green tea history\n2) \"tea ceremony\"\n- green tea history\n"
    assert [r["query"] for r in shapes.searches_in(text)] == ["green tea history", "tea ceremony"]
    assert shapes.searches_in("word " * 60) == [] and [r["query"] for r in shapes.searches_in("green tea\nblack tea")] == ["green tea", "black tea"]


def test_a_documents_lines_are_not_searches(folder):
    for agents, count in (([AGENT], 1), ([], 0)):
        assert len(shapes.shaped([_section("green tea")], box="web-searcher", input_kind="query", folder=folder, agents=agents).records) == count


def test_passages_are_written_with_their_source(folder):
    section = _section("raw", kind="passages", records=[{"quote": "Tea is green.", "title": "Tea", "url": "https://a.org", "page": 3}])
    (record,) = shapes.shaped([section], box=WRITE, input_kind="text", folder=folder).records
    assert record["text"] == "> Tea is green.\n\nSource: Tea (page 3) https://a.org"
    links = _section("raw", kind="url", records=[{"url": "https://a.org", "title": "A"}, {"url": "https://b.org"}])
    assert shapes.written(links)[0]["text"] == "- A https://a.org\n- https://b.org"


def test_two_kinds_are_joined_and_an_address_that_was_only_the_source_is_not_opened_again(folder):
    links = _section(kind="url", box="web-searcher", records=[{"url": "https://a.org", "title": "A"}])
    text = _section("Also https://b.org and https://a.org/.")
    found = shapes.shaped([links, text], box="page-reader", input_kind="url", folder=folder)
    assert [r["url"] for r in found.records] == ["https://a.org", "https://b.org"] and (found.used, found.changed) == (2, True)
    quotes = _section(kind="passages", records=[{"quote": "See https://c.org", "url": "https://read-already.org"}, ])
    assert [r["url"] for r in shapes.shaped([quotes], box="page-reader", input_kind="url", folder=folder).records] == ["https://c.org"]


def test_data_that_fits_is_not_touched_and_as_is_changes_nothing(folder):
    links = [{"url": "https://a.org"}, {"url": "https://a.org"}]
    found = shapes.shaped([_section(kind="urls", records=links)], box="page-reader", input_kind="url", folder=folder)
    assert (found.kind, found.records, found.changed) == ("urls", links, False)
    assert not shapes.shaped([{**_section("https://a.org"), "as_is": True}], box="page-reader", input_kind="url", folder=folder).records


def test_a_file_that_is_only_mentioned_is_never_archived(folder):
    assert not shapes.shaped([_section("a.py is important")], box="archive-delete-file", input_kind="file_path", folder=folder).records


# --- The arrows ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("source, target, level, words", [
    (AGENT, "page-reader", "check", "picks them out"), (READ, "clean-web-page", "check", "picks them out"),
    (AGENT, "pdf-reader", "check", "PDF addresses"), (AGENT, "file-reader", "check", "passes on those in"),
    (AGENT, "web-searcher", "check", "as one search"), ("page-reader", WRITE, "ok", "as text"),
    (READ, "web-searcher", "check", "does not get"), ("web-searcher", "file-reader", "break", "needs file paths"),
    (AGENT, "command-runner", "break", "list of commands"), (AGENT, "archive-delete-file", "check", "does not use"),
    ("web-searcher", "page-reader", "ok", "gets the sections"), (AGENT, "knowledge-doc-reader", "break", "plain text")])
def test_an_arrow_says_what_the_buffer_does(source, target, level, words):
    def check(**changes):
        return squad_architect.check_arrows(ArrowCheckRequest(
            members=[source, target], edges=[], buffers=[BufferDraft(**_buffer([source], [target], **changes))]))["arrows"][0]
    arrow = check()
    assert (arrow["level"], words in arrow["message"]) == (level, True), arrow["message"]
    if words == "picks them out":
        assert check(shape="as_is")["level"] == "break"


def test_an_older_buffer_matches_the_next_box_and_a_wrong_shape_is_refused():
    pipeline = normalize_pipeline({"nodes": [{"agent": "a"}, {"agent": "b"}], "edges": [["START", "a"], ["b", "FINISH"]],
                                   "buffers": [{"id": "BUFFER-a", "from": ["a"], "to": ["b"]}]})
    assert pipeline["buffers"][0]["shape"] == "match" and validate_pipeline(pipeline, "lead", ["a", "b"]) == []
    pipeline["buffers"][0]["shape"] = "magic"
    assert any("shape" in problem for problem in validate_pipeline(pipeline, "lead", ["a", "b"]))


# --- In a run ------------------------------------------------------------------------------------------

def _part_run(monkeypatch, seen):
    monkeypatch.setattr(lo.part_api, "run_part", lambda part, task, context: (seen.append(task.input), PartResult(
        part_id="x", status="success", deliverable=[{"quote": "ok", "title": "t"}]))[1])


def test_a_part_opens_the_addresses_an_agent_wrote(squad, monkeypatch):
    seen = []
    _part_run(monkeypatch, seen)
    result = squad([AGENT, "page-reader"], [_buffer([AGENT], ["page-reader"])],
                   turn=lambda prompt, **kwargs: "Good pages: [Tea](https://a.org/tea), https://b.org.")
    assert [item["url"] for item in seen] == ["https://a.org/tea", "https://b.org"] and seen[0]["title"] == "Tea"
    (shape,) = result.result_payload["buffers"][0]["shaped"]
    assert (shape["found"], shape["used"], shape["held"], shape["changed"]) == (2, 1, 1, True)
    assert [item["url"] for item in result.result_payload["exchanges"][1]["inputs"]] == ["https://a.org/tea", "https://b.org"]


@pytest.mark.parametrize("target", ["page-reader", "clean-web-page"])
def test_a_box_stops_with_the_reason_when_there_is_nothing_for_it(squad, monkeypatch, target):
    seen = []
    _part_run(monkeypatch, seen)
    result = squad([AGENT, target], [_buffer([AGENT], [target])], turn=lambda prompt, **kwargs: "I found no pages.")
    task = result.result_payload["exchanges"][1]
    assert task["status"] == "failed" and "nothing like that in what 'Shelf' holds (1 section" in task["error"] and seen == []


def test_a_step_reads_the_files_an_agent_named_in_its_own_folder(squad):
    (squad.docs / "tea notes.txt").write_text("Tea is green.", encoding="utf-8")
    (squad.docs / "other.txt").write_text("Coffee.", encoding="utf-8")
    result = squad([AGENT, READ], [_buffer([AGENT], [READ])], turn=lambda prompt, **kwargs: "Read tea notes.txt please.")
    out = result.result_payload["exchanges"][1]
    assert out["inputs"] == [{"file_path": "tea notes.txt", "title": "tea notes.txt"}]
    assert "Tea is green." in out["records"][0]["text"] and len(out["records"]) == 1


def test_a_searcher_without_a_search_line_uses_the_request(squad, monkeypatch):
    seen = []
    _part_run(monkeypatch, seen)
    squad([AGENT, "web-searcher"], [_buffer([AGENT], ["web-searcher"])], turn=lambda prompt, **kwargs: "long " * 60)
    squad([AGENT, "web-searcher"], [_buffer([AGENT], ["web-searcher"])], turn=lambda prompt, **kwargs: "- green tea\n- black tea")
    assert [item["query"] for item in seen] == ["Sum it up", "green tea", "black tea"]
