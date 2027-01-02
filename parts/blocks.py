"""The shared building blocks of every Conscientia part:

- ``options`` holds the candidates code found, as groups of passages, within a size limit;
- ``split_passages`` cuts a long text into passages;
- ``read_choice`` reads the model's one kind of reply, letters or a skip, or names what is wrong with it;
- ``assemble_from_picks`` builds the result from what was picked, so the model never copies a quote, URL or
  number by hand.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
SKIPS = ("off-topic", "unsure")     # the ways out, so the model never has to force or invent an answer
DEFAULT_MAX_GROUPS = 10
DEFAULT_CAP_CHARS = 12_000
PASSAGE_CHARS = 2_000


@dataclass
class OptionGroup:
    id: str
    title: str = ""
    url: str = ""
    page: str = ""                  # a PDF page, when the group is one PDF page
    passages: list[str] = field(default_factory=list)


@dataclass
class PreparedOptions:
    groups: list[OptionGroup] = field(default_factory=list)
    left_out: int = 0               # passages that did not fit, so a part never hides that it read only a piece
    note: str = ""                  # what the user should know about the options, without making the result an error

    @property
    def empty(self) -> bool:
        return not any(group.passages for group in self.groups)


def options(groups: list[dict[str, Any]], *, max_groups: int = DEFAULT_MAX_GROUPS,
            cap_chars: int = DEFAULT_CAP_CHARS) -> PreparedOptions:
    """The candidates the model may choose from. Code gives them their letters when it asks.

    Each entry in ``groups`` is ``{"id"?, "title"?, "url"?, "page"?, "passages": [str]}``. Groups past
    ``max_groups`` are dropped. Once the text passes ``cap_chars``, the rest is counted in ``left_out``."""
    prepared = PreparedOptions()
    used = 0
    for index, raw in enumerate(groups[:max_groups], start=1):
        group = OptionGroup(id=str(raw.get("id") or index), title=str(raw.get("title") or ""),
                            url=str(raw.get("url") or ""), page=str(raw.get("page") or ""))
        for passage in raw.get("passages") or []:
            text = " ".join(str(passage or "").split())
            if not text:
                continue
            if used + len(text) > cap_chars or prepared.left_out:
                prepared.left_out += 1
                continue
            used += len(text)
            group.passages.append(text)
        if group.passages:
            prepared.groups.append(group)
    return prepared


_ADDRESS = re.compile(r"https?://[^\s<>\"'`|]+", re.IGNORECASE)


def address_list(value: Any) -> list[dict[str, str]]:
    """A list of web addresses as ``{url, title, note}``, each address once. It comes as records from a squad, or as text
    with one address on each line, where the other words on the line are its note."""
    rows: list[dict[str, Any]] = []
    for entry in value if isinstance(value, (list, tuple)) else str(value or "").splitlines():
        if isinstance(entry, dict):
            rows.append(entry)
        elif found := _ADDRESS.search(str(entry)):
            words = re.sub(r"^\s*(?:[-*•]|\d{1,3}[.)])\s+", "", str(entry))
            rows.append({"url": found.group().rstrip(".,;:!?)]"), "note": " ".join(_ADDRESS.sub(" ", words).split()).strip(" -–—:|,;()[]")})
    once: dict[str, dict[str, str]] = {}
    for row in rows:
        url = str(row.get("url") or "").strip()
        if url:
            key = re.sub(r"^https?://(www\.)?", "", url.split("#")[0], flags=re.IGNORECASE).rstrip("/")
            once.setdefault(key, {"url": url, **{name: " ".join(str(row.get(name) or "").split())[:200] for name in ("title", "note")}})
    return list(once.values())


def without_addresses(text: str) -> str:
    """A text without the web addresses in it."""
    return re.sub(r"[ \t]{2,}", " ", _ADDRESS.sub("", str(text or ""))).strip()


def split_passages(text: str, max_chars: int = PASSAGE_CHARS) -> list[str]:
    """The paragraphs of a text. One longer than ``max_chars`` is cut at its line ends, or in a very long line."""
    passages = []
    for paragraph in re.split(r"\n\s*\n", str(text or "")):
        piece = ""
        for line in paragraph.strip().splitlines():
            for start in range(0, len(line), max_chars):
                part = line[start:start + max_chars]
                if piece and len(piece) + len(part) >= max_chars:
                    passages.append(piece)
                    piece = ""
                piece = f"{piece}\n{part}" if piece else part
        if piece.strip():
            passages.append(piece)
    return passages


def choice_schema(count: int, one: bool = False) -> dict[str, Any]:
    """The JSON schema of the reply. Ollama holds the model to it, so it can only write these letters."""
    return {"type": "object", "required": ["pick", "skip"], "properties": {
        "pick": {"type": "array", "items": {"type": "string", "enum": list(LETTERS[:count])},
                 "maxItems": 1 if one else count},
        "skip": {"type": "string", "enum": ["", *SKIPS]}}}


@dataclass
class Choice:
    letters: list[str] = field(default_factory=list)
    skip: str = ""
    problem: str = ""


def read_choice(reply: str, count: int, one: bool = False) -> Choice:
    """The letters the model picked, or why it skipped. ``problem`` says what is wrong with a reply that is
    neither, so the model can try again. A reply with letters and a skip counts as its letters."""
    allowed = list(LETTERS[:count])
    found = re.search(r"\{.*\}", str(reply or ""), re.DOTALL)
    try:
        data = json.loads(found.group(0)) if found else None
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("pick"), list):
        return Choice(problem='Reply with JSON only, such as {"pick": ["A"], "skip": ""}.')
    letters = list(dict.fromkeys(str(letter).strip().upper() for letter in data["pick"]))
    wrong = [letter for letter in letters if letter not in allowed]
    if wrong:
        return Choice(problem=f"There is no option {', '.join(wrong)}. The options are {', '.join(allowed)}.")
    if one and len(letters) > 1:
        return Choice(problem="Pick one option only.")
    if letters:
        return Choice(letters)
    if data.get("skip") in SKIPS:
        return Choice(skip=data["skip"])
    return Choice(problem=f"Pick a letter, or skip with {' or '.join(SKIPS)}.")


def assemble_from_picks(opts: PreparedOptions, accepted: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One record per pick. Every quote, URL, title and page is what code put in the options."""
    return [{"group_id": pick["group_id"], "letter": pick["letter"], "quote": pick["text"], "url": pick["url"],
             "title": pick["title"], "page": pick["page"]} for pick in accepted]
