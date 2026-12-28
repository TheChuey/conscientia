"""The memory modules of a squad: what they hold, for how long, and how the connected boxes use it.
The model and the members' work are stubbed, so no Ollama is needed."""

from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import orchestration.logic_orchestration as lo
from orchestration.schemas_orchestration import OrchestrationRequest
from orchestration_engine.telemetry.telemetry import TelemetrySuite
from server import app
from squads import logic_squad_memory as sm
from squads.logic_squad_folders import normalize_pipeline, squad_manager, validate_pipeline
from squads.logic_squads import squad_architect
from squads.schemas_squads import SquadFolderSave

client = TestClient(app)
SQUAD, LEAD, AGENT, PART = "memory-squad", "research-lite-lead", "code-troubleshooter", "page-reader"
ONE, TWO = "MEMORY-a", "MEMORY-b"
URL = f"/api/squads/{SQUAD}/memory"


def _module(module_id=ONE, *boxes, hold=10):
    return {"id": module_id, "name": f"Held {module_id[-1]}", "boxes": list(boxes), "hold": hold}


def _pipeline(*modules, member=AGENT):
    return {"nodes": [{"agent": member}], "edges": [["START", member], [member, "FINISH"]], "memories": list(modules)}


@pytest.fixture
def squad(tmp_path, monkeypatch):
    monkeypatch.setattr(type(squad_manager), "SQUAD_ROOT", tmp_path / "squads")

    def define(*modules, member=AGENT):
        squad_manager.write_definition(SQUAD, {"name": "Memory squad", "pattern": "lead", "lead": LEAD, "members": [member],
                                               "pipeline": normalize_pipeline(_pipeline(*modules, member=member))})
    define()
    return define


@pytest.fixture
def run(squad, tmp_path, monkeypatch):
    """Runs the squad: the Lead sends one task to the member, which returns ``result``."""
    suite = TelemetrySuite(tmp_path / "runs")
    monkeypatch.setattr(lo, "telemetry_suite", suite)
    monkeypatch.setattr(lo.telemetry_bus, "_archive", suite)
    monkeypatch.setattr(lo.run_results, "_archive", suite)
    monkeypatch.setattr(type(lo.squad_scratchpad), "PATH", tmp_path / "scratchpad.json")
    monkeypatch.setattr(lo.squad_registry, "record_squad_run", lambda *a: None)
    real = lo.LeadPattern._run_task

    def go(result="Panels last 27 years.", query="How long do solar panels last?", error=None, parameters=None, member=AGENT):
        seen = {}

        def task(self, state, job, previous):
            if job["agent"] in state.part_members:
                return real(self, state, job, previous)
            seen["agent"] = lo._render_sections(self.member_sections(state, job, previous))
            return (None, RuntimeError(error)) if error else (result, None)

        def chat(**kwargs):
            given = kwargs["messages"][-1]["content"]
            if kwargs.get("format") is None:
                seen["answer"] = given
                return {"message": {"content": "They last 27 years."}}
            first = "Lead" not in seen
            seen["Lead" if first else "Lead again"] = given
            return {"message": {"content": json.dumps({
                "assessment": "", "action": "delegate" if first else "finish", "agent": member if first else "none",
                "task": "Find how long they last." if first else "", "expected_output": "", "note": "",
                "outcome": "none" if first else "complete" if not error else "blocked"})}}

        monkeypatch.setattr(lo.LeadPattern, "_run_task", task)
        monkeypatch.setattr(lo, "serialized_ollama_chat", chat)
        response = lo.LeadPattern().execute(OrchestrationRequest(
            trace_id=f"tr_{uuid.uuid4().hex}", squad_id=SQUAD, user_query=query, primary_agent=LEAD, subagents=[member],
            pattern="lead", parameters=parameters or {}))
        return response, seen

    return go


def _cards(module=ONE):
    return client.get(URL).json()["modules"].get(module, [])


def _card(**changes):
    return {**sm.card(box=AGENT, name="Finder", run_id="r1", task_id="T1", request="Panels?", status="done",
                      given=[{"task": "Find"}], output="27 years"), **changes}


def test_a_module_holds_exactly_what_went_in_and_out(run, squad):
    squad(_module(ONE, AGENT, LEAD))
    long = "Panels last 27 years.\n" * 900  # longer than what the run report keeps
    response, _ = run(result=long)
    lead, member = _cards()
    assert member["output"] == long and member["input"][0] == {"task": "Find how long they last."}
    assert (lead["input"], lead["output"]) == ([{"request": "How long do solar panels last?"}], "They last 27 years.")
    assert {member["run_id"], lead["run_id"]} == {response.trace_id} and member["status"] == lead["status"] == "done"
    assert response.result_payload["memory"] == [{
        "id": ONE, "name": "Held a", "held": [member["name"], "Research Lite Lead"], "used": [], "problem": ""}]


@pytest.mark.parametrize("hold", [1, 10])
def test_connected_boxes_remember_the_run_before(run, squad, hold):
    squad(_module(ONE, AGENT, LEAD, hold=hold))
    _, seen = run()
    assert not any("# Memory" in text for text in seen.values())  # the Lead sees this run's results already
    response, seen = run(result="Other words.")
    for box in ("Lead", "agent", "Lead again"):
        assert "Panels last 27 years." in seen[box] and "They last 27 years." in seen[box]
        assert 'for the request "How long do solar panels last?"' in seen[box]
    assert "Other words." in seen["answer"]
    assert response.result_payload["memory"][0]["used"] == ["Research Lite Lead", _cards()[1]["name"]]
    assert "memory" in response.result_payload["exchanges"][0]["inputs"][0]


def test_an_agent_is_not_given_its_input_twice(squad, monkeypatch):
    module, now = _module(ONE, AGENT), _card(task_id="T1", output="from T1")
    state = SimpleNamespace(lead=LEAD, memories=[module], memory_cards={ONE: [now, _card(box="b", task_id="T0", output="from T0")]},
                            memory_shown={}, memory_report={ONE: {"used": []}}, run=SimpleNamespace(trace_id="r1"))
    text = lo.LeadPattern.memory_section(state, AGENT, {"id": "T1"})
    assert "from T0" in text and "earlier in this run" in text and "from T1" not in text


def test_only_connected_boxes_use_a_module_and_two_modules_are_apart(run, squad):
    squad(_module(ONE, AGENT), _module(TWO, AGENT, LEAD))
    run()
    _, seen = run()
    assert "## Held a" in seen["agent"] and "They last 27 years." in seen["agent"] and "## Held a" not in seen["Lead"]
    assert {card["box"] for card in _cards(ONE)} == {AGENT} and {card["box"] for card in _cards(TWO)} == {AGENT, LEAD}


@pytest.mark.parametrize("hold, left", [(1, 1), (2, 2), (0, 3)])
def test_a_module_holds_the_runs_it_is_set_to_and_pinned_cards(run, squad, hold, left):
    squad(_module(ONE, AGENT, hold=hold))
    run("first")
    client.patch(f"{URL}/{_cards()[0]['id']}", json={"pinned": True})
    for text in ("second", "third", "fourth"):
        run(text)
    outputs = [card["output"] for card in _cards()]
    assert outputs == ["fourth", "third", "second"][:left] + ["first"]


def test_a_failed_task_is_held_but_not_used(run, squad):
    squad(_module(ONE, AGENT))
    run(error="No internet")
    assert _cards()[0]["status"] == "failed" and "No internet" in _cards()[0]["output"]
    assert "# Memory" not in run()[1]["agent"]


def test_a_run_can_be_made_without_memory(run, squad):
    squad(_module(ONE, AGENT))
    run()
    response, seen = run(parameters={"memory": False})
    assert "# Memory" not in seen["agent"] and len(_cards()) == 1 and "memory" not in response.result_payload


def test_an_unreadable_file_is_reported_and_left_alone(run, squad):
    squad(_module(ONE, AGENT))
    path = squad_manager.folder(SQUAD) / sm.CARDS_FILE
    path.write_text("{broken", encoding="utf-8")
    response, _ = run()
    assert response.status == "success" and "Could not read" in response.result_payload["memory"][0]["problem"]
    assert path.read_text(encoding="utf-8") == "{broken"


@pytest.mark.parametrize("box, kind, parameters, worked_on", [
    ("other", "url", {}, "https://example.com/held"), ("other", "passages", {}, "How long?"), (PART, "url", {}, "How long?"),
    ("other", "url", {"url": "https://example.com/new"}, "https://example.com/new")])
def test_a_part_without_input_works_on_what_its_memory_holds(run, squad, monkeypatch, box, kind, parameters, worked_on):
    squad(_module(ONE, PART), member=PART)
    sm.memory_cards.hold(SQUAD, [_module()], _card(box=box, kind=kind, records=[{kind: "https://example.com/held"}]))
    seen = []

    def part(part, task, context):
        seen.append(task.input.get("url") or task.input["text"])
        return lo.part_api.PartResult(status="nothing_found", deliverable=[])

    monkeypatch.setattr(lo.part_api, "run_part", part)
    response, _ = run(member=PART, query="How long?", parameters=parameters)
    assert seen == [worked_on], response.final_answer
    assert response.result_payload["memory"][0]["used"] == (["Page Reader"] if "held" in worked_on else [])


def test_what_a_box_reads_is_limited():
    module = _module()
    text, shown = sm.section([(module, _card(output="x" * 5000)) for _ in range(5)], "r2")
    assert len(shown) == 2 and len(text) < sm.SHOWN_TOTAL + 600 and "Cut at 3000 of 5000" in text
    cards = [_card(output="new"), _card(output="old"), _card(output="kept", pinned=True), _card(box="other", output="b")]
    assert [card["output"] for card in sm.to_use(cards)] == ["new", "kept", "b"]


def test_cards_can_be_pinned_and_deleted(squad):
    sm.memory_cards.hold(SQUAD, [_module(ONE), _module(TWO)], _card())
    card_id = _cards()[0]["id"]
    assert client.patch(f"{URL}/{card_id}", json={"pinned": True}).json()["pinned"]
    assert client.post(f"{URL}/delete", json={"card_ids": [card_id]}).json() == {"deleted": 1}
    assert not _cards(ONE) and len(_cards(TWO)) == 1
    assert client.patch(f"{URL}/{card_id}", json={"pinned": True}).status_code == 404
    assert client.get("/api/squads/no-such-squad/memory").status_code == 404


def test_the_modules_are_checked():
    def problems(*modules):
        return validate_pipeline(normalize_pipeline(_pipeline(*modules)), LEAD, [AGENT])

    assert problems(_module(ONE, AGENT, LEAD)) == []
    assert any("not a box" in text for text in problems(_module(ONE, "stranger")))
    assert any("same id" in text for text in problems(_module(), _module()))
    assert any("MEMORY-" in text for text in problems(_module("agent")))
    assert any("runs" in text for text in problems(_module(hold=101)))
    # the block of the version before this one is dropped
    assert "memory" not in normalize_pipeline({**_pipeline(), "memory": {"links": {}}})


def test_a_save_that_does_not_know_the_modules_keeps_them(squad, monkeypatch):
    monkeypatch.setattr(lo.squad_registry, "_validate_definition", lambda *a: None)  # it looks in the real library
    pipeline = {"nodes": [{"agent": PART}], "edges": [["START", PART], [PART, "FINISH"]]}

    def save(**extra):
        squad_architect.save_folder(SQUAD, SquadFolderSave.model_validate({
            "name": "Memory squad", "lead": {"agent_id": "memory-squad-lead", "name": "Lead", "prompt": "Lead."},
            "members": [{"agent_id": PART, "name": "Page Reader"}], "pipeline": {**pipeline, **extra}}))
        return squad_manager.read_definition(SQUAD)["pipeline"]

    module = _module(ONE, PART, hold=3)
    assert save(memories=[module], layout={ONE: {"x": 1, "y": 2}})["memories"] == [module]
    sm.memory_cards.hold(SQUAD, [module], _card())
    kept = save()
    assert kept["memories"] == [module] and kept["layout"][ONE] == {"x": 1, "y": 2} and len(_cards()) == 1
    assert "memories" not in save(memories=[]) and _cards() == []
