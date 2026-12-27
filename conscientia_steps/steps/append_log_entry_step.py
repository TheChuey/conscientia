"""Add to a log: one dated line at the end of a log file. What the file already holds stays."""
from __future__ import annotations

from datetime import datetime

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import LOG_FOLDER, one_line, relative, setting, workspace_path

STEP_ID = "append-log-entry"
NAME = "Add to a log"
KIND = "output"
INPUT_CONTRACT, OUTPUT_CONTRACT = "note", "file_path"
PASSES_ON = True  # a log line is no result: the member after it always gets the data from before it
READS_TASK = "It adds the note the Lead writes in the task."
FOLDER_USE = "Keeps the log in"
ROLE = ("Conscientia step: adds the note you write in the task as one dated line at the end of logs/squad_log.txt; "
        "add 'path: logs/other.txt' on its own line for another log file")
SUMMARY = "Conscientia step: adds the Lead's note as one dated line at the end of a log file, and never changes older lines."


def run(step: StepInput) -> StepOutput:
    task = "\n".join(line for line in step.task.splitlines() if not line.strip().lower().startswith("path:"))
    given = " ".join(str(record.get("note") or record.get("text") or "") for record in step.data)
    note = one_line(setting(step, "note") or task or given)
    if not note:
        raise StepProblem("There is no note to add. Write it in the task.")
    path = workspace_path(step.services, setting(step, "path") or f"{LOG_FOLDER}/squad_log.txt")
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {note}\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file() and path.stat().st_size:
            with path.open("rb") as log:
                log.seek(-1, 2)
                line = line if log.read(1) == b"\n" else f"\n{line}"
        with path.open("a", encoding="utf-8", newline="\n") as log:
            log.write(line)
    except OSError as exc:
        raise StepProblem(f"The log could not be written: {exc.strerror or exc}") from exc
    name = relative(step.services, path)
    return StepOutput(True, f"Added to {name}: {line.strip()}", output_contract=OUTPUT_CONTRACT,
                      data=({"file_path": name, "note": note},))
