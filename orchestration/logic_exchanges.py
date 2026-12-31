"""What went over each arrow of a Lead run: the data an agent, part or step was given, the tool calls it
made, what it returned, and which facts in its words appear in none of that data.

The squad designer shows one record per arrow after a run, so a made-up fact can be traced to the place
where it first appeared. Pure functions: LeadPattern collects the data and calls them.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable

from parts import tool_error

TEXT_CAP = 6000
LIST_CAP = 20

_URL = re.compile(r"https?://[^\s<>\"'\])}]+")
_QUOTE = re.compile(r"[\"“]([^\"“”\n]{12,300})[\"”]")
_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])")
_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
          "seventeen eighteen nineteen").split()
_TENS = {word: 20 + index * 10 for index, word in
         enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_WORDS = {**{word: index for index, word in enumerate(_UNITS)}, **_TENS}
_NUMBER_WORD = re.compile(rf"\b(?:({'|'.join(_TENS)})[- ]({'|'.join(_UNITS[1:10])})|({'|'.join(_WORDS)}))\b")
_FILE = re.compile(r"(?<![\w/\\.])[\w\-/\\]+\.[A-Za-z][A-Za-z0-9]{1,4}(?![\w(])")


def _plain(text: str) -> str:
    """Lower case, one space between words, and JSON escapes undone, so the same words always match."""
    text = text.replace("\\n", " ").replace('\\"', '"').replace("\\\\", "\\").replace("\\", "/")
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    return " ".join(text.lower().split())


def _spelled_numbers(text: str) -> str:
    """The numbers under a hundred that ``text`` spells out, as digits: "thirty seconds" backs "30"."""
    return " ".join(str(_WORDS[tens] + _WORDS[unit] if tens else _WORDS[word])
                    for tens, unit, word in _NUMBER_WORD.findall(text))


def unbacked(text: str, evidence: Iterable[str]) -> list[str]:
    """The checkable facts in ``text`` (web addresses, file names, quotes and numbers) that appear nowhere
    in ``evidence``. An empty list does not prove the text right: words that only reword are not checked."""
    known = _plain("\n".join(str(item or "") for item in evidence))
    known = f"{known} {_spelled_numbers(known)}"
    text = str(text or "")
    found: list[str] = []
    rest = text
    for pattern in (_URL, _QUOTE, _FILE):
        for match in pattern.finditer(rest):
            value = (match.group(1) if pattern.groups else match.group(0)).rstrip(".,;:")
            if _plain(value) not in known:
                found.append(value)
        rest = pattern.sub(" ", rest)  # a number inside an address or a quote is not reported again
    for match in _NUMBER.finditer(rest):
        value = _plain(match.group(0)).rstrip(",")
        # One digit is nearly always a count or a list number.
        if len(value) > 1 and not re.search(rf"(?<![\d.]){re.escape(value)}(?![\d]|\.\d)", known):
            found.append(match.group(0))
    return list(dict.fromkeys(found))[:LIST_CAP]


def cap(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= TEXT_CAP else f"{text[:TEXT_CAP]}\n… ({len(text) - TEXT_CAP} more characters)"


def exchange(*, task: dict[str, Any], folder: str, source: str, data_from: str, inputs: list[dict[str, Any]],
             calls: Iterable[Any], replies: list[dict[str, Any]], records: list[dict[str, Any]],
             returned: str, model_text: str, known: Iterable[str]) -> dict[str, Any]:
    """One record: the arrow (``source`` to the task's agent) and everything that passed over it.

    ``known`` is the text the Lead had before it wrote the task; ``model_text`` is the part of the result
    a model chose or wrote ("" for a step, which is plain Python)."""
    calls = list(calls)
    known = list(known)
    given = [task["task"], *known, *(json.dumps(item, ensure_ascii=False, default=str) for item in inputs),
             *(f"{call.args}\n{call.content}" for call in calls)]
    return {
        "task_id": task["id"], "from": source, "to": task["agent"], "data_from": data_from,
        "status": task["status"], "error": task["error"],
        "folder": folder,  # the folder the box was pointed to, '' for the active one
        "task": task["task"], "expected_output": task["expected_output"],
        "inputs": [{key: cap(value) for key, value in item.items()} for item in inputs[:LIST_CAP]],
        "calls": [{"tool": call.tool, "args": cap(call.args), "result": cap(call.content),
                   "error": cap(tool_error(call.content))}  # "" when the tool worked
                  for call in calls[:LIST_CAP]],
        "replies": [{**reply, "raw": cap(reply["raw"])} for reply in replies[:LIST_CAP]],
        "records": [{key: cap(value) for key, value in record.items()} for record in records[:LIST_CAP]],
        "returned": cap(returned),
        "task_unbacked": unbacked(task["task"], known),
        "unbacked": unbacked(model_text, given),
    }
