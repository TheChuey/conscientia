"""Check the evidence: every passage an agent picked has to exist, and every quote has to be in it word for word.

The quote that goes on is copied from the passage by code, never from the agent's reply.
"""
from __future__ import annotations

import re

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import one_line, plural, render_passages

STEP_ID = "check-evidence"
NAME = "Check the evidence"
KIND = "rewrite"  # the verified quotes take the place of the agent's reply
INPUT_CONTRACT, OUTPUT_CONTRACT = "pick_line", "verified_quote"
ROLE = ("Conscientia step: checks that every passage the agent picked exists and that every quote is in it word for word; "
        "when it fails, send the agent back (it is shown the problems), when it passes, move on")
SUMMARY = ("Conscientia step: checks that every passage the agent picked exists and that every quote is in it word for "
           "word. On a failure the agent is sent back with the problems.")
BRIEF_TITLE = "Passages you can pick from:"
PROBLEMS_TITLE = "Problems the evidence check found in your last picks"
FORMAT = ("Reply with one line for each passage that answers the task: PICK <number> <letter>, for example PICK 2 b. "
          "To use only a part of a passage, add its exact words in double quotes after the letter. When no passage "
          "fits, reply NONE and the reason. Write nothing else.")
LONG_QUOTE = 20  # a shorter quoted piece outside a PICK line is a term, not a quote

_PICK = re.compile(r"^[\s>*`•\-]*(?:\d+[.)]\s*)?PICK\s+(\d+)\s*[-.:]?\s*([a-j](?:\s*(?:,|&|and)\s*[a-j])*)\b(.*)$",
                   re.IGNORECASE)
_NONE = re.compile(r"^[\s>*`•\-]*NONE\b[\s:.,—-]*(.*)$", re.IGNORECASE)
_QUOTED = re.compile(r"[\"“]([^\"“”]+)[\"”]")


def brief(step: StepInput) -> str:
    """For the agent whose arrow leads here: the numbered passages and how to answer."""
    return f"{render_passages(step.passages)}\n\n{FORMAT}" if step.passages else ""


def run(step: StepInput) -> StepOutput:
    if not step.passages:
        raise StepProblem("There are no numbered passages to check against. Run Number the passages before the agent "
                          "that picks.")
    known = {(passage["group_id"], passage["letter"]): passage for passage in step.passages}
    if len(known) != len(step.passages):
        raise StepProblem("Two passages have the same number, so a pick could mean either. Run Number the passages "
                          "before the agent that picks.")
    reply = "\n".join(str(record.get("pick_line") or record.get("text") or "") for record in step.data)
    picks: dict[tuple[str, str, str], dict] = {}
    problems: list[str] = []
    none = ""
    for line in filter(str.strip, reply.splitlines()):
        match = _PICK.match(line)
        if not match:
            nothing = _NONE.match(line)
            none = none or (nothing.group(1).strip("* ") or "no reason given" if nothing else "")
            if not nothing and re.match(r"^\W*(?:\d+[.)]\s*)?PICK\b", line, re.IGNORECASE):
                problems.append(f"'{one_line(line)[:80]}' names no passage. Write it as PICK 2 b.")
            problems += [f"The quote \"{quote[:80]}\" is in none of the passages." for quote in map(one_line, _QUOTED.findall(line))
                         if len(quote) >= LONG_QUOTE and not any(quote in passage["quote"] for passage in step.passages)]
            continue
        number, letters, rest = str(int(match.group(1))), re.findall(r"\b[a-j]\b", match.group(2).lower()), match.group(3)
        quotes = [one_line(quote) for quote in _QUOTED.findall(rest)]
        for letter in letters:
            passage = known.get((number, letter))
            if passage is None:
                problems.append(f"PICK {number} {letter}: there is no such passage.")
                continue
            for quote in quotes or [passage["quote"]]:
                if quote in passage["quote"]:
                    picks.setdefault((number, letter, quote), {**passage, "quote": quote})
                else:
                    problems.append(f"PICK {number} {letter}: \"{quote[:80]}\" is not in that passage word for word.")
    if not picks and not none and not problems:
        problems.append("There is no PICK line. Write one line for each passage, such as PICK 2 b, or NONE and the reason.")
    if problems:
        return StepOutput(False, "The evidence check found problems:\n" + "\n".join(f"- {problem}" for problem in problems),
                          output_contract=OUTPUT_CONTRACT)
    if not picks:
        return StepOutput(True, f"No passage was picked: {none}", output_contract=OUTPUT_CONTRACT)
    records = tuple(picks.values())
    return StepOutput(True, f"Verified {plural(len(records), 'quote')}: each one is in its passage word for word.",
                      render_passages(records), output_contract=OUTPUT_CONTRACT, data=records)
