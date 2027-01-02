"""The buffers of a squad: how they organize what comes in, what each kind of box gets from them, and saving and
deleting what they hold. The model is stubbed, so no Ollama is needed."""

from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient

import orchestration.logic_orchestration as lo
from orchestration.schemas_orchestration import OrchestrationRequest
from orchestration_engine.telemetry.telemetry import TelemetrySuite
from parts.logic_parts import PartResult
from server import app
from squads import logic_squad_buffer as sb
from squads.logic_squad_buffer import buffer_store
from squads.logic_squad_folders import normalize_pipeline, squad_manager, validate_pipeline
from squads.logic_squads import squad_architect
from squads.schemas_squads import SquadFolderSave

client = TestClient(app)
SQUAD, LEAD, AGENT, PART = "buffer-squad", "research-lite-lead", "code-troubleshooter", "file-reader"
READ, WRITE = "read-document", "create-file"
BUFFER = "BUFFER-a"
URL = f"/api/squads/{SQUAD}/buffers"


def _buffer(before=(READ,), after=(AGENT,), **changes):
    return {"id": BUFFER, "name": "Shelf", "from": list(before), "to": list(after), "organize": "item", "give": "list", "limit": 1000, **changes}


def _sections(text, organize, kind="text", records=None, box="a"):
    return sb.sections_of(records if records is not None else [{"text": text, "title": "Doc"}], organize=organize, kind=kind,
                          output=text, box=box, name="A", run_id="r1")


@pytest.fixture
def squad(tmp_path, monkeypatch):
    """Runs a squad: the Lead sends ``tasks`` in order. ``turn`` stands in for an agent's turn."""
    monkeypatch.setattr(type(squad_manager), "SQUAD_ROOT", tmp_path / "squads")
    monkeypatch.setattr(lo.artifact_manager, "root", tmp_path / "artifacts")
    suite = TelemetrySuite(tmp_path / "runs")
    monkeypatch.setattr(lo, "telemetry_suite", suite)
    monkeypatch.setattr(lo.telemetry_bus, "_archive", suite)
    monkeypatch.setattr(lo.run_results, "_archive", suite)
    monkeypatch.setattr(type(lo.squad_scratchpad), "PATH", tmp_path / "scratchpad.json")
    monkeypatch.setattr(lo.squad_registry, "record_squad_run", lambda *args: None)
    docs = tmp_path / "docs"
    docs.mkdir()

    def go(tasks, buffers, edges=(), turn=lambda prompt, **kwargs: "Done.", answer=None, settings=None):
        go.trace = f"tr_{uuid.uuid4().hex}"
        boxes = list(dict.fromkeys(tasks))
        pipeline = normalize_pipeline({"nodes": [{"agent": box, "folder": str(docs), **(settings or {}).get(box, {})} for box in boxes], "edges": [
            ["START", boxes[0]], *map(list, edges), [boxes[-1], "FINISH"]], "buffers": buffers, "limits": {"max_cycles": 20}})
        squad_manager.write_definition(SQUAD, {"name": "Buffer squad", "pattern": "lead", "lead": LEAD, "members": boxes, "pipeline": pipeline})
        steps = iter([*({"action": "delegate", "agent": box, "task": f"Task {n}", "outcome": "none"} for n, box in enumerate(tasks)),
                      {"action": "finish", "agent": "none", "task": "", "outcome": "complete"}])
        monkeypatch.setattr(lo.LeadPattern, "_decide", lambda self, state: {
            "assessment": "", "expected_output": "", "note": "", **next(steps)})
        monkeypatch.setattr(lo.subagent_runner, "run_agent_turn", lambda agent, prompt, *a, **kwargs: turn(prompt, **kwargs))
        monkeypatch.setattr(lo, "serialized_ollama_chat", lambda **kwargs: (
            answer.append(kwargs["messages"][-1]["content"]) if answer is not None else None, {"message": {"content": "Answer."}})[1])
        return lo.LeadPattern().execute(OrchestrationRequest(
            trace_id=go.trace, squad_id=SQUAD, user_query="Sum it up", primary_agent=LEAD, subagents=boxes, pattern="lead"))

    go.docs = docs
    return go


def _files(squad, count=3, words=300):
    for number in range(count):
        (squad.docs / f"d{number}.txt").write_text(f"Subject {number}. " + f"word{number} " * words, encoding="utf-8")


def _open(trace, wanted, content='{"found": true, "artifact_id": "%s"}'):
    lo.record_live_tool_result(trace, AGENT, "read_artifact", {"artifact_id": wanted}, content % wanted)


# --- Organizing ---------------------------------------------------------------------------------------

def test_headings_split_text_and_code_blocks_do_not():
    found = _sections("Before\n# One\nfirst\n```\n# a comment\n```\n## Two\nsecond", "heading")
    assert [(item["title"], item["text"]) for item in found] == [
        ("Doc", "Before"), ("Doc: One", "# One\nfirst\n```\n# a comment\n```"), ("Doc: Two", "## Two\nsecond")]


def test_pieces_hold_all_the_text_and_end_between_words():
    text = " ".join(f"w{number}" for number in range(6000))
    found = _sections(text, "size")
    assert len(found) > 3 and all(len(item["text"]) <= sb.PIECE_CHARS for item in found)
    assert " ".join(item["text"] for item in found) == text and found[0]["title"] == f"Doc, part 1 of {len(found)}"


def test_data_that_is_not_text_stays_one_section():
    links = [{"url": "https://a.org"}, {"url": "https://b.org"}]
    found = _sections("a, b", "heading", kind="urls", records=links)
    assert len(found) == 1 and found[0]["records"] == links


def test_long_sections_share_the_room_that_short_ones_leave():
    text = sb.as_text([*_sections("s" * 100, "item"), *_sections("l" * 5000, "item"), *_sections("m" * 5000, "item")], 2100)
    assert "s" * 100 in text and text.count("[Cut at 1,000 of 5,000 characters]") == 2


# --- What each box gets --------------------------------------------------------------------------------

def test_an_agent_gets_a_list_and_opens_what_it_needs(squad):
    _files(squad)
    prompts, given = [], []

    def turn(prompt, **kwargs):
        prompts.append(prompt), given.append(kwargs.get("sections"))
        _open(squad.trace, next(line for line in prompt.splitlines() if "d1.txt" in line).split(":")[0].strip("- "))
        return "Done."

    result = squad([READ, AGENT], [_buffer()], turn=turn)
    assert result.status == "success" and given == [3] and len(prompts) == 1
    assert "Subject 2." in prompts[0] and "word2 " * 60 not in prompts[0]           # only how each section starts
    (report,) = result.result_payload["buffers"]
    assert (report["held"], report["opened"], report["problem"]) == (3, ["d1.txt"], "")
    assert result.result_payload["exchanges"][1]["inputs"][0]["buffer"].startswith("3 sections are held")


def test_read_artifact_returns_the_whole_section(squad):
    _files(squad)
    pages = []

    def turn(prompt, **kwargs):
        from tools.logic_tools import read_artifact
        with lo.telemetry_bus.agent_context(squad.trace, AGENT):
            pages.append(json.loads(read_artifact(prompt.split("- A")[1].split(":")[0].join(["A", ""]))))
        _open(squad.trace, pages[0]["artifact_id"])
        return "Done."

    squad([READ, AGENT], [_buffer()], turn=turn)
    assert pages[0]["found"] and pages[0]["title"] == "d0.txt" and "word0 " * 299 in pages[0]["content"]


def test_an_agent_that_opens_nothing_is_asked_again_with_the_text(squad):
    _files(squad)
    prompts = []
    result = squad([READ, AGENT], [_buffer()], turn=lambda prompt, **kwargs: (prompts.append((prompt, kwargs.get("sections"))), "Done.")[1])
    assert [sections for _, sections in prompts] == [3, None]
    again = prompts[1][0]
    assert all(f"Subject {number}." in again for number in range(3)) and again.count("[Cut at 33") == 3   # a share of each
    assert "read_artifact" not in again and result.status == "success"


def test_an_agent_that_used_another_tool_is_not_run_twice(squad):
    _files(squad)
    prompts = []

    def turn(prompt, **kwargs):
        prompts.append(prompt)
        lo.record_live_tool_result(squad.trace, AGENT, "write_file", {}, "ok")
        return "Done."

    squad([READ, AGENT], [_buffer()], turn=turn)
    assert len(prompts) == 1


@pytest.mark.parametrize("changes, whole", [({"limit": 50_000}, True), ({"give": "text"}, False)])
def test_text_that_fits_or_is_asked_for_goes_straight_to_the_agent(squad, changes, whole):
    _files(squad)
    prompts = []
    squad([READ, AGENT], [_buffer(**changes)], turn=lambda prompt, **kwargs: (prompts.append(prompt), "Done.")[1])
    assert len(prompts) == 1 and "are held for you" not in prompts[0] and ("[Cut at" not in prompts[0]) == whole


def test_a_step_gets_every_section_whole_from_two_boxes(squad):
    _files(squad)
    result = squad([READ, AGENT, WRITE], [_buffer(before=[READ, AGENT], after=[WRITE])], edges=[[READ, AGENT]],
                   turn=lambda prompt, **kwargs: "# Findings\nTea is green.")
    (report,) = (squad.docs / "reports").glob("*.md")
    text = report.read_text(encoding="utf-8")
    assert all("word%d " % number * 299 in text for number in range(3)) and "Tea is green." in text
    assert result.result_payload["buffers"][0]["used"] == ["Create a file"]


def test_a_part_works_on_the_sections_an_agent_wrote(squad, monkeypatch):
    seen, read = [], lo.part_api.read_definition
    monkeypatch.setattr(lo.part_api, "read_definition", lambda agent: read(agent).model_copy(update={
        "input_contract": read(agent).input_contract.model_copy(update={"kind": "passages"})}))
    monkeypatch.setattr(lo.part_api, "run_part", lambda part, task, context: (seen.append(task.input["text"]), PartResult(
        part_id=PART, status="success", deliverable="ok"))[1])
    squad([AGENT, PART], [_buffer(before=[AGENT], after=[PART], organize="heading")],
          turn=lambda prompt, **kwargs: "# One\nfirst\n# Two\nsecond")
    assert seen == ["# One\nfirst", "# Two\nsecond"]


def test_the_lead_gets_the_sections_for_its_answer(squad):
    _files(squad)
    asked = []
    squad([READ], [_buffer(after=["FINISH"])], answer=asked)
    assert "'Shelf' (buffer)" in asked[-1] and all(f"Subject {number}." in asked[-1] for number in range(3))


def test_an_arrow_around_the_buffer_does_not_get_it(squad):
    _files(squad)
    prompts = []
    squad([READ, AGENT], [_buffer(after=["FINISH"])], edges=[[READ, AGENT]],
          turn=lambda prompt, **kwargs: (prompts.append(prompt), "Done.")[1])
    assert "Input from the previous step (T1, read-document)" in prompts[0]


# --- Saving and deleting -------------------------------------------------------------------------------

def test_a_new_run_keeps_only_what_is_saved(squad):
    _files(squad)
    squad([READ, AGENT], [_buffer()])
    held = client.get(URL).json()["buffers"][BUFFER]
    assert [(item["title"], item["saved"]) for item in held] == [(f"d{number}.txt", False) for number in range(3)]
    assert "text" not in held[0] and held[0]["preview"].startswith("Subject 0.")
    assert "word0 " * 299 in client.get(f"{URL}/{held[0]['id']}").json()["text"]
    assert client.post(f"{URL}/save", json={"section_ids": [held[0]["id"]], "saved": True}).json() == {"changed": 1}
    for path in squad.docs.glob("*.txt"):
        path.unlink()
    (squad.docs / "new.txt").write_text("New. " * 300, encoding="utf-8")
    prompts = []
    squad([READ, AGENT], [_buffer()], turn=lambda prompt, **kwargs: (prompts.append(prompt), "Done.")[1])
    assert "d0.txt" in prompts[0] and "new.txt" in prompts[0] and "d1.txt" not in prompts[0]
    held = client.get(URL).json()["buffers"][BUFFER]
    assert [item["title"] for item in held] == ["d0.txt", "new.txt"]
    assert client.post(f"{URL}/delete", json={"section_ids": [item["id"] for item in held]}).json() == {"deleted": 2}
    assert client.get(URL).json() == {"buffers": {}} and client.get(f"{URL}/{held[0]['id']}").status_code == 404


def test_a_box_that_works_again_replaces_what_it_left(squad):
    replies = iter(["First.", "Second."])
    squad([AGENT, AGENT, WRITE], [_buffer(before=[AGENT], after=[WRITE])], edges=[[AGENT, AGENT]], turn=lambda prompt, **kwargs: next(replies))
    assert [item["text"] for item in buffer_store.sections(SQUAD)[BUFFER]] == ["Second."]


# --- The pipeline --------------------------------------------------------------------------------------

def test_the_arrows_of_a_buffer_are_part_of_the_pipeline():
    pipeline = normalize_pipeline({"nodes": [{"agent": box} for box in "abc"], "edges": [["START", "a"], ["START", "b"], ["c", "FINISH"]],
                                   "buffers": [{"id": BUFFER, "from": ["a", "b"], "to": ["c"]}]})
    assert ["a", "c"] in pipeline["edges"] and ["b", "c"] in pipeline["edges"]
    assert validate_pipeline(pipeline, "lead", ["a", "b", "c"]) == [] and normalize_pipeline(pipeline) == pipeline


@pytest.mark.parametrize("changes, problem", [
    ({"to": ["a"]}, "both before and after"), ({"to": ["x"]}, "not a box of this squad"), ({"id": "x"}, "A buffer's id"),
    ({"organize": "magic"}, "organize"), ({"limit": 10}, "limit"), ({"from": ["FINISH"]}, "FINISH")])
def test_wrong_buffers_are_refused(changes, problem):
    pipeline = normalize_pipeline({"nodes": [{"agent": "a"}, {"agent": "b"}], "edges": [["START", "a"], ["a", "b"], ["b", "FINISH"]],
                                   "buffers": [{**_buffer(["a"], ["b"]), **changes}]})
    assert any(problem in error for error in validate_pipeline(pipeline, "lead", ["a", "b"]))


def test_an_agents_text_can_go_to_a_part_through_a_buffer():
    from squads.logic_arrows import check_arrows
    boxes = {"a": {"name": "Writer", "kind": "subagent"}, "p": {"name": "Checker", "kind": "subagent", "part": True, "input_contract": {
        "kind": "passages", "description": ""}, "output_contract": {"kind": "text", "description": ""}}}
    edge = [("a", "p")]
    assert check_arrows(edge, boxes.get, {})[0]["level"] == "break"
    found = check_arrows(edge, boxes.get, {}, [{**_buffer(["a"], ["p"])}])[0]
    assert found["level"] == "ok" and "one section" in found["message"]


def _draft(buffers=None, edges=()):
    member = {"agent_id": READ, "name": "Read", "description": "", "tools": []}
    pipeline = {"nodes": [{"agent": READ}, {"agent": WRITE}], "edges": [["START", READ], *edges, [WRITE, "FINISH"]]}
    return SquadFolderSave(**{"name": "Kept", "lead": {"agent_id": "kept-lead", "name": "Lead", "description": "Leads", "prompt": "Lead."},
                              "members": [member, {**member, "agent_id": WRITE}],
                              "pipeline": {**pipeline, **({"buffers": buffers} if buffers is not None else {})}})


def test_saving_keeps_the_buffer_and_the_older_builder_does_not_drop_it(tmp_path, monkeypatch):
    monkeypatch.setattr(type(squad_manager), "SQUAD_ROOT", tmp_path / "squads")
    monkeypatch.setattr(lo.squad_registry, "_validate_definition", lambda *args: None)
    buffers = lambda: squad_manager.read_definition("kept")["pipeline"]["buffers"]  # noqa: E731
    raw = squad_architect._plan_folder_save(squad_manager.folder("kept"), _draft([_buffer(after=[WRITE])]))[1]
    (tmp_path / "squads/kept").mkdir(parents=True)
    squad_manager.write_definition("kept", {"name": "Kept", "pattern": "lead", "lead": "kept-lead", "members": [READ, WRITE], "pipeline": raw})
    assert buffers()[0]["from"] == [READ] and [READ, WRITE] in raw["edges"]
    older = squad_architect._plan_folder_save(squad_manager.folder("kept"), _draft(edges=[[READ, WRITE]]))[1]
    assert older["buffers"] == buffers()
    without = squad_architect._plan_folder_save(squad_manager.folder("kept"), _draft(edges=[["START", WRITE], [READ, "FINISH"]]))[1]  # its arrow was removed there
    assert without["buffers"][0]["to"] == [] and [READ, WRITE] not in without["edges"]
