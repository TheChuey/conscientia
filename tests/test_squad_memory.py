"""The Memory block of a squad: the notes it keeps between runs, who is given them and what a run adds.
The model is stubbed, so no Ollama is needed."""

from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient

import orchestration.logic_orchestration as lo
from orchestration import logic_memory
from orchestration.schemas_orchestration import OrchestrationRequest
from orchestration_engine.telemetry.telemetry import TelemetrySuite
from server import app
from squads import logic_squad_memory as sm
from squads.logic_squad_folders import normalize_pipeline, squad_manager, validate_pipeline
from squads.logic_squads import squad_architect
from squads.schemas_squads import SquadFolderSave

client = TestClient(app)
SQUAD, LEAD, AGENT = "memory-squad", "research-lite-lead", "code-troubleshooter"  # agents the library has
URL = f"/api/squads/{SQUAD}/memory"
RESULT = "Solar panels last 27 years. Source: https://example.com/panels"


def _pipeline(**memory):
    return {"nodes": [{"agent": AGENT}], "edges": [["START", AGENT], [AGENT, "FINISH"]],
            "layout": {"MEMORY": {"x": 700, "y": 60}},
            "memory": {"links": {LEAD: "both", AGENT: "both"}, **memory}}


@pytest.fixture
def squad(tmp_path, monkeypatch):
    monkeypatch.setattr(type(squad_manager), "SQUAD_ROOT", tmp_path / "squads")

    def define(**memory):
        squad_manager.write_definition(SQUAD, {"name": "Memory squad", "pattern": "lead", "lead": LEAD,
                                               "members": [AGENT], "pipeline": normalize_pipeline(_pipeline(**memory))})
    define()
    return define


@pytest.fixture
def run(squad, tmp_path, monkeypatch):
    """Runs the squad: the Lead sends one task, the agent returns RESULT, and the model proposes ``notes``."""
    suite = TelemetrySuite(tmp_path / "runs")
    monkeypatch.setattr(lo, "telemetry_suite", suite)
    monkeypatch.setattr(lo.telemetry_bus, "_archive", suite)
    monkeypatch.setattr(lo.run_results, "_archive", suite)
    monkeypatch.setattr(type(lo.squad_scratchpad), "PATH", tmp_path / "scratchpad.json")
    monkeypatch.setattr(lo.squad_registry, "record_squad_run", lambda *a: None)
    seen = {}

    def task(self, state, job, previous):
        seen["agent"] = lo._render_sections(self.member_sections(state, job, previous))
        return RESULT, None

    def go(query="How long do solar panels last?", notes=(), parameters=None, reply=None):
        seen.clear()

        def chat(**kwargs):
            given, schema = kwargs["messages"][-1]["content"], kwargs.get("format")
            if schema is None:
                seen["answer"] = given
                return {"message": {"content": "They last 27 years."}}
            if "notes" in schema["properties"]:
                seen["learn"] = given
                return {"message": {"content": reply or json.dumps({"notes": list(notes)})}}
            first = "Lead" not in seen
            seen.setdefault("Lead", given)
            return {"message": {"content": json.dumps({
                "assessment": "", "action": "delegate" if first else "finish", "agent": AGENT if first else "none",
                "task": "Find how long they last." if first else "", "expected_output": "", "note": "",
                "outcome": "none" if first else "complete"})}}

        monkeypatch.setattr(lo, "serialized_ollama_chat", chat)
        response = lo.LeadPattern().execute(OrchestrationRequest(
            trace_id=f"tr_{uuid.uuid4().hex}", squad_id=SQUAD, user_query=query, primary_agent=LEAD, subagents=[AGENT],
            pattern="lead", parameters=parameters or {}))
        assert response.status == "success", response.final_answer
        return response, dict(seen)

    monkeypatch.setattr(lo.LeadPattern, "_run_task", task)
    return go


def _note(text, kind="fact", source=""):
    return {"kind": kind, "text": text, "source": source}


def _texts():
    return [note["text"] for note in client.get(URL).json()["notes"]]


def test_a_note_reaches_the_next_run_only_after_the_users_ok(run):
    fact = _note("Solar panels last 27 years.", source="https://example.com/panels")
    first, seen = run(notes=[fact])
    report = first.result_payload["memory"]
    assert report["used"] == [] and report["waiting"] and not report["problem"]
    assert {note["kind"] for note in report["saved"]} == {"fact", "answer"}
    assert RESULT in seen["learn"]

    _, seen = run()
    assert "Squad memory" not in seen["Lead"]

    ids = [note["id"] for note in client.get(URL).json()["notes"]]
    assert client.post(f"{URL}/approve", json={"note_ids": ids}).json()["approved"] == len(ids)
    second, seen = run()
    for box in ("Lead", "agent", "answer"):
        assert "Solar panels last 27 years. (source: https://example.com/panels)" in seen[box], box
    assert "Solar panels last 27 years." in [note["text"] for note in second.result_payload["memory"]["used"]]


def test_without_approval_the_next_run_has_the_notes(run, squad):
    squad(approval=False)
    run(notes=[_note("Solar panels last 27 years.")])
    assert "Solar panels last 27 years." in run()[1]["Lead"]


def test_only_linked_boxes_are_given_notes(run, squad):
    sm.squad_memory.add(SQUAD, [_note("Solar panels last 27 years.")])
    squad(links={AGENT: "read"})
    response, seen = run(notes=[_note("Solar panels cost money.")])
    assert "Squad memory" in seen["agent"] and "Squad memory" not in seen["Lead"]
    assert "learn" not in seen and response.result_payload["memory"]["saved"] == []


def test_a_run_can_be_made_without_memory(run):
    sm.squad_memory.add(SQUAD, [_note("Solar panels last 27 years.")])
    response, seen = run(parameters={"memory": False})
    assert "Squad memory" not in seen["Lead"] + seen["agent"] and "learn" not in seen
    assert "memory" not in response.result_payload and len(_texts()) == 1


@pytest.mark.parametrize("reply", ["not json", '{"notes": "none"}', "[]"])
def test_a_bad_reply_does_not_change_the_result(run, reply):
    response, _ = run(reply=reply)
    assert response.final_answer == "They last 27 years."
    assert [note["kind"] for note in response.result_payload["memory"]["saved"]] == ["answer"]


def test_an_unreadable_memory_is_reported_and_left_alone(run):
    path = squad_manager.folder(SQUAD) / sm.MEMORY_FILE
    path.write_text("{broken", encoding="utf-8")
    response, _ = run(notes=[_note("Solar panels last 27 years.")])
    assert "Could not read the memory" in response.result_payload["memory"]["problem"]
    assert path.read_text(encoding="utf-8") == "{broken"


def test_made_up_facts_are_refused_and_made_up_sources_left_out():
    reply = json.dumps({"notes": [_note("They last 99 years."), _note("They last 27 years.", source="https://made.up"),
                                  _note("Be brief.", kind="preference")]})
    notes, refused = logic_memory.accepted(reply, ["fact"], [RESULT])
    assert notes == [_note("They last 27 years.")]
    assert len(refused) == 1 and "99" in refused[0]


def test_recall_takes_pinned_and_matching_notes_within_the_limits(squad):
    memory = sm.squad_memory
    memory.add(SQUAD, [_note("Bananas are yellow."), _note("Solar panels need sun."), _note("Write in Spanish.", "preference"),
                       _note("The office is closed.")])
    ids = {note["text"]: note["id"] for note in memory.notes(SQUAD)}
    client.patch(f"{URL}/{ids['The office is closed.']}", json={"pinned": True})
    found = [note["text"] for note in sm.recall(memory.notes(SQUAD), "What does a solar panel need?", 8)]
    assert found == ["The office is closed.", "Write in Spanish.", "Solar panels need sun."]
    assert len(sm.recall(memory.notes(SQUAD), "solar", 1)) == 1
    memory.add(SQUAD, [_note(f"solar word{number} " + f"x{number}y " * 100) for number in range(12)])
    assert len(sm.section(sm.recall(memory.notes(SQUAD), "solar", 20))) < sm.RECALL_CHARS + 300


def test_notes_can_be_written_changed_and_deleted(squad):
    note = client.post(URL, json=_note("Panels need sun.")).json()
    assert note["status"] == "approved"
    assert client.post(URL, json=_note("panels need SUN")).status_code == 409
    changed = client.patch(f"{URL}/{note['id']}", json={"text": "Panels need light."}).json()
    assert changed["text"] == "Panels need light." and changed["kind"] == "fact"
    assert client.patch(f"{URL}/{note['id']}", json={"text": "  "}).status_code == 400
    assert client.patch(f"{URL}/nope", json={"pinned": True}).status_code == 404
    assert client.post(f"{URL}/delete", json={"note_ids": [note["id"]]}).json() == {"deleted": 1}
    assert _texts() == []
    assert client.get("/api/squads/no-such-squad/memory").status_code == 404


def test_a_full_memory_drops_the_oldest_note_that_is_not_pinned(squad, monkeypatch):
    monkeypatch.setattr(sm, "MAX_NOTES", 2)
    first, _ = sm.squad_memory.add(SQUAD, [_note("alpha"), _note("beta")])
    sm.squad_memory.change(SQUAD, first["id"], {"pinned": True})
    sm.squad_memory.add(SQUAD, [_note("gamma")])
    assert _texts() == ["gamma", "alpha"]


def test_the_block_is_checked():
    def problems(members=(AGENT,), parts=(), **memory):
        return validate_pipeline(normalize_pipeline(_pipeline(**memory)), LEAD, list(members), None, (), parts)

    assert problems() == []
    assert any("not the Lead or a member" in text for text in problems(links={"stranger": "read"}))
    assert any("can't read notes" in text for text in problems(parts=(AGENT,)))
    assert problems(parts=(AGENT,), links={AGENT: "save"}) == []
    assert any("notes" in text for text in problems(max_notes=0))


def test_a_save_that_does_not_know_the_block_keeps_it(squad, monkeypatch):
    monkeypatch.setattr(lo.squad_registry, "_validate_definition", lambda *a: None)  # it looks in the real library
    member = {"agent_id": "page-reader", "name": "Page Reader"}
    pipeline = {"nodes": [{"agent": "page-reader"}], "edges": [["START", "page-reader"], ["page-reader", "FINISH"]]}

    def save(**extra):
        draft = SquadFolderSave.model_validate({
            "name": "Memory squad", "lead": {"agent_id": "memory-squad-lead", "name": "Lead", "prompt": "Lead."},
            "members": [member], "pipeline": {**pipeline, **extra}})
        squad_architect.save_folder(SQUAD, draft)
        return squad_manager.read_definition(SQUAD)["pipeline"]

    memory = {"links": {"page-reader": "save"}, "keep": ["fact"], "approval": False, "max_notes": 3}
    assert save(memory=memory, layout={"MEMORY": {"x": 1, "y": 2}})["memory"] == memory
    kept = save()
    assert kept["memory"] == memory and kept["layout"]["MEMORY"] == {"x": 1, "y": 2}
    assert "memory" not in save(memory=None)
