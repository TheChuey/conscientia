"""The squad designer's arrows: the rules for each handoff, saving a squad made of parts, and the record
of what really went over each arrow in a Lead run. The Lead and the part's model are stubbed."""

from __future__ import annotations

import json

import pytest

import orchestration.logic_orchestration as lo
from orchestration.logic_exchanges import unbacked
from orchestration.schemas_orchestration import OrchestrationRequest
from squads.logic_squad_folders import squad_manager
from squads.logic_squads import squad_architect
from squads.schemas_squads import ArrowCheckRequest, FolderAgentDraft, SquadFolderSave


def _level(source, target):
    members = [node for node in (source, target) if node not in ("START", "FINISH")]
    reply = squad_architect.check_arrows(ArrowCheckRequest(members=members, edges=[(source, target)]))
    return reply["arrows"][0]["level"]


@pytest.mark.parametrize("source, target, level", [
    ("START", "web-searcher", "ok"),
    ("START", "page-reader", "break"),             # START has no web address to give
    ("START", "save-file", "break"),               # nothing to save yet
    ("web-searcher", "page-reader", "ok"),
    ("web-searcher", "pdf-reader", "check"),       # a web address may or may not be a PDF
    ("START", "pdf-reader", "break"),
    ("web-searcher", "file-reader", "break"),      # url is not a file path
    ("rag-retriever", "knowledge-doc-reader", "break"),
    ("page-reader", "save-file", "ok"),
    ("START", "execute-search-queries", "ok"),     # the Lead writes the searches in its task
    ("START", "fetch-and-parse-url", "check"),     # only when the request holds an address
    ("START", "chunk-passages", "break"),
    ("execute-search-queries", "fetch-and-parse-url", "ok"),
    ("execute-search-queries", "page-reader", "ok"),
    ("execute-search-queries", "pdf-reader", "check"),
    ("fetch-and-parse-url", "chunk-passages", "break"),   # a path is not the text inside the file
    ("fetch-and-parse-url", "read-and-inspect-file", "ok"),
    ("START", "clean-web-page", "check"),
    ("web-searcher", "clean-web-page", "ok"),
    ("clean-web-page", "chunk-passages", "ok"),
    ("clean-web-page", "FINISH", "ok"),
    ("page-reader", "chunk-passages", "ok"),
    ("page-reader", "check-evidence", "break"),    # nobody picked anything
    ("page-reader", "append-log-entry", "check"),  # it logs the Lead's note, not the passages
    ("file-finder", "command-runner", "break"),
    ("web-searcher", "FINISH", "check"),           # addresses only: the Lead may invent the content
    ("page-reader", "FINISH", "ok"),
    ("page-reader", "no-such-agent", "break"),
])
def test_arrow_levels(source, target, level):
    assert _level(source, target) == level


def test_a_check_or_log_step_lets_the_data_before_it_through():
    def levels(*members):
        edges = list(zip(["START", *members], [*members, "FINISH"]))
        return [arrow["level"] for arrow in squad_architect.check_arrows(
            ArrowCheckRequest(members=list(members), edges=edges))["arrows"]]

    assert levels("web-searcher", "contract-validator", "page-reader") == ["ok", "ok", "ok", "ok"]
    assert levels("web-searcher", "contract-validator", "file-reader")[2] == "break"
    assert levels("page-reader", "append-log-entry", "chunk-passages")[2] == "ok"


def test_an_agent_that_is_not_saved_yet_can_be_checked():
    reply = squad_architect.check_arrows(ArrowCheckRequest(
        members=["page-reader", "my-writer"], new_agents={"my-writer": "My Writer"}, edges=[("page-reader", "my-writer")]))
    assert reply["arrows"][0]["level"] == "check" and "My Writer" in reply["arrows"][0]["message"]


def test_check_arrows_reports_loops_and_pipeline_problems():
    reply = squad_architect.check_arrows(ArrowCheckRequest(
        lead="a-lead", members=["file-finder", "file-reader"],
        edges=[("START", "file-finder"), ("file-finder", "file-reader"), ("file-reader", "file-finder")]))
    assert [arrow["loop"] for arrow in reply["arrows"]] == [False, True, True]
    assert any("FINISH" in problem for problem in reply["problems"])


def test_unbacked_lists_only_facts_missing_from_the_data():
    evidence = ['{"url": "https://who.int/measles", "text": "About 1,300 cases in 14 days. \\"Wash your hands often.\\""}']
    assert unbacked('See https://who.int/measles: 1300 cases, 14 days, "wash your hands often".', evidence) == []
    assert unbacked('See https://who.int/other: 130 cases in report.pdf, "it is always fatal".', evidence) == [
        "https://who.int/other", "it is always fatal", "report.pdf", "130"]
    assert unbacked("30 seconds, 45 tries, 46 more", ["thirty seconds and forty-five tries"]) == ["46"]


@pytest.fixture
def part_squad(tmp_path, monkeypatch):
    """A squad of two parts, saved through the designer's own save call into a temporary library."""
    monkeypatch.setattr(type(squad_manager), "SQUAD_ROOT", tmp_path / "squads")
    monkeypatch.setattr(lo.squad_registry, "_validate_definition", lambda *args: None)
    draft = SquadFolderSave(
        name="Arrow Test", lead=FolderAgentDraft(agent_id="arrow-test-lead", name="Lead", prompt="Lead the squad."),
        members=[FolderAgentDraft(agent_id="file-finder", name="File Finder"),
                 FolderAgentDraft(agent_id="file-reader", name="File Reader")])
    squad_architect.save_folder("arrow-test", draft)
    return tmp_path / "squads" / "arrow-test"


def test_saving_a_squad_of_parts_writes_no_file_for_the_parts(part_squad):
    assert sorted(path.name for path in part_squad.iterdir()) == ["arrow-test-lead.md", "squad.json"]
    assert json.loads((part_squad / "squad.json").read_text())["members"] == ["file-finder", "file-reader"]


def test_a_run_records_what_went_over_each_arrow(monkeypatch):
    decisions = iter([
        {"action": "delegate", "agent": "file-finder", "task": "Find the settings file", "outcome": "none"},
        {"action": "delegate", "agent": "file-reader", "task": "Read the timeout of 45 seconds", "outcome": "none"},
        {"action": "finish", "agent": "none", "task": "", "outcome": "complete"},
    ])
    blank = {"assessment": "", "expected_output": "", "note": ""}
    monkeypatch.setattr(lo.LeadPattern, "_decide", lambda self, state: {**blank, **next(decisions)})
    monkeypatch.setattr(lo.LeadPattern, "_consolidate", lambda self, state: "The timeout is 99 seconds.")
    monkeypatch.setattr(lo, "serialized_ollama_chat", lambda **kwargs: {"message": {"content": '{"pick": ["A"], "skip": ""}'}})
    tools = {"map_files": '{"type": "folder", "children": [{"type": "file", "path": "settings.txt"}]}',
             "read_file": '{"content": "The timeout is 30 seconds."}'}
    monkeypatch.setattr(lo.tool_catalog, "get_tools", lambda names: [lambda **args: tools[names[0]]])

    squad = {"squad_id": "t", "id": "t", "name": "T", "primary_agent": "research-lite-lead",
             "subagents": ["file-finder", "file-reader"], "default_pattern": "lead",
             "pipeline": {"nodes": [{"agent": "file-finder"}, {"agent": "file-reader"}],
                          "edges": [["START", "file-finder"], ["file-finder", "file-reader"], ["file-reader", "FINISH"]]}}
    monkeypatch.setattr(lo.squad_registry, "get_squad", lambda squad_id: squad)
    request = OrchestrationRequest(user_query="What is the timeout?", squad_id="research-lite",
                                   primary_agent="research-lite-lead")
    result = lo.LeadPattern().execute(request)
    payload = result.result_payload
    first, second = payload["exchanges"]

    assert (first["from"], first["to"]) == ("START", "file-finder")
    assert (second["from"], second["to"], second["data_from"]) == ("file-finder", "file-reader", "file-finder")
    assert first["records"][0]["file_path"] == second["inputs"][0]["file_path"] == "settings.txt"
    assert [(call["tool"], call["error"]) for call in second["calls"]] == [("read_file", "")]
    assert second["replies"][0]["raw"] == '{"pick": ["A"], "skip": ""}'
    assert second["unbacked"] == [] and second["task_unbacked"] == ["45"]   # the Lead made up the 45
    assert payload["final_unbacked"] == ["99"]


def test_every_listed_part_shows_the_prompt_its_model_gets():
    from agent_diagnostics.parts_diagnostics import list_parts
    for part in list_parts():
        assert "Reply with JSON" in part["prompt"], part["id"]


def test_pdf_reader_works_on_the_web_addresses_it_gets(monkeypatch):
    """One address is a PDF and one is not: the PDF's passages come through, the other is a failed call."""
    decisions = iter([
        {"action": "delegate", "agent": "web-searcher", "task": "Find the measles report", "outcome": "none"},
        {"action": "delegate", "agent": "pdf-reader", "task": "How many measles cases?", "outcome": "none"},
        {"action": "finish", "agent": "none", "task": "", "outcome": "complete"},
    ])
    blank = {"assessment": "", "expected_output": "", "note": ""}
    monkeypatch.setattr(lo.LeadPattern, "_decide", lambda self, state: {**blank, **next(decisions)})
    monkeypatch.setattr(lo.LeadPattern, "_consolidate", lambda self, state: "There were 1300 cases.")
    monkeypatch.setattr(lo, "serialized_ollama_chat", lambda **kwargs: {"message": {
        "content": '{"pick": ["A", "B"], "skip": ""}' if "B) " in str(kwargs["messages"]) else '{"pick": ["A"], "skip": ""}'}})

    def run_tool(name, args):
        if name != "find_in_pdf":
            return json.dumps({"results": [{"title": "Report", "url": "https://who.int/report.pdf", "snippet": "measles"},
                                           {"title": "News", "url": "https://who.int/news", "snippet": "measles"}]})
        if not args["url"].endswith(".pdf"):
            return json.dumps({"title": "", "pages": 0, "found": [], "error": "Not a PDF."})
        return json.dumps({"title": "Report", "pages": 3, "found": [{"page": 2, "text": "There were 1,300 cases."}]})
    monkeypatch.setattr(lo.tool_catalog, "get_tools", lambda names: [lambda **args: run_tool(names[0], args)])

    squad = {"squad_id": "t", "id": "t", "name": "T", "primary_agent": "research-lite-lead",
             "subagents": ["web-searcher", "pdf-reader"], "default_pattern": "lead",
             "pipeline": {"nodes": [{"agent": "web-searcher"}, {"agent": "pdf-reader"}],
                          "edges": [["START", "web-searcher"], ["web-searcher", "pdf-reader"], ["pdf-reader", "FINISH"]]}}
    monkeypatch.setattr(lo.squad_registry, "get_squad", lambda squad_id: squad)
    request = OrchestrationRequest(user_query="How many measles cases?", squad_id="research-lite",
                                   primary_agent="research-lite-lead")
    second = lo.LeadPattern().execute(request).result_payload["exchanges"][1]

    assert [item["pdf_url"] for item in second["inputs"]] == ["https://who.int/report.pdf", "https://who.int/news"]
    assert "1,300 cases" in json.dumps(second["records"])
    assert [call["error"] for call in second["calls"]] == ["", "Not a PDF."]
    assert [reply["status"] for reply in second["replies"]] == ["success", "error"]


def test_the_last_calls_of_a_part_come_from_its_newest_ended_run(monkeypatch):
    from orchestration import logic_runs
    runs = [{"run_id": "r4", "status": "running"}, {"run_id": "r3", "status": "success"},
            {"run_id": "r2", "status": "error"}, {"run_id": "r1", "status": "success"}]
    call = {"tool": "find_in_page", "args": "{}", "result": "{}", "error": "timeout"}
    results = {run: {"result_payload": {"exchanges": [{"task_id": run, "to": "page-reader", "calls": [call], "inputs": []}]}}
               for run in ("r4", "r2", "r1")}
    monkeypatch.setattr(logic_runs.squad_runs, "list", lambda: runs)
    monkeypatch.setattr(logic_runs.run_results, "get", lambda run_id: results.get(run_id))
    assert logic_runs.squad_runs.last_calls("page-reader") == {
        "run_id": "r2", "status": "error", "exchanges": [{"task_id": "r2", "calls": [call]}]}
    assert logic_runs.squad_runs.last_calls("pdf-reader") is None
