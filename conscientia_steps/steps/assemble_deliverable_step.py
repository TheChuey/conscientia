"""Build the report: the quotes that passed the evidence check, each with its source, put together by code."""
from __future__ import annotations

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import one_line, plural, setting

STEP_ID = "assemble-deliverable"
NAME = "Build the report"
KIND = "rewrite"
INPUT_CONTRACT, OUTPUT_CONTRACT = "verified_quote", "text"
ROLE = ("Conscientia step: builds the report from the quotes that passed the evidence check, with numbered sources; write "
        "'title: ...' in the task to give it a title")
SUMMARY = ("Conscientia step: builds the report from the quotes that passed the evidence check, each with its source "
           "number, page and address. No model writes any of it.")


def run(step: StepInput) -> StepOutput:
    quotes = [record for record in step.data if record.get("quote")]
    if not quotes:
        raise StepProblem("There are no verified quotes to build the report from.")
    sources: dict[str, dict] = {}
    for record in quotes:
        where = record.get("url") or record.get("file_path") or record.get("title") or "Unnamed source"
        source = sources.setdefault(where, {"number": len(sources) + 1, "title": record.get("title") or where, "quotes": []})
        page = f", p. {record['page']}" if record.get("page") else ""
        source["quotes"].append(f"> {one_line(record['quote'])} [{source['number']}{page}]")
    lines = [f"# {setting(step, 'title') or one_line(step.request) or 'Report'}"]
    for source in sources.values():
        lines += [f"## {source['title']}", *source["quotes"]]
    lines.append("## Sources")
    lines.append("\n".join(f"{source['number']}. {source['title']}" + (f". {where}" if where != source["title"] else "")
                           for where, source in sources.items()))
    text = "\n\n".join(lines)
    return StepOutput(True, f"Built the report from {plural(len(quotes), 'quote')} and {plural(len(sources), 'source')}.", text,
                      output_contract=OUTPUT_CONTRACT, data=({"text": text, "title": lines[0][2:]},))
