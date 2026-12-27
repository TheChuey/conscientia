"""The list of squad runs: what is waiting, running and done, with run again and delete (the builder's Test runs).

The run archive (``telemetry_suite``) holds every run. A run whose archive says it is going on, but that began
before this server process, was cut off by a restart: it is listed as ``interrupted``.
"""
from __future__ import annotations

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
LISTED_FIELDS = ("run_id", "squad_id", "query", "queued_at", "started_at", "finished_at")


class RunNotFound(LookupError):
    """No squad run with this id is in the archive."""


class RunStillActive(RuntimeError):
    """The run has to end before it can be deleted."""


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

    def delete(self, run_id: str) -> None:
        """Delete a run that has ended: its archive, its result and its squad scratchpad. Files it saved stay."""
        if self._status(self._meta(run_id)) in ACTIVE:
            raise RunStillActive("Stop this run before deleting it.")
        squad_scratchpad.clear(run_id)
        telemetry_suite.delete_run(run_id)
        run_results.forget(run_id)


squad_runs = SquadRuns()
