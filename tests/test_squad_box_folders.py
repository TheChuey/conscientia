"""A box of a squad can point to its own folder: the file tools, the Save to file step, a part test and the
arrow rules all use it, and nothing outside that folder can be reached."""

from __future__ import annotations

import json

import pytest

import orchestration.logic_orchestration as lo
from agent_diagnostics.parts_diagnostics import run_part_once
from file_manager.interface_file_manager import file_backend
from orchestration.schemas_orchestration import OrchestrationRequest
from squads.logic_squad_folders import normalize_pipeline, validate_pipeline
from squads.logic_squads import squad_architect
from squads.schemas_squads import ArrowCheckRequest
from tools import interface_tools  # noqa: F401  (registers the tools)
from tools.logic_tools import map_files, read_file, write_file


@pytest.fixture
def folders(tmp_path):
    for name, text in (("a", "Alpha text."), ("b", "Beta text.")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "note.txt").write_text(text, encoding="utf-8")
    return str(tmp_path / "a"), str(tmp_path / "b")


def _content(reply):
    return json.loads(reply)["content"]


def test_tools_work_in_the_box_folder_and_a_tool_can_have_its_own(folders, tmp_path):
    a, b = folders
    with file_backend.using_folder(a, {"write_file": b}):
        assert "Alpha" in _content(read_file("note.txt"))
        write_file("new.txt", "made by a tool")
        with pytest.raises(RuntimeError):
            read_file("../b/note.txt")
    assert (tmp_path / "b" / "new.txt").is_file() and not (tmp_path / "a" / "new.txt").exists()
    assert str(file_backend.workspace_root()) not in folders      # the active root is back


@pytest.mark.parametrize("path, reason", [("notes", "full path"), ("/no/such/folder", "not found")])
def test_a_folder_that_cannot_be_used_says_why(path, reason):
    with pytest.raises(ValueError, match=reason):
        file_backend.check_folder(path)


def test_a_path_copied_from_windows_with_quotes_is_accepted(folders):
    assert file_backend.check_folder(f'"{folders[0]}"') == folders[0]


def test_the_pipeline_keeps_the_folders():
    node = {"agent": "x", "folder": "C:\\Notes", "tool_folders": {"write_file": "D:\\Out"}}
    assert normalize_pipeline({"nodes": [node]})["nodes"] == [node]
    errors = validate_pipeline({"nodes": [{"agent": "x", "folder": 3}], "edges": [["START", "x"], ["x", "FINISH"]]}, "", ["x"])
    assert any("folder" in error for error in errors)


def test_the_pipeline_keeps_and_checks_the_read_document_file_limit():
    node = {"agent": "read-document", "max_files": 10}
    assert normalize_pipeline({"nodes": [node]})["nodes"] == [node]        # a box's "Max files to read" is kept
    bad = validate_pipeline({"nodes": [{"agent": "x", "max_files": 99}], "edges": [["START", "x"], ["x", "FINISH"]]}, "", ["x"])
    assert any("max_files" in error for error in bad)                     # out of the 1..25 range is rejected


def test_the_pipeline_keeps_and_checks_the_context_chars_limit():
    node = {"agent": "read-document", "context_chars": 20000}
    assert normalize_pipeline({"nodes": [node]})["nodes"] == [node]        # a box's "Chars into next agent" is kept
    bad = validate_pipeline({"nodes": [{"agent": "x", "context_chars": 10}], "edges": [["START", "x"], ["x", "FINISH"]]}, "", ["x"])
    assert any("context_chars" in error for error in bad)                 # below the 500..100000 range is rejected


def test_a_saved_squad_shows_each_steps_own_context_limit(tmp_path):
    shown = {step: squad_architect._folder_node(tmp_path, step)["context_chars"]
             for step in ("read-document", "clean-web-page", "create-file")}
    assert shown == {"read-document": 8000, "clean-web-page": 12_000, "create-file": 3000}


def _check(nodes):
    return squad_architect.check_arrows(ArrowCheckRequest(
        members=["file-finder", "file-reader"], nodes=nodes,
        edges=[("START", "file-finder"), ("file-finder", "file-reader"), ("file-reader", "FINISH")]))


def test_two_boxes_that_share_file_paths_need_the_same_folder(folders):
    a, b = folders
    same = _check([{"agent": "file-finder", "folder": a}, {"agent": "file-reader", "folder": a}])
    assert [arrow["level"] for arrow in same["arrows"]] == ["ok", "ok", "ok"]
    for reader in ({"agent": "file-reader", "folder": b}, {"agent": "file-reader"}):
        arrow = _check([{"agent": "file-finder", "folder": a}, reader])["arrows"][1]
        assert arrow["level"] == "break" and a in arrow["message"]


def test_a_missing_folder_is_reported_on_its_box_and_the_arrow_into_it():
    reply = _check([{"agent": "file-finder", "folder": "/no/such/folder"}, {"agent": "file-reader"}])
    assert "not found" in reply["folder_problems"]["file-finder"][""]
    assert [arrow["level"] for arrow in reply["arrows"]] == ["break", "ok", "ok"]


def test_a_read_document_box_warns_when_its_folder_holds_more_files_than_its_limit(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    for n in range(3):
        (folder / f"f{n}.txt").write_text("body", encoding="utf-8")
    (folder / "skip.png").write_bytes(b"not an image")               # a binary type is not counted

    def warn(node):
        return squad_architect.check_arrows(ArrowCheckRequest(
            members=["read-document"], nodes=[{"agent": "read-document", "folder": str(folder), **node}],
            edges=[("START", "read-document"), ("read-document", "FINISH")]))["folder_warnings"]

    over = warn({"max_files": 2})                                     # 3 readable files, box reads 2
    assert "3" in over["read-document"] and "2" in over["read-document"]
    assert warn({}) == {}                                            # the default of 5 covers 3 files: no warning
    assert warn({"max_files": 5}) == {}


def test_a_part_can_be_tried_in_a_folder(folders, monkeypatch):
    import agent_diagnostics.parts_diagnostics as parts_diagnostics
    monkeypatch.setattr(parts_diagnostics, "_ask", lambda model, timeout_s: lambda *_: '{"pick": ["A"], "skip": ""}')
    result = run_part_once("file-reader", "What does it say?", {"path": "note.txt"}, folder=folders[1])
    assert result["status"] == "success" and "Beta" in json.dumps(result["deliverable"])


def _run(monkeypatch, nodes):
    agents = [node["agent"] for node in nodes]
    steps = iter([*({"action": "delegate", "agent": agent, "task": f"note {agent}", "outcome": "none"} for agent in agents),
                  {"action": "finish", "agent": "none", "task": "", "outcome": "complete"}])
    blank = {"assessment": "", "expected_output": "", "note": ""}
    monkeypatch.setattr(lo.LeadPattern, "_decide", lambda self, state: {**blank, **next(steps)})
    monkeypatch.setattr(lo.LeadPattern, "_consolidate", lambda self, state: "Done.")
    monkeypatch.setattr(lo, "serialized_ollama_chat", lambda **kwargs: {"message": {"content": '{"pick": ["A"], "skip": ""}'}})
    squad = {"squad_id": "t", "id": "t", "name": "T", "primary_agent": "research-lite-lead", "subagents": agents,
             "default_pattern": "lead", "pipeline": {"nodes": nodes, "edges": [list(pair) for pair in zip(
                 ["START", *agents], [*agents, "FINISH"])]}}
    monkeypatch.setattr(lo.squad_registry, "get_squad", lambda squad_id: squad)
    return lo.LeadPattern().execute(OrchestrationRequest(
        user_query="note", squad_id="research-lite", primary_agent="research-lite-lead")).result_payload["exchanges"]


def test_a_run_reads_and_saves_in_each_box_folder(folders, tmp_path, monkeypatch):
    a, b = folders
    exchanges = _run(monkeypatch, [{"agent": "file-finder", "folder": a}, {"agent": "file-reader", "folder": a},
                                   {"agent": "save-file", "folder": b}])
    assert [item["status"] for item in exchanges] == ["done", "done", "done"]
    assert [item["folder"] for item in exchanges] == [a, a, b]
    assert "Alpha" in exchanges[1]["returned"] and b in exchanges[2]["returned"]
    saved = [path for path in (tmp_path / "b").glob("*.txt") if path.name != "note.txt"]
    assert len(saved) == 1 and "Alpha" in saved[0].read_text(encoding="utf-8")


def test_a_run_stops_at_a_box_whose_folder_is_gone(monkeypatch):
    [exchange] = _run(monkeypatch, [{"agent": "file-finder", "folder": "/no/such/folder"}])
    assert exchange["status"] == "failed" and "Folder not found" in exchange["error"]


def test_the_tool_list_says_which_tools_use_a_folder():
    from tools.logic_tools import tool_registry
    tools = {tool["name"]: tool for tool in tool_registry.list_tools()}
    assert tools["read_file"]["own_folder"] and tools["read_file"]["folder_use"]
    assert tools["read_file"]["signature"].startswith("(path")
    assert not tools["open_pdf"]["own_folder"] and tools["open_pdf"]["folder_use"]
    assert not tools["internet_Search_URL_finder"]["folder_use"]
    assert callable(map_files)
