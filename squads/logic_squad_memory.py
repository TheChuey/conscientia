"""Memory modules: what a squad's boxes were given and returned, held after the run.

A module on the squad's drawing (``pipeline.memories``) is connected to one box, which then has memory. After every
task of the box the module holds a card: an exact copy of what went in and what came out. An agent or the Lead reads the
newest result when it works again, later in the same run and in the next ones. Modules with the same ``group`` are
joined: their boxes read each other's newest results too. No model is asked, here or in
``orchestration``, which fills and reads the modules while a run goes on.

The cards are in ``library/squads/<id>/.memory-cards.json`` (gitignored), so they move with the squad's folder.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from squads.logic_squad_folders import squad_manager

CARDS_FILE = ".memory-cards.json"
DONE = "done"
MAX_CARDS = 200  # a module that holds everything still lets go of older cards that are not pinned
VALUE_CHARS = 50_000  # one value of a card
SHOWN_LEAST, SHOWN_EACH, SHOWN_TOTAL = 300, 3000, 6000  # what a box is given to read, so it stays small in a local model's window


def _text(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= VALUE_CHARS else f"{text[:VALUE_CHARS]}\n[Cut: {len(text) - VALUE_CHARS} more characters]"


def card(*, box: str, name: str, run_id: str, task_id: str, request: str, status: str, given: Iterable[dict[str, Any]],
         output: Any, takes: str = "task", kind: str = "text", records: Iterable[dict[str, Any]] = ()) -> dict[str, Any]:
    """What went into a box and what came out of it, with the kind of data of each (``takes`` and ``kind``).
    ``records`` is a part's or step's typed result."""
    return {"id": uuid.uuid4().hex[:12], "box": box, "name": name, "run_id": run_id, "task_id": task_id,
            "request": _text(request), "status": status, "pinned": False,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "input": [{key: _text(value) for key, value in item.items()} for item in given],
            "takes": takes, "output": _text(output), "kind": kind,
            "records": [{key: _text(value) for key, value in record.items()} for record in records]}


def of_box(modules: Iterable[dict[str, Any]], box: str) -> list[dict[str, Any]]:
    """The module of a box, if it has one."""
    return [module for module in modules if module["box"] == box]


def read_by(modules: Iterable[dict[str, Any]], box: str) -> list[dict[str, Any]]:
    """The modules a box can read: its own first, then the ones joined to it."""
    modules = list(modules)
    own = of_box(modules, box)
    groups = {module["group"] for module in own if module["group"]}
    return [*own, *(module for module in modules if module["group"] in groups and module not in own)]


def to_use(cards: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The cards a box can use, of those given newest first: the newest result and the pinned ones (a module
    that was moved also has cards of the box before). A task that failed has nothing to use."""
    chosen, boxes = [], set()
    for item in cards:
        if item["status"] == DONE and item["output"].strip() and (item["pinned"] or item["box"] not in boxes):
            chosen.append(item)
            boxes.add(item["box"])
    return chosen


def section(held: Iterable[tuple[dict[str, Any], dict[str, Any]]], run_id: str) -> tuple[str, list[dict[str, Any]]]:
    """(module, card) pairs as a box reads them, and the cards that fitted. What a short one leaves is for
    the ones after it, so that joined modules all have a share."""
    held = list(held)[:SHOWN_TOTAL // SHOWN_LEAST]
    blocks, shown, room = [], [], SHOWN_TOTAL
    for index, (module, item) in enumerate(held):
        text = item["output"].strip()
        limit = min(SHOWN_EACH, room // (len(held) - index))
        cut = f"\n[Cut at {limit} of {len(text)} characters]" if len(text) > limit else ""
        when = "earlier in this run" if item["run_id"] == run_id else \
            f"on {item['at'][:10]}, for the request \"{' '.join(item['request'].split())[:200]}\""
        blocks.append(f"## {module['name']}: {item['name']} returned this {when}\n{text[:limit]}{cut}")
        shown.append(item)
        room -= min(len(text), limit)
    if not blocks:
        return "", []
    return "\n\n".join(["Exact copies of results that were kept for you. A result of an earlier run can be about "
                        "another request or out of date.", *blocks]), shown


class MemoryCards:
    """Reads and changes the cards of each squad's modules."""

    def __init__(self) -> None:
        self._lock = threading.RLock()

    @staticmethod
    def _path(squad_id: str) -> Path:
        folder = squad_manager.folder(squad_id)
        if not folder.is_dir():
            raise FileNotFoundError(f"Squad folder not found: {squad_id}")
        return folder / CARDS_FILE

    def cards(self, squad_id: str) -> dict[str, list[dict[str, Any]]]:
        """The cards of every module, newest first."""
        path = self._path(squad_id)
        with self._lock:
            if not path.is_file():
                return {}
            try:
                found = json.loads(path.read_text(encoding="utf-8"))["modules"]
                return {module: list(cards) for module, cards in found.items()}
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                raise RuntimeError(f"Could not read what the memory modules of '{squad_id}' hold ({path}): {exc}") from exc

    def _write(self, squad_id: str, cards: dict[str, list[dict[str, Any]]]) -> None:
        squad_manager._write_json(self._path(squad_id), {"modules": {key: held for key, held in cards.items() if held}},
                                  prefix=".cards.")

    def hold(self, squad_id: str, modules: Iterable[dict[str, Any]], item: dict[str, Any]) -> None:
        """Put a card into these modules. Each keeps the cards of its newest ``hold`` runs (0: of every run), up to
        MAX_CARDS, and its pinned ones."""
        with self._lock:
            cards = self.cards(squad_id)
            for module in modules:
                held = [{**item, "id": uuid.uuid4().hex[:12]}, *cards.get(module["id"], [])]
                runs = list(dict.fromkeys(entry["run_id"] for entry in held))
                kept = set(runs[:module["hold"]] if module["hold"] else runs)
                loose = [entry["id"] for entry in held if not entry["pinned"] and entry["run_id"] in kept][:MAX_CARDS]
                cards[module["id"]] = [entry for entry in held if entry["pinned"] or entry["id"] in loose]
            self._write(squad_id, cards)

    def pin(self, squad_id: str, card_id: str, pinned: bool) -> dict[str, Any]:
        with self._lock:
            cards = self.cards(squad_id)
            found = next((entry for held in cards.values() for entry in held if entry["id"] == card_id), None)
            if found is None:
                raise FileNotFoundError("That card is not there any more.")
            found["pinned"] = pinned
            self._write(squad_id, cards)
        return found

    def delete(self, squad_id: str, card_ids: Iterable[str]) -> int:
        """Delete these cards; returns how many there were."""
        wanted, removed = set(card_ids), 0
        with self._lock:
            cards = self.cards(squad_id)
            for module, held in cards.items():
                cards[module] = [entry for entry in held if entry["id"] not in wanted]
                removed += len(held) - len(cards[module])
            if removed:
                self._write(squad_id, cards)
        return removed

    def keep_only(self, squad_id: str, modules: Iterable[str]) -> None:
        """Delete the cards of modules the squad no longer has."""
        kept = set(modules)
        with self._lock:
            cards = self.cards(squad_id)
            if set(cards) - kept:
                self._write(squad_id, {module: held for module, held in cards.items() if module in kept})


memory_cards = MemoryCards()
