"""Read a file: a file's text, a range of its lines, or only its facts (size, lines, words, rows)."""
from __future__ import annotations

import csv
import re
from datetime import datetime

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import plural, read_text, relative, setting, settings, with_problems

STEP_ID = "read-and-inspect-file"
NAME = "Read a file"
KIND = "input"
INPUT_CONTRACT, OUTPUT_CONTRACT = "file_path", "text"
READS_TASK = "It reads the file the Lead names in the task."
FOLDER_USE = "Reads files from"
ROLE = ("Conscientia step: reads the files the step before it gave, or the one named in the task as 'path: notes.md'; add "
        "'lines: 10-40' for a part of it, or 'show: info' for only its size, line count and row count")
SUMMARY = ("Conscientia step: reads a text file, or only some of its lines, or only its size, line count and row "
           "count, and passes that on.")


def _range(value: str, total: int) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)\s*(?:-|to)\s*(\d+)?|(\d+)", value.strip())
    if not match:
        raise StepProblem(f"'lines: {value}' is not a line range. Write it as lines: 10-40.")
    first = int(match.group(1) or match.group(3))
    last = first if match.group(3) else int(match.group(2) or total)
    if not 1 <= first <= last or first > total:
        raise StepProblem(f"Lines {value} are not in the file, which has {plural(total, 'line')}.")
    return first, min(last, total)


def run(step: StepInput) -> StepOutput:
    named = [{"file_path": path} for path in settings(step, "path")]
    wanted = named or ([record for record in step.data if record.get("file_path")]
                       if step.input_contract == "file_path" else [])
    if not wanted:
        raise StepProblem("There is no file to read. Write 'path: <file>' in the task.")
    records, facts, problems = [], [], []
    for source in wanted:
        try:
            path, text = read_text(step.services, source["file_path"])
            lines = text.splitlines()
            about = f"{relative(step.services, path)}: {plural(len(lines), 'line')}, {plural(len(text.split()), 'word')}, " \
                    f"{plural(path.stat().st_size, 'byte')}"
            if path.suffix.lower() == ".csv":
                about += f", {plural(max(0, sum(1 for row in csv.reader(lines) if row) - 1), 'row')} under the header"
            about += f", changed {datetime.fromtimestamp(path.stat().st_mtime):%Y-%m-%d %H:%M}"
            if setting(step, "lines") and lines:
                first, last = _range(setting(step, "lines"), len(lines))
                text = "\n".join(lines[first - 1:last])
                about += f"; showing lines {first} to {last}"
        except StepProblem as exc:
            problems.append(str(exc))
            continue
        facts.append(about)
        if setting(step, "show").lower() == "info":
            text = about
        records.append({"text": text, "file_path": relative(step.services, path), "url": source.get("url") or "",
                        "title": source.get("title") or path.name})
    if not records:
        return StepOutput(False, with_problems("No file could be read.", problems), output_contract=OUTPUT_CONTRACT)
    return StepOutput(True, with_problems("\n".join(facts), problems), "\n\n".join(record["text"] for record in records),
                      output_contract=OUTPUT_CONTRACT, data=tuple(records))
