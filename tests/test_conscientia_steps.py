"""The pipeline steps of conscientia_steps: each step on its own with a stand-in host, the rules they share, and a
whole research squad run through LeadPattern with the network and the model stubbed."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

import orchestration.logic_orchestration as lo
from conscientia_steps import interface_conscientia_steps as steps
from conscientia_steps.interface_conscientia_steps import StepInput, StepServices
from orchestration.schemas_orchestration import OrchestrationRequest
from ragMemory import interface_ragMemory as rag
from squads.logic_squads import squad_architect
from tools import web_tools

REPO = Path(steps.PACKAGE_DIR).parent
TEA = ("Green tea holds about 30 milligrams of caffeine in a cup, which is less than half of what coffee holds.",
       "Black tea is made from the same plant, but its leaves are left to oxidise before they are dried.")
PAGE = f"<html><head><title>Tea facts</title><script>var x = 1;</script></head><body><nav>Home</nav><p>{TEA[0]}</p>" \
       f"<p>{TEA[1]}</p><footer>Terms</footer></body></html>"
CONTRACTS = {
    "execute-search-queries": ("queries", "urls"), "fetch-and-parse-url": ("url", "file_path"),
    "clean-web-page": ("url", "text"), "parse-pdf-document": ("pdf_url", "passages"), "chunk-passages": ("text", "passages"),
    "create-file": ("text", "file_path"), "read-and-inspect-file": ("file_path", "text"),
    "read-document": ("file_path", "text"),
    "append-log-entry": ("note", "file_path"), "archive-delete-file": ("file_path", "label"),
    "knowledge-index": ("passages", "document_id"), "contract-validator": ("contract", "label"),
    "check-evidence": ("pick_line", "verified_quote"), "assemble-deliverable": ("verified_quote", "text"),
}


def run(step_id, data=(), task="", contract=None, request="", passages=(), **services):
    return steps.run_step(step_id, StepInput(
        task=task, request=request, input_contract=contract or CONTRACTS[step_id][0], data=tuple(data),
        passages=tuple(passages), services=StepServices(**services)))


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "work").mkdir()
    return tmp_path / "work"


# --- The catalog and the shared rules ---------------------------------------------------------------

def test_the_catalog_holds_exactly_the_fourteen_steps_with_their_contracts():
    assert {step_id: (step.INPUT_CONTRACT, step.OUTPUT_CONTRACT) for step_id, step in steps.STEPS.items()} == CONTRACTS
    files = {path.stem for path in (steps.PACKAGE_DIR / "steps").glob("*.py")} - {"__init__"}
    assert files == {f"{step_id.replace('-', '_')}_step" for step_id in CONTRACTS}
    assert steps.get("create_file_step") is steps.get("create-file")
    assert all(kind in steps.CONTRACTS for pair in CONTRACTS.values() for kind in pair)


def test_the_package_uses_only_the_standard_library():
    for path in steps.PACKAGE_DIR.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and not node.level else []
            assert all(name.split(".")[0] in sys.stdlib_module_names for name in names), path


@pytest.mark.parametrize("step_id", CONTRACTS)
def test_a_step_with_nothing_to_work_on_fails_cleanly(step_id):
    out = run(step_id)
    assert (out.status, out.error, out.output_contract) == ("FAIL", False, CONTRACTS[step_id][1]) and out.message


@pytest.mark.parametrize("contract, reason", [("", "no input contract"), ("label", "Contract mismatch"), ("x", "no contract 'x'")])
def test_input_of_the_wrong_kind_is_refused(contract, reason):
    out = steps.run_step("create-file", StepInput(input_contract=contract, data=({"text": "x"},)))
    assert out.status == "FAIL" and reason in out.message


def test_both_builders_list_every_step():
    for name in ("frontend/static/js/squads/pipeline_model.js", "frontend/static/js/views/inventory_view.js",
                 "frontend/static/js/squad_developer.js"):
        code = (REPO / name).read_text(encoding="utf-8")
        assert all(f"'{step_id}'" in code for step_id in CONTRACTS), name
    listed = {step["id"]: step for step in squad_architect.list_steps()}
    assert listed["create-file"]["input_contract"]["kind"] == "text" and listed["create-file"]["folder_use"]


# --- Web search and research ------------------------------------------------------------------------

def test_search_runs_each_line_and_lists_an_address_once():
    asked = []

    def search(query):
        asked.append(query)
        if query == "broken":
            raise RuntimeError("no network")
        return [{"url": "https://www.tea.org/a/", "title": "A"}, {"url": f"https://tea.org/{len(asked)}", "title": "B"}]
    out = run("execute-search-queries", task="Search for:\n1. green tea\n- \"black tea\"\nbroken", search=search)
    assert asked == ["green tea", "black tea", "broken"]
    assert [record["url"] for record in out.data] == ["https://www.tea.org/a/", "https://tea.org/1", "https://tea.org/2"]
    assert out.ok and "'broken' failed: no network" in out.message


def test_fetch_saves_clean_text_in_the_runs_scratch_folder(folder):
    pages = {"https://a.org/tea": ("https://a.org/tea", "html", PAGE), "https://a.org/x.pdf": ("https://a.org/x.pdf", "pdf", b"%PDF")}
    out = run("fetch-and-parse-url", [{"url": url} for url in [*pages, "https://gone.org"]], fetch=lambda url: pages[url],
              workspace=str(folder), run_id="tr_1")
    [record] = out.data
    assert record["file_path"] == "scratch/tr-1/tea-facts.txt" and record["url"] == "https://a.org/tea"
    assert (folder / record["file_path"]).read_text(encoding="utf-8") == "\n\n".join(TEA)
    assert "this is a PDF" in out.message and "https://gone.org" in out.message


def test_fetch_opens_the_addresses_in_the_request_and_only_those_the_task_names():
    opened = []
    request = "Compare https://a.org/1 and https://a.org/2."
    for task in ("Open the pages", "Open https://a.org/2"):
        run("fetch-and-parse-url", request=request, task=task, fetch=lambda url: opened.append(url) or (url, "html", ""))
    assert opened == ["https://a.org/1", "https://a.org/2", "https://a.org/2"]




FAIR = """<html><head><title>Spring fair | Town</title><meta property="article:published_time" content="2027-03-04T14:30:00+01:00">
<script type="application/ld+json">{"@graph": [{"@type": "NewsArticle", "datePublished": "2020-01-01", "dateModified": "2027-03-05",
"comment": [{"startDate": "1999-01-01"}]}]}</script></head><body><nav><a href="/">Home</a><a href="/shop">Shop</a></nav><main>
<h1>Spring fair</h1><p>The town fair opens its gates again this year, with <a href="/m">music</a> and food for everybody who
comes along.</p><p>Advertisement</p><h2>Programme</h2><ul><li><time datetime="2027-05-01T19:00">May 1, 7 PM</time> Opening concert in the
park</li><li><time>May 2, 9 AM</time> Market in the old town square</li></ul><p>Tickets are sold at the door from
<time>10:30</time>, and there are only a few hundred of them left for sale this year.</p></main>
<footer>Cookie settings</footer></body></html>"""


def _clean(html, url="https://town.org/fair", **services):
    return run("clean-web-page", [{"url": url}], fetch=lambda asked: (asked, "html", html), **services)


@pytest.mark.parametrize("services", [{"article": web_tools.article_text}, {}], ids=["trafilatura", "standard library"])
def test_a_page_is_cleaned_and_keeps_its_dates_and_times(services):
    out = _clean(FAIR, **services)
    assert out.ok and out.data[0]["text"] == out.text and out.data[0]["url"] == "https://town.org/fair"
    assert "Published: 2027-03-04 14:30 (UTC+01:00)\nUpdated: 2027-03-05\nRead: " in out.text
    for kept in ("May 1, 7 PM", "May 2, 9 AM", "from 10:30, and", "with music and food", "Programme", "Opening concert"):
        assert kept in " ".join(out.text.split()), kept
    for gone in ("Home", "Shop", "Advertisement", "Cookie", "1999", "2020", "](", "<"):
        assert gone not in out.text, gone


def test_a_cleaned_page_keeps_its_structure():
    text = _clean(FAIR, article=web_tools.article_text).text
    assert text.count("# Spring fair") == 1 and "## Programme" in text and "- May 1, 7 PM Opening concert" in text


@pytest.mark.parametrize("marked, url, published", [
    ("", "https://a.org/tea", "not declared"),
    ("", "https://a.org/2026/3/04/tea", "2026-03-04"),
    ('<time datetime="2026-05-06">May 6</time>', "https://a.org/tea", "2026-05-06"),
    ('<time datetime="2026-05-06">May 6</time><time datetime="1998-02-28">1998</time>', "https://a.org/tea", "not declared"),
])
def test_a_publishing_date_is_never_guessed(marked, url, published):
    out = _clean(f"<html><title>Tea</title>{marked}<p>{TEA[0]}</p><p>{TEA[1]}</p></html>", url, article=web_tools.article_text)
    assert f"Published: {published}" in out.text


def test_code_on_a_page_is_left_alone():
    code = "```\n# Tea\n\nif x:\n    print\n```"
    assert code in _clean("<html></html>", article=lambda html, url: ("Tea", f"# Tea\n\nHow it works:\n\n{code}", {})).text


def test_pages_that_cannot_be_cleaned_are_named():
    pages = {"https://a.org/x.pdf": ("https://a.org/x.pdf", "pdf", b"%PDF"), "https://app.org": ("https://app.org", "html",
             "<html><body><p>Turn on JavaScript.</p></body></html>")}
    out = run("clean-web-page", [{"url": url} for url in [*pages, "https://gone.org"]], fetch=lambda url: pages[url])
    assert out.ok and len(out.data) == 1
    assert "this is a PDF" in out.message and "https://gone.org" in out.message and "may need a browser" in out.message


def test_pdf_pages_are_joined_and_keep_their_page_number(folder):
    fitz = pytest.importorskip("pymupdf")
    document = fitz.open()
    for text in ("Green tea holds caf-\nfeine, and a cup of it\nhas about 30 milligrams.", "The second page is about how black tea is dried."):
        document.new_page().insert_text((72, 72), text)
    (folder / "tea.pdf").write_bytes(document.tobytes())
    out = run("parse-pdf-document", [{"file_path": "tea.pdf"}], contract="file_path", workspace=str(folder),
              pdf_pages=web_tools.pdf_raw_pages)
    assert out.data[0]["quote"] == "Green tea holds caffeine, and a cup of it has about 30 milligrams."
    assert [(record["group_id"], record["letter"], record["page"]) for record in out.data] == [("1", "a", "1"), ("2", "a", "2")]


def test_numbering_is_capped_and_keeps_what_the_request_asks_about():
    filler = [f"Paragraph {number} talks about the weather in a small town and nothing else at all." for number in range(400)]
    out = run("chunk-passages", [{"text": "\n\n".join([*filler, TEA[0]]), "url": "https://a.org", "title": "A"}],
              request="How much caffeine is in green tea?")
    assert {record["group_id"] for record in out.data} <= {str(number) for number in range(1, 11)}
    assert len(out.data) <= 100 and max(record["letter"] for record in out.data) <= "j"
    assert TEA[0] in [record["quote"] for record in out.data] and "Left out" in out.message
    assert all(record["url"] == "https://a.org" for record in out.data)


# --- Files and knowledge ----------------------------------------------------------------------------

def test_create_keeps_an_existing_file_unless_told_to_overwrite(folder):
    def create(task, text="hello"):
        return run("create-file", [{"text": text}], task=task, workspace=str(folder))
    assert create("path: /workspace/out/a.md").data[0]["file_path"] == "out/a.md"
    assert create("path: out/a.md", "new").data[0]["file_path"] == "out/a-2.md"
    assert (folder / "out/a.md").read_text() == "hello\n"
    create("path: out/a.md\noverwrite: yes", "new")
    assert (folder / "out/a.md").read_text() == "new\n"
    assert not create("path: out/a.json").ok and not (folder / "out/a.json").exists()
    assert create("path: b.json", '{"a":1}').ok and json.loads((folder / "b.json").read_text()) == {"a": 1}


@pytest.mark.parametrize("path", ["../outside.txt", "/etc/outside.txt", "a/../../outside.txt", "bad|name.txt", "."])
def test_no_step_leaves_the_workspace_folder(folder, path):
    (folder.parent / "outside.txt").write_text("secret")
    for step_id, contract in (("create-file", "text"), ("read-and-inspect-file", None), ("append-log-entry", None),
                              ("archive-delete-file", None)):
        out = run(step_id, [{"text": "x"}] if step_id == "create-file" else (), contract=contract, workspace=str(folder),
                  task=f"path: {path}\nnote: hi")
        assert not out.ok, step_id
    assert (folder.parent / "outside.txt").read_text() == "secret" and not list(folder.iterdir())


def test_read_gives_all_lines_a_range_or_the_facts(folder):
    (folder / "t.csv").write_text("name,mg\ngreen,30\nblack,50\n", encoding="utf-8")

    def read(task):
        return run("read-and-inspect-file", task=f"path: t.csv\n{task}", workspace=str(folder))
    assert read("").text == "name,mg\ngreen,30\nblack,50\n" and "2 rows" in read("").message
    assert read("lines: 2-3").text == "green,30\nblack,50" and read("lines: 2").text == "green,30"
    assert not read("lines: 9-12").ok and "green,30" not in read("show: info").text


def test_read_document_reads_each_file_in_full_and_reports_the_unreadable():
    def reader(path):
        if path.endswith(".bad"):
            raise RuntimeError("not a readable document")
        return f"=== FILE: {path} ===\nType: Text\n\n--- CONTENT ---\nbody of {path}\n\n=== END {path} ==="
    out = run("read-document", [{"file_path": "a.txt"}, {"file_path": "b.bad"}, {"file_path": "c.md"}],
              read_document=reader)
    assert out.ok and out.output_contract == "text"
    assert "body of a.txt" in out.text and "body of c.md" in out.text
    assert "b.bad" in out.message and [record["file_path"] for record in out.data] == ["a.txt", "c.md"]


def test_read_document_block_formats_a_file_with_a_metadata_header(folder):
    from file_manager.interface_file_manager import file_backend
    from tools.interface_tools import read_document_block
    (folder / "note.txt").write_text("Alpha line.\n\nSecond paragraph.", encoding="utf-8")
    with file_backend.using_folder(str(folder), {}):
        block = read_document_block("note.txt")
    assert block.startswith("=== FILE: note.txt ===") and "Type: Text (.txt)" in block
    assert "Words: 4" in block and "--- CONTENT ---\nAlpha line." in block
    assert block.rstrip().endswith("=== END note.txt ===")


def test_read_document_reads_the_box_folder_when_no_file_is_named(folder):
    from file_manager.interface_file_manager import file_backend
    from tools.interface_tools import read_document_block
    (folder / "a.txt").write_text("Alpha.", encoding="utf-8")
    (folder / "b.md").write_text("# Beta\n\nBody.", encoding="utf-8")
    (folder / "pic.png").write_bytes(b"\x89PNG\r\n\x1a\n not really an image")
    with file_backend.using_folder(str(folder), {}):
        out = run("read-document", workspace=str(folder), read_document=read_document_block)
    assert out.ok and "2 files" in out.message
    assert "=== FILE: a.txt ===" in out.text and "=== FILE: b.md ===" in out.text
    assert "pic.png" not in out.text  # a non-text type is skipped, not read


def test_read_document_honours_the_box_file_limit():
    from conscientia_steps.steps import read_document_step as rd
    reader = lambda path: f"=== FILE: {path} ===\n--- CONTENT ---\nbody of {path}\n=== END {path} ==="
    many = [{"file_path": f"f{n}.txt"} for n in range(4)]

    def read_with(max_files=0, task=""):
        return steps.run_step("read-document", StepInput(task=task, input_contract="file_path", data=tuple(many),
                                                         max_files=max_files, services=StepServices(read_document=reader)))

    capped = read_with(max_files=2)                                  # the box's "Max files to read" field (node max_files)
    assert [record["file_path"] for record in capped.data] == ["f0.txt", "f1.txt"]
    assert "only the first 2" in capped.message and "4 files" in capped.message and "f2.txt" not in capped.text
    assert len(read_with(task="files: 2").data) == 2                 # a 'files: N' task line overrides too
    assert len(read_with().data) == 4                                # unset: the default of 5 covers all four
    assert rd.file_cap(StepInput(max_files=99)) == rd.CAP_RANGE[1]   # past the max (25) clamps down
    assert rd.file_cap(StepInput()) == rd.DEFAULT_MAX_FILES          # nothing set: the step's own default


def test_read_document_leaves_out_system_files(folder):
    for name in ("notes.txt", "desktop.ini", "Thumbs.db", ".DS_Store", "~$plan.docx"):
        (folder / name).write_text("x", encoding="utf-8")
    assert steps.readable_document_names(folder) == ["notes.txt"]


@pytest.mark.parametrize("content, text", [
    ("café “tea”".encode("cp1252"), "café “tea”"), ("café".encode("utf-8-sig"), "café"), ("café".encode("utf-16"), "café"),
])
def test_text_files_from_windows_programs_are_read(folder, content, text):
    from file_manager.interface_file_manager import file_backend
    from tools.interface_tools import workspace_files
    (folder / "note.txt").write_bytes(content)
    (folder / "data.xyz").write_bytes(b"PK\x03\x04\x00\x00")
    with file_backend.using_folder(str(folder), {}):
        assert workspace_files.read_document("note.txt")[1] == text
        with pytest.raises(ValueError, match="as text"):
            workspace_files.read_document("data.xyz")


def test_log_lines_are_only_ever_added(folder):
    (folder / "logs").mkdir()
    (folder / "logs/squad_log.txt").write_text("older line without an end", encoding="utf-8")
    for note in ("Found 3 pages", "Done"):
        assert run("append-log-entry", task=note, workspace=str(folder)).ok
    lines = (folder / "logs/squad_log.txt").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "older line without an end" and [line[21:] for line in lines[1:]] == ["Found 3 pages", "Done"]


def test_only_scratch_files_can_be_deleted_and_archived_files_stay(folder):
    for name in ("scratch/tr-1/a.txt", "scratch/tr-2/b.txt", "mine.txt"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(name)

    def clean(task):
        return run("archive-delete-file", task=task, workspace=str(folder), run_id="tr_1")
    refused = clean("path: mine.txt\naction: delete")
    assert not refused.ok and "only scratch files" in refused.message and (folder / "mine.txt").is_file()
    assert clean("path: mine.txt").data == ({"label": "ARCHIVED"},)
    assert [path.read_text() for path in (folder / "archive").rglob("mine.txt")] == ["mine.txt"]
    assert clean("files: scratch\naction: delete").data == ({"label": "DELETED"},)
    assert not (folder / "scratch/tr-1/a.txt").exists() and (folder / "scratch/tr-2/b.txt").is_file()


def test_knowledge_gets_one_document_for_each_source():
    added = {}
    data = [{"quote": TEA[0], "url": "https://a.org", "title": "Tea", "page": "2"}, {"quote": TEA[1], "url": "https://a.org", "title": "Tea"},
            {"quote": "Another source.", "url": "https://b.org", "title": "Tea"}]
    out = run("knowledge-index", data, contract="verified_quote", index=lambda title, text: added.update({title: text}) or f"manual:{title}")
    assert list(added) == ["Tea", "Tea (2)"] and f"(p.2) {TEA[0]}" in added["Tea"]
    assert [record["document_id"] for record in out.data] == ["manual:Tea", "manual:Tea (2)"]


# --- Safeguards --------------------------------------------------------------------------------------

def test_a_handoff_that_does_not_fit_stops_the_run():
    handoff = {"producer": "a", "output_contract": "urls", "consumer": "b", "input_contract": "url"}
    assert run("contract-validator", [handoff]).data == ({"label": "PASS"},)
    out = run("contract-validator", [{**handoff, "input_contract": "text"}])
    assert (out.status, out.halt) == ("FAIL", True) and "b needs 'text', but a gives 'urls'" in out.message


PASSAGES = [{"group_id": "2", "letter": letter, "quote": quote, "url": "https://a.org", "title": "Tea", "page": "4"}
            for letter, quote in zip("ab", TEA)]


@pytest.mark.parametrize("reply, quotes", [
    ("PICK 2 b", [TEA[1]]),
    ("Here you go:\n- **PICK 2 a, b**", list(TEA)),
    ('PICK 2 a "about 30 milligrams of caffeine"', ["about 30 milligrams of caffeine"]),
    ("NONE nothing about herbal tea", []),
])
def test_real_picks_and_quotes_pass(reply, quotes):
    out = run("check-evidence", [{"text": reply}], contract="text", passages=PASSAGES)
    assert out.ok and [record["quote"] for record in out.data] == quotes


@pytest.mark.parametrize("reply, reason", [
    ("PICK 3 a", "no such passage"), ("PICK 2 c", "no such passage"), ("PICK 2", "names no passage"),
    ('PICK 2 a "about 90 milligrams of caffeine"', "not in that passage"),
    ('PICK 2 a "its leaves are left to oxidise"', "not in that passage"),   # it is in 2 b
    ('PICK 2 a\nThe page says "tea cures every known illness".', "in none of the passages"),
    ("Tea has caffeine.", "There is no PICK line"),
])
def test_made_up_picks_and_quotes_fail(reply, reason):
    out = run("check-evidence", [{"text": reply}], contract="text", passages=PASSAGES)
    assert not out.ok and reason in out.message and not out.data


def test_the_report_holds_only_checked_quotes_with_their_source():
    out = run("assemble-deliverable", PASSAGES, task="title: Tea notes")
    assert out.text == (f"# Tea notes\n\n## Tea\n\n> {TEA[0]} [1, p. 4]\n\n> {TEA[1]} [1, p. 4]\n\n## Sources\n\n"
                        "1. Tea. https://a.org")


# --- In a squad run ----------------------------------------------------------------------------------

PICKER = "evidence-picker"


def _squad_run(monkeypatch, folder, tasks, replies=(), extra_edges=(), page=PAGE, request="How much caffeine is in green tea?",
               settings=None):
    """Run a squad whose Lead sends ``tasks`` ([(agent, task)]) in order; ``replies`` are the picker's."""
    decisions = iter([*({"action": "delegate", "agent": agent, "task": task, "outcome": "none"} for agent, task in tasks),
                      {"action": "finish", "agent": "none", "task": "", "outcome": "complete"}])
    blank = {"assessment": "", "expected_output": "", "note": ""}
    replies, prompts = iter(replies), []
    monkeypatch.setattr(lo.LeadPattern, "_decide", lambda self, state: {**blank, **next(decisions)})
    monkeypatch.setattr(lo.LeadPattern, "_consolidate", lambda self, state: "Done.")
    load = lo.subagent_runner.load_agent
    monkeypatch.setattr(lo.subagent_runner, "load_agent", lambda agent: (
        {"name": "Picker", "description": "Picks passages", "tools": []}, "Pick passages.") if agent == PICKER else load(agent))
    monkeypatch.setattr(lo.subagent_runner, "run_agent_turn", lambda agent, prompt, *args, **kwargs: (
        prompts.append(prompt), next(replies))[1])
    monkeypatch.setattr(lo.tool_catalog, "get_tools", lambda names: [lambda **args: json.dumps(
        {"results": [{"title": "Tea facts", "url": "https://a.org/tea"}]})])
    monkeypatch.setattr(web_tools, "_fetch_page", lambda url, client: (url, "html", page))
    order = list(dict.fromkeys(agent for agent, _ in tasks))
    nodes = [{"agent": agent, "folder": str(folder), **(settings or {}).get(agent, {})} for agent in order]
    squad = {"squad_id": "t", "id": "t", "name": "T", "primary_agent": "research-lite-lead", "subagents": order,
             "default_pattern": "lead", "pipeline": {"nodes": nodes, "limits": {"max_cycles": 20}, "edges": [
                 *map(list, zip(["START", *order], [*order, "FINISH"])), *map(list, extra_edges)]}}
    monkeypatch.setattr(lo.squad_registry, "get_squad", lambda squad_id: squad)
    result = lo.LeadPattern().execute(OrchestrationRequest(
        user_query=request, squad_id="research-lite", primary_agent="research-lite-lead"))
    return result, prompts


def test_a_research_squad_goes_from_a_search_to_a_checked_report(folder, monkeypatch):
    indexed = {}
    monkeypatch.setattr(rag, "add_text", lambda title, text, source=None: indexed.update({title: text}) or {})
    result, prompts = _squad_run(monkeypatch, folder, [
        ("execute-search-queries", "green tea caffeine"), ("contract-validator", "Check the handoff"),
        ("fetch-and-parse-url", "Save the pages"), ("read-and-inspect-file", "Read them"), ("chunk-passages", "Number them"),
        (PICKER, "Pick what answers the question"), ("check-evidence", "Check the picks"),
        (PICKER, "Fix the picks"), ("check-evidence", "Check the picks"),
        ("assemble-deliverable", "title: Caffeine in tea"), ("create-file", "path: reports/tea.md"),
        ("append-log-entry", "Report written"), ("knowledge-index", "Keep it"),
        ("archive-delete-file", "files: scratch\naction: delete"),
    ], replies=["PICK 7 a", "PICK 1 a"], extra_edges=[("check-evidence", PICKER)])
    ledger = result.result_payload["ledger"]
    assert [(task["agent"], task["error"]) for task in ledger if task["status"] != "done"] == [
        ("check-evidence", "The evidence check found problems:\n- PICK 7 a: there is no such passage.")]
    assert f"a) {TEA[0]}" in prompts[0] and "Reply with one line" in prompts[0]      # the numbered list and the format
    assert "PICK 7 a: there is no such passage" in prompts[1] and f"a) {TEA[0]}" in prompts[1]
    report = (folder / "reports/tea.md").read_text(encoding="utf-8")
    assert f"> {TEA[0]} [1]" in report and "1. Tea facts. https://a.org/tea" in report and TEA[1] not in report
    assert report.strip() == result.result_payload["last_work"]["text"]          # the squad's deliverable stays the report
    assert "Report written" in (folder / "logs/squad_log.txt").read_text(encoding="utf-8")
    assert TEA[0] in indexed["tea"] and not list((folder / "scratch").rglob("*.txt"))


def test_an_agent_gets_the_cleaned_page_in_its_prompt(folder, monkeypatch):
    sentences = " ".join(f"Tea garden number {number} lies on the northern slope of the valley." for number in range(400))
    page = FAIR.replace("</main>", f"<p>{sentences}</p></main>")
    _, prompts = _squad_run(monkeypatch, folder, [("clean-web-page", "Open the page"), (PICKER, "Sum up the page")],
                            replies=["A fair."], page=page, request="What is on at https://town.org/fair?")
    given = prompts[0].split("Input from the previous step (T1, clean-web-page):")[1]
    assert "Published: 2027-03-04 14:30 (UTC+01:00)" in given and "May 1, 7 PM" in given
    assert "garden number 100 " in given and "[truncated]" in given and "garden number 399 " not in given
    assert 12_000 < len(given) < 13_000    # not cut at the 3,000 characters other results get


@pytest.mark.parametrize("settings, limit", [({}, 8000), ({"context_chars": 5000}, 5000)])
def test_an_agent_gets_the_documents_up_to_the_limit_and_the_handoff_says_so(folder, monkeypatch, settings, limit):
    handoffs, post = [], lo.squad_scratchpad.post
    monkeypatch.setattr(lo.squad_scratchpad, "post", lambda *args, **kwargs: (
        handoffs.append(json.loads(args[4])) if args[2] == "handoff" else None, post(*args, **kwargs))[1])
    for number in range(3):
        (folder / f"d{number}.txt").write_text(f"Start {number}. " + "word " * 2000, encoding="utf-8")
    _, prompts = _squad_run(monkeypatch, folder, [("read-document", "Read them"), (PICKER, "Sum them up")],
                            replies=["Done."], settings={"read-document": settings})
    given = prompts[0].split("Input from the previous step (T1, read-document):")[1]
    assert limit < len(given) < limit + 1000 and "[truncated]" in given
    assert handoffs[1]["input"]["chars_shown"] == limit and handoffs[1]["input"]["chars_total"] > 30_000


def test_a_mismatch_the_validator_finds_stops_the_run(folder, monkeypatch):
    result, _ = _squad_run(monkeypatch, folder, [
        ("execute-search-queries", "green tea"), ("contract-validator", "Check"), ("chunk-passages", "Number them")])
    assert [task["agent"] for task in result.result_payload["ledger"]] == ["execute-search-queries", "contract-validator"]
    assert result.status != "success" and "chunk-passages needs 'text', but execute-search-queries gives 'urls'" in result.final_answer


def test_a_part_works_on_what_a_step_found(folder, monkeypatch):
    monkeypatch.setattr(lo, "serialized_ollama_chat", lambda **kwargs: {"message": {"content": "PICK 1 a"}})
    result, _ = _squad_run(monkeypatch, folder, [
        ("execute-search-queries", "green tea"), ("append-log-entry", "Searched"), ("page-reader", "How much caffeine?")])
    assert result.result_payload["exchanges"][2]["inputs"][0]["url"] == "https://a.org/tea"


@pytest.mark.parametrize("task, request_, name", [
    ("Write it to a file named 'node-support.txt'.", "", "node-support.txt"),
    ("path: a/b.md", "Save it as other.txt", "a/b.md"),
    ("Write the file", "Save the pages in notes/tea.txt please", "notes/tea.txt"),
    ("Turn old.txt into new.txt", "Tea", "reports/tea.md"),  # two names: which one is meant is not clear
    ("Save https://a.org/page.html", "Tea", "reports/tea.md"),
])
def test_a_file_named_in_a_sentence_gets_that_name(folder, task, request_, name):
    out = run("create-file", [{"text": "Tea."}], task=task, request=request_, contract="text", workspace=str(folder))
    assert out.data[0]["file_path"] == name
