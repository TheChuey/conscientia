"""Buffers: boxes in the arrows of a squad that hold what comes in until another box needs it.

A buffer (``pipeline.buffers``) takes the results of the boxes in ``from`` and hands them to the boxes in ``to``. It is
not a member: no model runs it and the Lead never calls it. The arrows between those boxes stay in ``pipeline.edges``,
so the Lead's order does not change; only the way the data travels does.

What it holds is organized into sections by code, as ``organize`` says:

    item     one section for each file, page or result that came in
    heading  text is split at its Markdown headings, so an agent before the buffer can organize text by writing them
    size     text is split into pieces of about PIECE_CHARS characters

A step or a part gets the sections as separate records. An agent gets all the text when it fits ``limit``, else a list of
the sections to open one by one (``give`` is "list") or an equal share of each (``give`` is "text").

A new run replaces what is not saved. The sections are in ``library/squads/<id>/.buffers.json`` (gitignored).
LeadPattern (``orchestration``) fills and reads the buffers while a run goes on.
"""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from squads.logic_squad_folders import squad_manager

BUFFERS_FILE = ".buffers.json"
MAX_SECTIONS = 300  # in one buffer
PIECE_CHARS = 8_000  # as much as an agent reads with one read_artifact call
PREVIEW_CHARS = 160
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")


def _by_heading(title: str, text: str) -> list[tuple[str, str]]:
    """(title, text) for each Markdown heading. Text before the first one keeps the title it came with."""
    parts: list[tuple[str, list[str]]] = [(title, [])]
    fenced = False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
        found = None if fenced else HEADING.match(line)
        if found:
            parts.append((f"{title}: {found.group(1)}", []))
        parts[-1][1].append(line)
    return [(name, "\n".join(lines).strip()) for name, lines in parts if "".join(lines).strip()]


def _by_size(title: str, text: str) -> list[tuple[str, str]]:
    """(title, text) for pieces of up to PIECE_CHARS, cut at the end of a paragraph, line or word where there is one."""
    pieces, rest = [], text.strip()
    while len(rest) > PIECE_CHARS:
        cut = next((at for mark in ("\n\n", "\n", " ") if (at := rest.rfind(mark, PIECE_CHARS // 2, PIECE_CHARS)) > 0), PIECE_CHARS)
        pieces.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    pieces.append(rest)
    return [(title if len(pieces) == 1 else f"{title}, part {number} of {len(pieces)}", piece)
            for number, piece in enumerate(pieces, 1) if piece]


def sections_of(records: Iterable[dict[str, Any]], *, organize: str, kind: str, output: str, box: str, name: str,
                run_id: str) -> list[dict[str, Any]]:
    """A box's result as sections. Text is one section for each record, or split further. Other data (addresses, picked
    passages) only has meaning as a whole, so it stays one section with its records."""
    common = {"kind": kind, "box": box, "name": name, "run_id": run_id, "saved": False,
              "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    records = [dict(record) for record in records]
    if kind != "text":
        return [{"id": uuid.uuid4().hex[:12], "title": name, "text": output, "records": records, **common}] if records else []
    split = {"heading": _by_heading, "size": _by_size}.get(organize, lambda title, text: [(title, text)])
    found = []
    for record in records or [{"text": output}]:
        text = str(record.pop("text", "") or record.get("quote") or record.get("note") or "")
        if text.strip():
            title = " ".join(str(record.get("title") or record.get("file_path") or name).split())[:160]
            found += [{"id": uuid.uuid4().hex[:12], "title": part[:200], "text": piece, "fields": record, **common}
                      for part, piece in split(title, text)]
    return found


def records_of(sections: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The sections as the records a step or a part works on."""
    return [record for item in sections for record in
            (item["records"] if "records" in item else [{**item["fields"], "title": item["title"], "text": item["text"]}])]


def _shares(lengths: list[int], limit: int) -> list[int]:
    """How much of each text fits when they share ``limit``: what a short one leaves is for the longer ones."""
    shares, room = [0] * len(lengths), limit
    for done, index in enumerate(sorted(range(len(lengths)), key=lengths.__getitem__)):
        shares[index] = min(lengths[index], room // (len(lengths) - done))
        room -= shares[index]
    return shares


def as_text(sections: list[dict[str, Any]], limit: int) -> str:
    """The sections' text, whole when it fits ``limit``, else an equal share of each."""
    shares = _shares([len(item["text"]) for item in sections], limit)
    return "\n\n".join(f"## {item['title']} (from {item['name']})\n{item['text'][:share]}"
                       + (f"\n[Cut at {share:,} of {len(item['text']):,} characters]" if share < len(item["text"]) else "")
                       for item, share in zip(sections, shares))


def preview(item: dict[str, Any], size: int = PREVIEW_CHARS) -> str:
    text = item["text"]
    if "--- CONTENT ---" in text[:1500]:  # past the header that Read a document writes
        text = text.split("--- CONTENT ---", 1)[1]
    return " ".join(text[:size * 4].split())[:size]


def as_list(sections: list[dict[str, Any]], ids: list[str]) -> str:
    """The list an agent opens sections from; ``ids`` are the ones read_artifact takes."""
    lines = [f"- {short}: {item['title']} ({len(item['text']):,} characters, from {item['name']}). Starts: \"{preview(item)}\""
             for item, short in zip(sections, ids)]
    return "\n".join([f"{len(sections)} sections are held for you. This list only shows how each one starts.", *lines, "",
                      f"To read one, call read_artifact with its id, for example artifact_id \"{ids[0]}\" and offset \"0\". Open the "
                      "sections your task needs before you answer. Never say what a section holds without opening it."])


class BufferStore:
    """Reads and changes the sections in each squad's buffers."""

    def __init__(self) -> None:
        self._lock = threading.RLock()

    @staticmethod
    def _path(squad_id: str) -> Path:
        folder = squad_manager.folder(squad_id)
        if not folder.is_dir():
            raise FileNotFoundError(f"Squad folder not found: {squad_id}")
        return folder / BUFFERS_FILE

    def sections(self, squad_id: str) -> dict[str, list[dict[str, Any]]]:
        """The sections of every buffer, in the order in which they came in."""
        path = self._path(squad_id)
        with self._lock:
            if not path.is_file():
                return {}
            try:
                return {key: list(held) for key, held in json.loads(path.read_text(encoding="utf-8"))["buffers"].items()}
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                raise RuntimeError(f"Could not read what the buffers of '{squad_id}' hold ({path}): {exc}") from exc

    def overview(self, squad_id: str) -> dict[str, list[dict[str, Any]]]:
        """The sections without their whole text, for the builder."""
        return {key: [{**{name: item[name] for name in ("id", "title", "kind", "box", "name", "run_id", "at", "saved")},
                       "chars": len(item["text"]), "preview": preview(item, 300)} for item in held]
                for key, held in self.sections(squad_id).items()}

    def section(self, squad_id: str, section_id: str) -> dict[str, Any]:
        found = next((item for held in self.sections(squad_id).values() for item in held if item["id"] == section_id), None)
        if found is None:
            raise FileNotFoundError("That section is not there any more.")
        return found

    def _write(self, squad_id: str, buffers: dict[str, list[dict[str, Any]]]) -> None:
        squad_manager._write_json(self._path(squad_id), {"buffers": {key: held for key, held in buffers.items() if held}},
                                  prefix=".buffers.")

    def fill(self, squad_id: str, found: dict[str, list[dict[str, Any]]], *, box: str, run_id: str) -> dict[str, int]:
        """Put a box's new sections into buffers ({buffer id: sections}). They take the place of what the box left
        before and of everything an earlier run left, except what is saved. Returns how many did not fit in each."""
        left_out = {}
        with self._lock:
            buffers = self.sections(squad_id)
            for key, new in found.items():
                kept = [item for item in buffers.get(key, []) if item["saved"] or (item["run_id"] == run_id and item["box"] != box)]
                saved = {(item["title"], item["text"]) for item in kept if item["saved"]}
                new = [item for item in new if (item["title"], item["text"]) not in saved]
                room = max(0, MAX_SECTIONS - len(kept))
                buffers[key] = [*kept, *new[:room]]
                left_out[key] = len(new[room:])
            self._write(squad_id, buffers)
        return left_out

    def save(self, squad_id: str, section_ids: Iterable[str], saved: bool) -> int:
        """Save sections, so that later runs keep and use them, or stop saving them; returns how many there were."""
        wanted, changed = set(section_ids), 0
        with self._lock:
            buffers = self.sections(squad_id)
            for item in (item for held in buffers.values() for item in held if item["id"] in wanted):
                item["saved"] = saved
                changed += 1
            if changed:
                self._write(squad_id, buffers)
        return changed

    def delete(self, squad_id: str, section_ids: Iterable[str]) -> int:
        """Delete these sections; returns how many there were."""
        wanted, removed = set(section_ids), 0
        with self._lock:
            buffers = self.sections(squad_id)
            for key, held in buffers.items():
                buffers[key] = [item for item in held if item["id"] not in wanted]
                removed += len(held) - len(buffers[key])
            if removed:
                self._write(squad_id, buffers)
        return removed

    def keep_only(self, squad_id: str, ids: Iterable[str]) -> None:
        """Delete the sections of buffers the squad no longer has."""
        kept = set(ids)
        with self._lock:
            buffers = self.sections(squad_id)
            if set(buffers) - kept:
                self._write(squad_id, {key: held for key, held in buffers.items() if key in kept})


buffer_store = BufferStore()
