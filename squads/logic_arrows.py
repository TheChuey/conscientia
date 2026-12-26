"""The rules behind the arrows of a squad's pipeline: what each arrow carries, what the receiver takes,
and whether the handoff works in LeadPattern. Each arrow gets one of three levels:

    ok     the receiver gets what it needs
    check  it runs, but nothing guards the data, so read the result before trusting it
    break  the receiver will not get what it needs
"""

from __future__ import annotations

import os
from typing import Any, Callable

from file_manager.interface_file_manager import file_backend
from squads.logic_squad_folders import FINISH, START

# Data that only points at content. An answer written from these alone is written without reading them.
ADDRESSES = {"url": "web addresses", "pdf_url": "PDF addresses", "document_id": "document names",
             "file_path": "file paths"}
# Steps that act on finished work: with nothing before them they have nothing to act on.
NEEDS_WORK = {"save-file", "build-references", "check-citations"}
STEP_NOTES = {
    "build-references": "It can only list sources that a web or PDF tool returned earlier in the same run.",
    "check-citations": "It checks citations against what the tools returned earlier in the same run, so an "
                       "agent that writes citations has to run before it.",
    "build-topic-plan": "It needs the topic breakdown made by the Topic Explorer's tools earlier in the same run.",
}
READS_TASK = {
    "questionnaire": "It asks the questions the Lead writes in the task.",
    "rag-retriever": "It searches with the text the Lead writes in the task.",
}


def _gives(node: dict[str, Any] | None, node_id: str) -> tuple[str, str]:
    """The kind of data a node sends on, and a sentence about it."""
    if node_id == START:
        return "request", "The user's request, as typed."
    if node and node.get("part"):
        contract = node["output_contract"]
        return contract["kind"], contract["description"]
    if node and node["kind"] == "programmatic":
        return "text", "The step's result as text."
    return "text", "The agent's reply as free text."


def _takes(node: dict[str, Any] | None, node_id: str) -> tuple[str, str]:
    if node_id == FINISH:
        return "text", "The Lead reads the results and writes the final answer."
    if node and node.get("part"):
        contract = node["input_contract"]
        return contract["kind"], contract["description"]
    if node_id in READS_TASK:
        return "task", READS_TASK[node_id]
    return "text", "The latest result as text."


def _rule(source: str, target: str, before: dict[str, Any] | None, after: dict[str, Any] | None,
          gives: str, takes: str) -> tuple[str, str]:
    name = (after or {}).get("name") or target
    sender = "START" if source == START else (before or {}).get("name") or source
    for node_id, node in ((source, before), (target, after)):
        if node_id not in (START, FINISH) and node is None:
            return "break", f"'{node_id}' does not exist in Conscientia."

    if target == FINISH:
        if source == START:
            return "check", "The Lead can answer without any member working, so the answer may come from its memory."
        if gives in ADDRESSES:
            return "check", (f"The Lead only gets {ADDRESSES[gives]}, not what is inside them, so it may make up "
                             "the content. Add a reader before FINISH.")
        return "ok", "The Lead writes the final answer from this result."

    if after.get("part"):
        if target == "command-runner":
            return "break", f"{name} needs a list of commands, and a squad has no way to hand it one."
        if target == "file-finder":
            if source == START:
                return "ok", (f"{name} looks through its folder for file names that contain words "
                              "from the Lead's task.")
            return "check", (f"{name} does not use what {sender} sends. It looks through its folder for "
                             "file names that contain words from the Lead's task.")
        if source == START:
            if takes == "query":
                return "ok", f"{name} searches with the user's request."
            return "break", (f"{name} needs {takes}, but START only has the user's request. Put a part that "
                             f"gives {takes} before it.")
        if not before.get("part"):
            if takes == "query":
                return "check", (f"{name} does not get {sender}'s text. It works from the user's request and the "
                                 "Lead's task.")
            return "break", f"{name} needs {takes}, but {sender} gives plain text, which is not handed to a part."
        if (gives, takes) == ("url", "pdf_url"):
            return "check", (f"{name} opens each web address {sender} gives, but only PDFs can be read. "
                             "An address that is not a PDF gives nothing.")
        if gives != takes and takes != "any":
            return "break", f"{name} needs {takes}, but {sender} gives {gives}. Conscientia stops the task here."
        return "ok", f"{sender} gives {gives}, which is what {name} takes."

    if source == START and target in NEEDS_WORK:
        return "break", f"{name} acts on finished work, and nothing has run yet."
    if source == target == "save-file":
        return "break", "The result is already saved."
    if target in STEP_NOTES:
        return "check", STEP_NOTES[target]
    if target in READS_TASK:
        return "ok", READS_TASK[target]
    if after["kind"] == "programmatic":
        return "ok", f"{name} works on {sender}'s result."
    if source == START:
        return "ok", f"{name} gets the Lead's task and the user's request."
    return "check", (f"{name} reads {sender}'s result as free text. No code checks that its reply sticks to it, "
                     "so look at the facts marked after a test run.")


def _folder(node: Any, *tools: str) -> str:
    """The full path of the folder a box's tools work in. A box without one uses the active root."""
    if node is None:
        return str(file_backend.workspace_root())
    folder = next((path for tool in tools if (path := (node.tool_folders or {}).get(tool))), node.folder)
    return file_backend.check_folder(folder) if folder else str(file_backend.workspace_root())


def folder_problems(nodes: list[Any]) -> dict[str, dict[str, str]]:
    """Why a chosen folder can't be used: member id -> {tool name, or "" for the box: the reason}."""
    problems: dict[str, dict[str, str]] = {}
    for node in nodes:
        for tool, folder in {"": node.folder, **(node.tool_folders or {})}.items():
            if not folder:
                continue
            try:
                file_backend.check_folder(folder)
            except ValueError as exc:
                problems.setdefault(node.agent, {})[tool] = str(exc)
    return problems


def _folder_rule(source: str, target: str, before: dict[str, Any] | None, after: dict[str, Any] | None,
                 folders: dict[str, Any], gives: str) -> tuple[str, str] | None:
    """A file path is relative to a folder, so both ends of its arrow have to use the same one."""
    if target == FINISH or after is None:
        return None
    problem = folder_problems([folders[target]]).get(target) if target in folders else None
    if problem:
        return "break", f"{after.get('name') or target} can't use its folder. {next(iter(problem.values()))}"
    reads = "read_file" in (after.get("tools") or [])
    if gives != "file_path" or not reads or before is None:
        return None
    if source in folders and folder_problems([folders[source]]):
        return None  # reported on the arrow into that box
    found_in = _folder(folders.get(source), "map_files")
    read_from = _folder(folders.get(target), "read_file")
    if os.path.normcase(found_in) == os.path.normcase(read_from):
        return None
    return "break", (f"{before.get('name') or source} finds files in {found_in}, but {after.get('name') or target} "
                     f"reads from {read_from}. Point both to the same folder.")


def _reaches(edges: list[tuple[str, str]], start: str, goal: str) -> bool:
    seen, queue = {start}, [start]
    while queue:
        here = queue.pop()
        if here == goal:
            return True
        for source, target in edges:
            if source == here and target not in seen:
                seen.add(target)
                queue.append(target)
    return False


def check_arrows(edges: list[tuple[str, str]],
                 describe: Callable[[str], dict[str, Any] | None],
                 folders: dict[str, Any]) -> list[dict[str, Any]]:
    """One entry per edge. ``describe`` gives a node by id, None when Conscientia does not have it; ``folders``
    gives the pipeline settings by member id."""
    nodes = {node_id: describe(node_id) for edge in edges for node_id in edge if node_id not in (START, FINISH)}
    result = []
    for source, target in edges:
        before, after = nodes.get(source), nodes.get(target)
        (gives, gives_note), (takes, takes_note) = _gives(before, source), _takes(after, target)
        level, message = _rule(source, target, before, after, gives, takes)
        if level != "break":
            level, message = _folder_rule(source, target, before, after, folders, gives) or (level, message)
        result.append({
            "from": source, "to": target, "level": level, "message": message,
            "gives": {"kind": gives, "description": gives_note},
            "takes": {"kind": takes, "description": takes_note},
            # An arrow that leads back can run again and again, up to the receiver's own call limit.
            "loop": target != FINISH and _reaches(edges, target, source),
        })
    return result
