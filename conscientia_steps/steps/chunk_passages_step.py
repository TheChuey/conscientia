"""Number the passages: text becomes a closed list, 1..10 with passages a..j, that an agent can only pick from.

When there is more text than fits, the passages that share the most words with the request and the task stay.
"""
from __future__ import annotations

import re
from collections import Counter
from math import ceil

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import LETTERS, passage_record, plural, render_passages, split_passages

STEP_ID = "chunk-passages"
NAME = "Number the passages"
KIND = "input"
INPUT_CONTRACT, OUTPUT_CONTRACT = "text", "passages"
ALSO_TAKES = ("passages",)
ROLE = ("Conscientia step: cuts the latest text into a short numbered list of passages (1, 2, 3 with a, b, c) for an agent "
        "to pick from; put the words to look for in the task, because the best matches stay when the text is long")
SUMMARY = ("Conscientia step: cuts text into a numbered list of passages (1 to 10, each with a to j) that an agent "
           "can pick from. When the text is long, the passages closest to the request stay.")
MAX_GROUPS = 10
MAX_CHARS = 12_000  # all passages together, so a small model can read the whole list
_COMMON = frozenset("about also and are because been but can does for from has have how into its more most not our out "
                    "over some such than that the their them then there these they this use was were what when where "
                    "which who why will with would you your find read text passage passages".split())


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"\w{3,}", text.lower()) if word not in _COMMON}


def _sources(step: StepInput) -> list[tuple[dict, list[str]]]:
    """(where it comes from, its passages), with the pages of a PDF apart."""
    found: list[tuple[dict, list[str]]] = []
    for record in step.data:
        source = {key: record.get(key) or "" for key in ("url", "title", "page", "file_path")}
        # A passage is already one piece; text is split.
        pieces = [record["quote"]] if record.get("quote") else split_passages(record.get("text") or "")
        if found and found[-1][0] == source:
            found[-1][1].extend(pieces)
        else:
            found.append((source, pieces))
    return [(source, pieces) for source, pieces in found if pieces]


def run(step: StepInput) -> StepOutput:
    sources = _sources(step)
    if not sources:
        raise StepProblem("There is no text to number yet.")
    wanted = _words(f"{step.request} {step.task}")
    ranked = sorted((-len(wanted & _words(piece)), position, number)
                    for number, (_, pieces) in enumerate(sources) for position, piece in enumerate(pieces))
    kept: Counter[int] = Counter()
    chosen: set[tuple[int, int]] = set()
    chars = 0
    for _, position, number in ranked:
        size = len(sources[number][1][position])
        groups = sum(ceil((count + (other == number)) / len(LETTERS)) for other, count in kept.items()) + (number not in kept)
        if groups > MAX_GROUPS or (chosen and chars + size > MAX_CHARS):
            continue
        kept[number] += 1
        chosen.add((number, position))
        chars += size
    records = []
    group = 0
    for number, (source, pieces) in enumerate(sources):
        stays = [piece for position, piece in enumerate(pieces) if (number, position) in chosen]
        for index, piece in enumerate(stays):
            group += index % len(LETTERS) == 0
            records.append(passage_record(group, LETTERS[index % len(LETTERS)], piece, source))
    left_out = len(ranked) - len(records)
    message = f"Numbered {plural(len(records), 'passage')} in {plural(group, 'group')}."
    if left_out:
        message += f" Left out {plural(left_out, 'passage')} that matched the request less, to keep the list short."
    return StepOutput(True, message, render_passages(records), output_contract=OUTPUT_CONTRACT, data=tuple(records))
