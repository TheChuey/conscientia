"""Shapes: how a buffer turns what it holds into the kind of data the box after it takes. All of it is plain code, so it
only finds data that is already there:

    addresses  web addresses (or only PDF addresses) picked out of text
    files      names of files that exist in the receiver's folder, picked out of text
    searches   one search for each line an agent wrote
    text       passages, quotes, addresses and lists of problems as readable text with their sources

``shape_of`` says which one two kinds of data need, for the arrows before a run. ``shaped`` does it in a run. The kinds
are the contracts of ``conscientia_steps`` and the parts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from conscientia_steps import interface_conscientia_steps as conscientia_steps

WRITTEN = frozenset({"text", "passages", "verified_quote", "issues"})  # kinds with words to look through
AS_TEXT = frozenset({"passages", "verified_quote", "issues", "url", "urls"})  # kinds that can be written as text
TEXT_LIKE = frozenset({"text", "passage", "passages", "note", "section"})  # what a part can take a section of text as
# Boxes whose data is never picked out of text. A file that is only mentioned must not be archived or deleted, and the
# other two don't use what they are handed.
NOT_SHAPED = frozenset({"archive-delete-file", "file-finder", "command-runner"})
FILE_TYPES = {"parse-pdf-document": (".pdf",), "code-reviewer": (".py",)}  # the only files these boxes can use
MAX_SEARCHES, SEARCH_CHARS = 10, 200
NOTE_CHARS = 200
NAME_WORDS, NAME_CHARS = 10, 200  # a file name with spaces is looked for up to this far before its extension

_ADDRESS = re.compile(r"(?:https?://|(?<![\w@./-])www\.)[^\s<>\"'`\\|{}]+", re.IGNORECASE)
_LINKED = re.compile(r"\[([^\]\n]{1,200})\]\((https?://(?:[^\s()]|\([^\s()]*\))+)(?:\s+\"[^\"\n]*\")?\)", re.IGNORECASE)
_EXTENSION = re.compile(r"\.[A-Za-z0-9]{1,8}(?![\w])")
_BULLET = re.compile(r"^\s*(?:[-*•+]|\d{1,3}[.)])\s+")
_AROUND_NAME = "\"'`“”‘’()[]{}<>*,;:!?"


@dataclass
class Shaped:
    """What a box gets: the ``kind`` of data, the ``records``, how many of the sections (``used`` of ``held``) gave one,
    and the titles of those that gave none."""

    kind: str = ""
    records: list[dict[str, Any]] = field(default_factory=list)
    held: int = 0
    used: int = 0
    empty: list[str] = field(default_factory=list)
    changed: bool = False


def wanted_kinds(box: str, input_kind: str) -> tuple[str, ...]:
    """The kinds of data a step or a part takes, the main one first."""
    return (input_kind, *getattr(conscientia_steps.get(box), "ALSO_TAKES", ()))


def fits(box: str, given: str, wanted: str) -> bool:
    """Whether the box takes this kind as it is."""
    return conscientia_steps.contract_feeds(given, wanted) or (
        given == "text" and wanted in TEXT_LIKE and conscientia_steps.get(box) is None and box not in NOT_SHAPED)


def shape_of(box: str, given: str, wanted: str, from_agent: bool) -> str:
    """The shape that turns ``given`` into ``wanted`` for this box, or ""."""
    if box in NOT_SHAPED:
        return ""
    if wanted in ("url", "urls", "pdf_url") and given in WRITTEN:
        return "addresses"
    if wanted == "file_path" and given in WRITTEN:
        return "files"
    if wanted in ("query", "queries") and given == "text" and from_agent:
        return "searches"  # a document's lines are not searches
    if wanted == "text" and given in AS_TEXT:
        return "text"
    return ""


def shape_for(box: str, given: str, input_kind: str, from_agent: bool) -> str:
    """The first shape that gives the box something it takes, or "" when there is none."""
    return next(filter(None, (shape_of(box, given, wanted, from_agent) for wanted in wanted_kinds(box, input_kind))), "")


# --- Finding data in text ------------------------------------------------------------------------------

def _whole_address(found: str) -> str:
    """An address without the punctuation of the sentence around it. A closing bracket stays when it was opened in the
    address, as in .../Tea_(plant)."""
    while found:
        last = found[-1]
        if last in ".,;:!?*_" or (last in ")]" and found.count(last) > found.count({")": "(", "]": "["}[last])):
            found = found[:-1]
        else:
            break
    return found if "://" in found or not found else f"https://{found}"


def is_pdf_address(url: str) -> bool:
    path = re.sub(r"[?#].*$", "", url).lower()
    return path.endswith(".pdf") or re.search(r"/pdf/", path) is not None


def _address_key(url: str) -> str:
    """The same for addresses that differ only in http(s), www, a # part or a slash at the end."""
    return re.sub(r"^https?://(www\.)?", "", url.split("#")[0], flags=re.IGNORECASE).rstrip("/")


def _note_beside(line: str) -> str:
    """The words on an address's line, such as "free, no login": a note the user or an agent wrote about it."""
    words = _ADDRESS.sub(" ", _LINKED.sub(" ", _BULLET.sub("", line)))
    return " ".join(words.split()).strip(" -–—:|,;()<>[]")[:NOTE_CHARS].strip()


def addresses_in(text: str, pdf_only: bool = False) -> list[dict[str, Any]]:
    """The web addresses in a text, each once, with the words of a Markdown link as the title and the other words on
    its line as the note."""
    titles = {match.group(2): match.group(1).strip() for match in _LINKED.finditer(text)}
    plain = _LINKED.sub(lambda match: f" {match.group(2)} ", text)
    found: dict[str, dict[str, Any]] = {}
    for match in _ADDRESS.finditer(plain):
        url = match.group() if match.group() in titles else _whole_address(match.group())
        host = re.sub(r"^https?://", "", url, flags=re.IGNORECASE).split("/")[0]
        if "." not in host and not host.lower().startswith("localhost") or pdf_only and not is_pdf_address(url):
            continue
        line = plain[plain.rfind("\n", 0, match.start()) + 1:].split("\n", 1)[0]
        note = _note_beside(line)
        found.setdefault(_address_key(url), {"url": url, "pdf_url": url, "title": titles.get(url, ""), **({"note": note} if note else {})})
    return list(found.values())


def _file_in(folder: Path, name: str) -> str:
    """The path of an existing file inside the folder, relative to it, or ""."""
    clean = re.sub(r"^/workspace/", "", name.replace("\\", "/"))
    if not clean or len(clean) > NAME_CHARS * 5:
        return ""
    try:
        path = (folder / clean).resolve()
        return path.relative_to(folder).as_posix() if path.is_file() else ""
    except (OSError, ValueError):  # outside the folder, or not a name a file can have
        return ""


def files_in(text: str, folder: Path, types: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """The files a text names that exist in the folder. A name can have spaces: from each file extension, the longest run
    of words before it that names a file is taken."""
    folder = Path(folder).resolve()
    found: dict[str, None] = {}
    for line in _ADDRESS.sub(" ", text).splitlines():
        start = 0  # behind the last name on this line
        for match in _EXTENSION.finditer(line):
            if types and match.group().lower() not in types:
                continue
            before = line[max(start, match.end() - NAME_CHARS):match.end()]
            starts = [0, *(space.end() for space in re.finditer(r"\s+", before))][-NAME_WORDS:]
            for at in starts:
                path = _file_in(folder, before[at:].lstrip(_AROUND_NAME + " \t"))
                if path:
                    found.setdefault(path)
                    start = match.end()
                    break
    return [{"file_path": path, "title": path} for path in found]


def searches_in(text: str) -> list[dict[str, Any]]:
    """One search for each line. When some lines are list items, only those count: the rest introduces the list. A line
    that is a heading, ends in a colon or is as long as a paragraph is not a search."""
    lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith(("#", "```"))]
    listed = [line for line in lines if _BULLET.match(line)]
    cleaned = (" ".join(_BULLET.sub("", line).split()).strip("\"“”*`") for line in listed or lines)
    kept = [line for line in cleaned if line and not line.endswith(":") and len(line) <= SEARCH_CHARS]
    return [{"query": line, "text": line} for line in dict.fromkeys(kept)]


def written(section: dict[str, Any]) -> list[dict[str, Any]]:
    """A section as readable text: each passage as a quote, and where it comes from."""
    records = section.get("records") or []
    blocks: list[str] = []
    for record in records:
        words = str(record.get("quote") or "").strip()
        source = " ".join(str(part) for part in (
            record.get("title"), f"(page {record['page']})" if record.get("page") else "",
            record.get("url") if str(record.get("url") or "") != str(record.get("title") or "") else "",
            record.get("file_path") if record.get("file_path") != record.get("title") else "") if part)
        if words:
            quoted = "\n".join(f"> {line}".rstrip() for line in words.splitlines())
            blocks.append(quoted + (f"\n\nSource: {source}" if source else ""))
        elif record.get("url"):
            about = str(record.get("description") or "").strip()
            blocks.append(f"- {source or record['url']}" + (f"\n  {about}" if about else ""))
    text = ("\n" if blocks and all(block.startswith("- ") for block in blocks) else "\n\n").join(blocks)
    text = text or str(section.get("text") or "").strip()
    return [{"text": text, "title": section["title"]}] if text else []


# --- In a run ------------------------------------------------------------------------------------------

def _records(section: dict[str, Any]) -> list[dict[str, Any]]:
    return section["records"] if "records" in section else [
        {**section["fields"], "title": section["title"], "text": section["text"]}]


def _found(section: dict[str, Any], shape: str, wanted: str, box: str, folder: Path) -> list[dict[str, Any]]:
    if shape == "text":
        return written(section)
    if shape == "searches":
        return searches_in(section["text"])
    found: list[dict[str, Any]] = []
    for record in _records(section):
        # A passage's own words, not the notes around it. Its source is where it was read, so it is not opened again.
        words = str(record.get("quote") or record.get("text") or section["text"])
        if shape == "addresses":
            found += addresses_in(words, pdf_only=wanted == "pdf_url")
            continue
        types = FILE_TYPES.get(box, ())
        own = _file_in(Path(folder).resolve(), str(record.get("file_path") or ""))  # the file this text was read from
        if own and (not types or own.lower().endswith(types)):
            found.append({"file_path": own, "title": own})
        elif not own:
            found += files_in(words, folder, types)
    return found


def _once(records: Iterable[dict[str, Any]], wanted: str) -> list[dict[str, Any]]:
    """Each address, file or search once."""
    key = {"url": "url", "urls": "url", "pdf_url": "url", "file_path": "file_path", "query": "query", "queries": "query"}.get(wanted)
    if key is None:
        return list(records)
    kept: dict[Any, dict[str, Any]] = {}
    for number, record in enumerate(records):
        value = str(record.get(key) or "")
        kept.setdefault((_address_key(value) if key == "url" else value) or number, record)
    return list(kept.values())


def shaped(sections: list[dict[str, Any]], *, box: str, input_kind: str, folder: Path, agents: Iterable[str] = ()) -> Shaped:
    """What a step or a part gets from the sections, as one kind of data. When it takes several kinds, it gets the one
    that most sections have or can be turned into; sections that already fit count first. A section with ``as_is`` is never
    changed."""
    best, best_score = Shaped(held=len(sections), empty=[item["title"] for item in sections]), (0, 0)
    agents = set(agents)
    for wanted in dict.fromkeys(wanted_kinds(box, input_kind)):
        records: list[dict[str, Any]] = []
        native: list[str] = []
        empty: list[str] = []
        used = 0
        for section in sections:
            shape, given = "", section["kind"]
            if fits(box, given, wanted):
                found = _records(section)
                native.append(given)
            else:
                shape = shape_of(box, given, wanted, section["box"] in agents) if not section.get("as_is") else ""
                found = _found(section, shape, wanted, box, folder) if shape else []
            used += bool(found)
            records += found
            if not found:
                empty.append(section["title"])
        if records and (used, len(native)) > best_score:
            best_score = (used, len(native))
            # Data that already fits keeps its own name, so the box sees what it would see without a buffer.
            kind = native[-1] if used == len(native) and len(set(native)) == 1 else wanted
            changed = used > len(native)
            records = _once(records, wanted) if changed else records
            if wanted in ("query", "queries") and changed:
                records = records[:MAX_SEARCHES]
            best = Shaped(kind, records, len(sections), used, empty, changed)
    return best
