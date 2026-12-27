"""The list of squad runs behind the builder's Test runs window: waiting, running and done runs, stop, run again
and delete. The squads' work is stubbed, so no model is needed."""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient

import orchestration.logic_orchestration as lo
from orchestration import logic_runs
from orchestration.schemas_orchestration import OrchestrationRequest, OrchestrationResponse
from orchestration_engine.telemetry.telemetry import TelemetrySuite
from server import app

client = TestClient(app)
RUNS = "/api/orchestration/runs"


@pytest.fixture
def archive(tmp_path, monkeypatch):
    suite = TelemetrySuite(tmp_path)
    monkeypatch.setattr(lo, "telemetry_suite", suite)
    monkeypatch.setattr(logic_runs, "telemetry_suite", suite)
    monkeypatch.setattr(lo.telemetry_bus, "_archive", suite)
    monkeypatch.setattr(lo.run_results, "_archive", suite)
    return suite


@pytest.fixture
def worker(archive, monkeypatch):
    """Every run waits for ``release`` and then succeeds, unless it was stopped."""
    release = threading.Event()
    done: list[str] = []

    def run(request: OrchestrationRequest) -> OrchestrationResponse:
        trace_id = request.trace_id
        lo.telemetry_bus.log_event(trace_id, "RUN_STARTED", "orchestrator", request.squad_id,
                                   {"squad_id": request.squad_id, "pattern": "lead"})
        while not release.is_set() and not lo.codebuilder_run_state.is_cancelled(trace_id):
            time.sleep(0.01)
        status = "cancelled" if lo.codebuilder_run_state.is_cancelled(trace_id) else "success"
        lo.run_results.save(trace_id, {"trace_id": trace_id, "squad_id": request.squad_id, "status": status,
                                       "query": request.user_query, "final_answer": "answer"})
        done.append(trace_id)
        lo.telemetry_bus.log_event(trace_id, "RUN_COMPLETE", "orchestrator", request.squad_id, {"status": status})
        lo.telemetry_bus.finish_trace(trace_id)

    monkeypatch.setattr(lo.pipeline_registry, "run_orchestration", run)
    yield release, done
    release.set()
    _until(lambda: not {row["status"] for row in _rows()} & logic_runs.ACTIVE)


def _delete(*run_ids):
    reply = client.post(f"{RUNS}/delete", json={"run_ids": run_ids})
    assert reply.status_code == 200, reply.text
    return reply.json()


def _rows():
    return client.get(RUNS).json()["runs"]


def _status(run_id):
    return next(row["status"] for row in _rows() if row["run_id"] == run_id)


def _until(ready):
    for _ in range(500):
        if ready():
            return
        time.sleep(0.01)
    raise AssertionError("timed out")


def _start(query, **parameters):
    reply = client.post("/api/orchestration/run/start",
                        json={"squad_id": "research-lite", "user_query": query, "parameters": parameters})
    assert reply.status_code == 200, reply.text
    return reply.json()["trace_id"]


def test_runs_are_listed_from_waiting_to_done(worker):
    release, _ = worker
    first, second = _start("first"), _start("second")
    _until(lambda: _status(first) == "running")
    assert _status(second) == "queued"
    assert [(row["run_id"], row["query"]) for row in _rows()] == [(second, "second"), (first, "first")]
    release.set()
    _until(lambda: _status(second) == "success")
    assert all(row["finished_at"] and row["squad_exists"] for row in _rows())


def test_a_waiting_run_stops_at_once_and_never_starts(worker):
    release, done = worker
    first, second = _start("first"), _start("second")
    _until(lambda: _status(first) == "running")
    assert client.post(f"{RUNS}/{second}/cancel").status_code == 200
    assert _status(second) == "cancelled" and _status(first) == "running"
    assert "before it started" in client.get(f"{RUNS}/{second}").json()["final_answer"]
    release.set()
    _until(lambda: _status(first) == "success")
    third = _start("third")
    _until(lambda: _status(third) == "success")
    assert done == [first, third]


def test_stopped_waiting_runs_give_their_place_back(worker):
    first = _start("first")
    _until(lambda: _status(first) == "running")
    for _ in range(12):  # more than the queue holds
        client.post(f"{RUNS}/{_start('again')}/cancel")


def test_run_again_repeats_the_whole_request(worker, archive):
    release, _ = worker
    release.set()
    query = "long " * 200
    first = _start(query, depth=3)
    _until(lambda: _status(first) == "success")
    again = client.post(f"{RUNS}/{first}/again").json()["trace_id"]
    assert again != first
    saved = archive.read_start(again)
    assert saved["user_query"] == query and saved["parameters"] == {"depth": 3}


def test_an_older_run_is_repeated_from_its_result(worker, archive):
    worker[0].set()
    archive.record_result("tr_old", {"squad_id": "research-lite", "status": "success", "query": "old one"})
    again = client.post(f"{RUNS}/tr_old/again").json()["trace_id"]
    assert archive.read_start(again)["user_query"] == "old one"
    archive.record_result("tr_older", {"squad_id": "research-lite", "status": "error"})
    assert client.post(f"{RUNS}/tr_older/again").status_code == 400


def test_delete_all_keeps_the_runs_that_are_going_on(worker):
    release, _ = worker
    release.set()
    ended = [_start("first"), _start("second")]
    _until(lambda: {_status(run_id) for run_id in ended} == {"success"})
    release.clear()
    going, waiting = _start("third"), _start("fourth")
    _until(lambda: _status(going) == "running")
    reply = _delete(*ended, going, waiting)
    assert reply == {"deleted": ended, "active": [going, waiting], "failed": []}
    assert {row["run_id"] for row in _rows()} == {going, waiting}
    assert client.get(f"{RUNS}/{ended[0]}").status_code == 404
    assert _delete(*ended)["deleted"] == []


def test_a_run_cut_off_by_a_restart_is_interrupted_and_can_be_deleted(archive):
    archive.record_event({"trace_id": "tr_cut", "event_type": "RUN_STARTED", "timestamp": "2026-01-01T00:00:00+00:00",
                          "data": {"squad_id": "research-lite"}})
    assert _status("tr_cut") == "interrupted"
    assert _delete("tr_cut")["deleted"] == ["tr_cut"]


def test_the_managers_own_runs_are_not_listed_but_can_be_deleted(archive):
    archive.record_result("tr_manager", {"squad_id": logic_runs.MANAGER_ID, "status": "success", "query": "q"})
    assert _rows() == []
    assert _delete("tr_manager")["deleted"] == ["tr_manager"]


def test_a_run_with_only_a_scratchpad_can_be_deleted_once_it_ended(archive):
    lo.squad_scratchpad.begin("tr_notes", "research-lite", "q")
    assert _delete("tr_notes")["deleted"] == []
    lo.squad_scratchpad.finish("tr_notes", "success")
    assert _delete("tr_notes")["deleted"] == ["tr_notes"]
    assert lo.squad_scratchpad.get("tr_notes") is None


def test_an_id_that_is_a_path_deletes_nothing(archive):
    archive.record_result("tr_safe", {"squad_id": "research-lite", "status": "success"})
    assert _delete("../runs", "..", ".")["deleted"] == []
    assert _status("tr_safe") == "success"


def test_a_sequential_squad_stops_between_its_members(archive, monkeypatch):
    ran = []

    def turn(agent, prompt, *args, trace_id=None, **kwargs):
        ran.append(agent)
        lo.codebuilder_run_state.cancel(trace_id)
        return "done"

    monkeypatch.setattr(lo.subagent_runner, "run_agent_turn", turn)
    monkeypatch.setattr(lo, "_squad_for_request", lambda request: None)
    lo.codebuilder_run_state.begin("tr_seq", "")
    try:
        response = lo.SequentialPattern().execute(OrchestrationRequest(
            trace_id="tr_seq", user_query="q", primary_agent="boss", subagents=["one", "two"]))
    finally:
        lo.squad_scratchpad.clear("tr_seq")
    assert response.status == "cancelled" and ran == ["one"]
