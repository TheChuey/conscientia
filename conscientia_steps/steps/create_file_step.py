"""Create a file: writes the latest text to a file in the workspace folder, word for word."""
from __future__ import annotations

import json
import re

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import free_path, plural, relative, setting, slug, workspace_path, write_text

STEP_ID = "create-file"
NAME = "Create a file"
KIND = "output"
INPUT_CONTRACT, OUTPUT_CONTRACT = "text", "file_path"
FOLDER_USE = "Creates the file in"
ROLE = ("Conscientia step: writes the latest text to a file, word for word; write 'path: reports/name.md' in the task (a "
        ".json file has to hold valid JSON). An existing file is kept and the new one gets a number, unless the task "
        "also says 'overwrite: yes'")
SUMMARY = ("Conscientia step: writes the latest text, word for word, to the file named in the task. An existing file "
           "is only replaced when the task says so.")


_NAMED = re.compile(r"(?<![\w./\\:-])[\w-][\w./-]*\.(?:txt|md|csv|json|html)\b(?![/\w])", re.IGNORECASE)


def named_file(step: StepInput) -> str:
    """The one text file the task names in a sentence, or else the request: a Lead often forgets to write "path:"."""
    for text in (step.task, step.request):
        names = set(_NAMED.findall(re.sub(r"https?://\S+", " ", text)))
        if names:
            return names.pop() if len(names) == 1 else ""
    return ""


def run(step: StepInput) -> StepOutput:
    text = "\n\n".join(str(record["text"]) for record in step.data if str(record.get("text") or "").strip())
    if not text:
        raise StepProblem("There is no text to write yet.")
    path = workspace_path(step.services, setting(step, "path") or named_file(step) or f"reports/{slug(step.request) or 'report'}.md")
    if path.is_dir():
        raise StepProblem(f"'{relative(step.services, path)}' is a folder. Name a file.")
    if path.suffix.lower() == ".json":
        try:
            text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
        except ValueError as exc:
            raise StepProblem(f"The text is not valid JSON, so '{path.name}' was not written: {exc}") from exc
    text = text.rstrip() + "\n"
    if setting(step, "overwrite").lower() not in ("yes", "true"):
        path = free_path(path)
    write_text(path, text)
    name = relative(step.services, path)
    return StepOutput(True, f"Wrote {plural(len(text), 'character')} to {name}.", output_contract=OUTPUT_CONTRACT,
                      data=({"file_path": name, "title": path.stem},))
