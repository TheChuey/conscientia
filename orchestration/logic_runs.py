"""The list of squad runs: what is waiting, running and done, with run again and delete (the builder's Test runs).

The run archive (``telemetry_suite``) holds every run. A run whose archive says it is going on, but that began
before this server process, was cut off by a restart: it is listed as ``interrupted``.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any

from orchestration.logic_manager import MANAGER_ID
from orchestration.logic_orchestration import (
    codebuilder_run_state,
    run_results,
    run_service,
    squad_registry,
)
from orchestration.schemas_orchestration import OrchestrationRequest
from orchestration_engine.telemetry.interface_telemetry import telemetry_suite
from scratchpadMemory.interface_scratchpadMemory import squad_scratchpad

ACTIVE = frozenset({"queued", "running", "stopping"})
SEARCHED_RUNS = 50   # how far back last_calls looks
LISTED_FIELDS = ("run_id", "squad_id", "query", "queued_at", "started_at", "finished_at")


class RunNotFound(LookupError):
    """No squad run with this id is in the archive."""


class SquadRuns:
    def __init__(self) -> None:
        self._server_started = datetime.now(timezone.utc)

    def _status(self, meta: dict[str, Any]) -> str:
        status = str(meta.get("status") or "unknown")
        if status not in ACTIVE:
            return status
        try:
            began = datetime.fromisoformat(str(meta.get("started_at") or meta.get("queued_at")))
        except ValueError:
            return "interrupted"
        if began < self._server_started:
            return "interrupted"
        return "stopping" if codebuilder_run_state.is_cancelled(meta["run_id"]) else status

    def list(self) -> list[dict[str, Any]]:
        """Every squad run, newest first. The Manager's own runs are not a squad's and are left out."""
        names = {squad["squad_id"]: squad["name"] for squad in squad_registry.list_squads()}
        return [
            {**{key: meta.get(key) or "" for key in LISTED_FIELDS}, "status": self._status(meta),
             "squad_name": names.get(meta["squad_id"], meta["squad_id"]), "squad_exists": meta["squad_id"] in names}
            for meta in telemetry_suite.list_runs()
            if meta.get("squad_id") not in (None, "", "unregistered", MANAGER_ID)
        ]

    def last_calls(self, box: str) -> dict[str, Any] | None:
        """The tool calls a part made in the last ended run it took part in, with whether each one worked."""
        for run in self.list()[:SEARCHED_RUNS]:
            if run["status"] in ACTIVE:
                continue
            payload = (run_results.get(run["run_id"]) or {}).get("result_payload") or {}
            found = [exchange for exchange in payload.get("exchanges") or [] if exchange.get("to") == box]
            if found:
                return {**run, "exchanges": [{"task_id": exchange["task_id"], "calls": exchange["calls"]} for exchange in found]}
        return None

    @staticmethod
    def _meta(run_id: str) -> dict[str, Any]:
        meta = telemetry_suite.run_info(run_id)
        if meta is None or meta.get("squad_id") == MANAGER_ID:
            raise RunNotFound("This run is not in the archive.")
        return meta

    def run_again(self, run_id: str) -> dict[str, str]:
        """Queue the same request on the squad as it is now. A run from before requests were archived is
        repeated from the request text in its result."""
        meta = self._meta(run_id)
        saved = telemetry_suite.read_start(run_id)
        if saved is None:
            query = (telemetry_suite.read_result(run_id) or {}).get("query")
            if not query:
                raise ValueError("The request of this run was not saved, so it can't be run again.")
            saved = {"squad_id": meta.get("squad_id"), "user_query": query}
        # the squad may have another pattern by now
        return run_service.start(OrchestrationRequest(**{**saved, "pattern": None}))

    def delete(self, run_ids: Iterable[str]) -> dict[str, Any]:
        """Delete runs that have ended: archive, result and squad scratchpad. Files and artifacts they saved stay.
        Takes the Manager's runs and runs that have only a scratchpad too. Active runs are kept."""
        active, ended = [], []
        for run_id in dict.fromkeys(run_ids):
            meta = telemetry_suite.run_info(run_id)
            (active if meta is not None and self._status(meta) in ACTIVE else ended).append(run_id)
        deleted, failed = set(squad_scratchpad.clear_runs(ended)), []
        for run_id in ended:
            try:
                if telemetry_suite.delete_run(run_id):
                    deleted.add(run_id)
            except OSError:  # Windows refuses while another program has one of the files open
                failed.append(run_id)
                continue
            run_results.forget(run_id)
        return {"deleted": [run_id for run_id in ended if run_id in deleted and run_id not in failed],
                "active": active, "failed": failed}


squad_runs = SquadRuns()
