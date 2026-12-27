"""Squad memory: the notes a squad keeps between its runs (the Memory block in the builder).

The squad scratchpad (scratchpadMemory) belongs to one run. These notes outlive it: when a run starts, Conscientia
puts the ones that fit the request in front of the boxes linked to the block, and when it ends it saves what is
worth keeping. ``orchestration`` does both; this module stores, finds and checks notes and calls no model.

The notes are in ``library/squads/<id>/.memory.json`` (gitignored), so they move with the squad's folder when it is
deleted or put back. A note that waits for the user's OK is stored, but no run is given it.
"""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from squads.logic_squad_folders import (
    MEMORY_DEFAULTS,
    MEMORY_KEY,
    MEMORY_KINDS,
    squad_manager,
)

MEMORY_FILE = ".memory.json"
MAX_NOTES = 500
TEXT_LIMIT = 600
SOURCE_LIMIT = 300
RECALL_CHARS = 2500  # all notes one box is given, so they stay small in a local model's window
SAME_NOTE = 0.8  # the share of words two notes have in common before the second is not saved again

APPROVED, WAITING = "approved", "waiting"
KIND_LABELS = {"fact": "Fact", "preference": "The user's preference", "lesson": "Lesson", "answer": "Earlier answer"}

_WORD = re.compile(r"\w+")
_COMMON = frozenset("a an and are as at be by can did do does for from had has have how i in is it its me my of on or "
                    "our please that the their then there these they this to was we were what when where which who why "
                    "will with you your".split())


def _words(text: str) -> set[str]:
    """The words that say what a text is about, without a plural's s."""
    found = (word for word in _WORD.findall(str(text or "").lower()) if word not in _COMMON)
    return {word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word for word in found}


def _same(one: set[str], other: set[str]) -> bool:
    return bool(one and other) and len(one & other) / len(one | other) >= SAME_NOTE


def _clean(text: Any, limit: int) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[:limit - 1].rstrip() + "…"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def settings_of(pipeline: dict[str, Any] | None) -> dict[str, Any] | None:
    """The Memory block of a pipeline with every setting filled in; None for a squad without one."""
    memory = (pipeline or {}).get(MEMORY_KEY)
    return {**MEMORY_DEFAULTS, **memory} if isinstance(memory, dict) else None


def reads(settings: dict[str, Any] | None, agent: str) -> bool:
    return bool(settings) and settings["links"].get(agent) in ("read", "both")


def saves(settings: dict[str, Any] | None, agent: str) -> bool:
    return bool(settings) and settings["links"].get(agent) in ("save", "both")


def recall(notes: Iterable[dict[str, Any]], text: str, limit: int) -> list[dict[str, Any]]:
    """The approved notes for a request or a task: pinned ones, then the user's preferences, then those that share
    the most words with ``text``. A note that shares none is left out. At most ``limit`` notes and RECALL_CHARS."""
    wanted = _words(text)
    ranked = []
    for note in notes:
        if note["status"] != APPROVED:
            continue
        shared = len(wanted & _words(f"{note['text']} {note['source']}"))
        if note["pinned"] or note["kind"] == "preference" or shared:
            ranked.append(((note["pinned"], note["kind"] == "preference", shared, note["updated_at"]), note))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    chosen, room = [], RECALL_CHARS
    for _, note in ranked:
        size = len(line_of(note)) + 1
        if len(chosen) == limit:
            break
        if size <= room:
            chosen.append(note)
            room -= size
    return chosen


def line_of(note: dict[str, Any]) -> str:
    source = f" (source: {note['source']})" if note["source"] else ""
    return f"- {KIND_LABELS[note['kind']]}, {note['updated_at'][:10]}: {note['text']}{source}"


def section(notes: list[dict[str, Any]]) -> str:
    """The notes as a box reads them; '' when there are none."""
    if not notes:
        return ""
    return "\n".join(["Notes this squad kept from earlier runs. They can be out of date: when a result of this run says "
                      "something else, use the result.", *map(line_of, notes)])


class SquadMemory:
    """Reads and changes the notes of each squad."""

    def __init__(self) -> None:
        self._lock = threading.RLock()

    @staticmethod
    def _path(squad_id: str) -> Path:
        folder = squad_manager.folder(squad_id)
        if not folder.is_dir():
            raise FileNotFoundError(f"Squad folder not found: {squad_id}")
        return folder / MEMORY_FILE

    def notes(self, squad_id: str) -> list[dict[str, Any]]:
        """Every note of a squad, newest first."""
        path = self._path(squad_id)
        with self._lock:
            if not path.is_file():
                return []
            try:
                notes = json.loads(path.read_text(encoding="utf-8"))["notes"]
            except (OSError, ValueError, KeyError, TypeError) as exc:
                raise RuntimeError(f"Could not read the memory of '{squad_id}' ({path}): {exc}") from exc
        return list(reversed(notes))

    def _write(self, squad_id: str, newest_first: list[dict[str, Any]]) -> None:
        squad_manager._write_json(self._path(squad_id), {"notes": list(reversed(newest_first))}, prefix=".memory.")

    def add(self, squad_id: str, notes: Iterable[dict[str, Any]], *, status: str = APPROVED,
            run_id: str = "") -> list[dict[str, Any]]:
        """Save the notes that say something new and return them. A full memory drops its oldest note that is not
        pinned."""
        with self._lock:
            stored = self.notes(squad_id)
            known = [(note["kind"], _words(note["text"])) for note in stored]
            added = []
            for note in notes:
                kind, text = note.get("kind"), _clean(note.get("text"), TEXT_LIMIT)
                if kind not in MEMORY_KINDS:
                    raise ValueError(f"A note's kind is one of: {', '.join(MEMORY_KINDS)}.")
                words = _words(text)
                if not text or any(kind == other and _same(words, seen) for other, seen in known):
                    continue
                known.append((kind, words))
                now = _now()
                added.append({"id": uuid.uuid4().hex[:12], "kind": kind, "text": text,
                              "source": _clean(note.get("source"), SOURCE_LIMIT), "status": status, "pinned": False,
                              "run_id": run_id, "created_at": now, "updated_at": now})
            if added:
                kept = [*reversed(added), *stored]
                while len(kept) > MAX_NOTES:
                    oldest = next((note for note in reversed(kept) if not note["pinned"]), None)
                    if oldest is None:
                        raise ValueError(f"The memory is full: {MAX_NOTES} pinned notes. Unpin or delete some first.")
                    kept.remove(oldest)
                self._write(squad_id, kept)
        return added

    def change(self, squad_id: str, note_id: str, update: dict[str, Any]) -> dict[str, Any]:
        """Change a note's text, kind, source, pin or status."""
        with self._lock:
            stored = self.notes(squad_id)
            note = next((note for note in stored if note["id"] == note_id), None)
            if note is None:
                raise FileNotFoundError("That note is not there any more.")
            if "text" in update:
                update["text"] = _clean(update["text"], TEXT_LIMIT)
                if not update["text"]:
                    raise ValueError("A note needs some text.")
            if "source" in update:
                update["source"] = _clean(update["source"], SOURCE_LIMIT)
            if any(update.get(key, note[key]) != note[key] for key in ("text", "source", "kind")):
                update["updated_at"] = _now()
            note.update(update)
            self._write(squad_id, stored)
        return note

    def delete(self, squad_id: str, note_ids: Iterable[str]) -> int:
        """Delete these notes; returns how many there were."""
        wanted = set(note_ids)
        with self._lock:
            stored = self.notes(squad_id)
            kept = [note for note in stored if note["id"] not in wanted]
            if len(kept) != len(stored):
                self._write(squad_id, kept)
        return len(stored) - len(kept)

    def approve(self, squad_id: str, note_ids: Iterable[str]) -> int:
        """Let runs use these waiting notes; returns how many were waiting."""
        wanted = set(note_ids)
        with self._lock:
            stored = self.notes(squad_id)
            waiting = [note for note in stored if note["id"] in wanted and note["status"] == WAITING]
            for note in waiting:
                note["status"] = APPROVED
            if waiting:
                self._write(squad_id, stored)
        return len(waiting)


squad_memory = SquadMemory()
