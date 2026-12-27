"""Clean up files: moves files to the archive folder, or deletes scratch files.

Only files in the scratch folder can be deleted. Anything else can only be moved, so it can be moved back.
"""
from __future__ import annotations

import shutil
from datetime import date

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import (
    ARCHIVE_FOLDER, SCRATCH_FOLDER, free_path, relative, scratch_folder, setting, settings, with_problems, workspace_path,
)

STEP_ID = "archive-delete-file"
NAME = "Clean up files"
KIND = "output"
INPUT_CONTRACT, OUTPUT_CONTRACT = "file_path", "label"
READS_TASK = "It cleans up the files the Lead names in the task."
FOLDER_USE = "Cleans up files in"
ROLE = ("Conscientia step: moves files to the archive folder; write 'files: scratch' in the task for every scratch file of "
        "this run, or 'path: <file>' for one file. Add 'action: delete' to delete instead, which only works for scratch "
        "files")
SUMMARY = ("Conscientia step: moves files to the archive folder, or deletes them when they are scratch files. Other "
           "files can't be deleted.")


def run(step: StepInput) -> StepOutput:
    action = setting(step, "action", "archive").lower()
    if action not in ("archive", "delete"):
        raise StepProblem(f"'action: {action}' is not known. Use archive or delete.")
    names = settings(step, "path")
    if setting(step, "files").lower() == "scratch":
        folder = workspace_path(step.services, scratch_folder(step.services))
        names += [relative(step.services, path) for path in sorted(folder.rglob("*")) if path.is_file()]
        if not names:
            return StepOutput(True, "This run has no scratch files.", output_contract=OUTPUT_CONTRACT,
                              data=({"label": "NOTHING TO DO"},))
    elif not names and step.input_contract == "file_path":
        names = [record["file_path"] for record in step.data if record.get("file_path")]
    if not names:
        raise StepProblem("There is no file to clean up. Write 'files: scratch' or 'path: <file>' in the task.")
    scratch = workspace_path(step.services, SCRATCH_FOLDER)
    done, problems = [], []
    for name in dict.fromkeys(names):
        try:
            path = workspace_path(step.services, name)
            if not path.is_file():
                raise StepProblem("there is no such file")
            if action == "archive":
                target = free_path(workspace_path(
                    step.services, f"{ARCHIVE_FOLDER}/{date.today().isoformat()}/{relative(step.services, path)}"))
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(path, target)
                done.append(f"{name} -> {relative(step.services, target)}")
            elif path.is_relative_to(scratch):
                path.unlink()
                done.append(f"{name} deleted")
            else:
                raise StepProblem("only scratch files can be deleted; archive it instead")
        except (StepProblem, OSError) as exc:
            problems.append(f"{name}: {exc}")
    label = "FAILED" if problems else "ARCHIVED" if action == "archive" else "DELETED"
    message = with_problems("\n".join([f"{label}: {len(done)} of {len(done) + len(problems)} files.", *done]), problems)
    return StepOutput(not problems, message, output_contract=OUTPUT_CONTRACT, data=({"label": label},))
