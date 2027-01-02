"""The rules behind the arrows of a squad's pipeline: what each arrow carries, what the receiver takes,
and whether the handoff works in LeadPattern. Each arrow gets one of three levels:

    ok     the receiver gets what it needs
    check  it runs, but nothing guards the data, so read the result before trusting it
    break  the receiver will not get what it needs
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from conscientia_steps import interface_conscientia_steps as conscientia_steps
from file_manager.interface_file_manager import file_backend
from parts import address_list
from squads.logic_buffer_shapes import NOT_SHAPED, fits, shape_for, wanted_kinds
from squads.logic_squad_folders import FINISH, START

# The "Read a document" step reads only the first N files of its folder; its box can warn before a run when the
# folder holds more (squads/logic_squad_folders.NODE_LIMITS carries the "max_files" range).
READ_DOCUMENT_STEP = "read-document"

# Data that only points at content. An answer written from these alone is written without reading them.
ADDRESSES = {"url": "web addresses", "urls": "web addresses", "pdf_url": "PDF addresses", "document_id": "document names",
             "file_path": "file paths"}
# The kinds of data in plain words, for the messages. The builder shows the same words (builder/src/squads/guide.js).
PLAIN = {"query": "a question", "queries": "search questions", "url": "web addresses", "urls": "web addresses",
         "pdf_url": "a PDF address", "file_path": "file paths", "document_id": "knowledge documents", "text": "text",
         "passages": "exact passages", "pick_line": "picked passages", "verified_quote": "checked quotes",
         "issues": "a list of problems", "label": "pass or fail", "note": "a line for a log"}
READS_TASK = {
    "questionnaire": "It asks the questions the Lead writes in the task.",
    "rag-retriever": "It searches with the text the Lead writes in the task.",
}


def _gives(node: dict[str, Any] | None, node_id: str) -> tuple[str, str]:
    """The kind of data a node sends on, and a sentence about it."""
    if node_id == START:
        return "request", "The user's request, as typed."
    if node and node.get("output_contract"):
        contract = node["output_contract"]
        return contract["kind"], contract["description"]
    if node and node["kind"] == "programmatic":
        return "text", "The step's result as text."
    return "text", "The agent's reply as free text."


def _takes(node: dict[str, Any] | None, node_id: str) -> tuple[str, str]:
    if node_id == FINISH:
        return "text", "The Lead reads the results and writes the final answer."
    if node and node.get("input_contract"):
        contract = node["input_contract"]
        return contract["kind"], contract["description"]
    if node_id in READS_TASK:
        return "task", READS_TASK[node_id]
    return "text", "The latest result as text."


def _plain(kind: str) -> str:
    return PLAIN.get(kind, kind.replace("_", " "))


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
            return "break", (f"{name} needs {_plain(takes)}, but START only has the user's request. Put a part "
                             f"that gives {_plain(takes)} before it" + (", or list them on its own box." if takes == "urls" else "."))
        if not before.get("output_contract") or (takes == "query" and conscientia_steps.get(source)):
            if takes == "query":
                return "check", (f"{name} does not get {sender}'s text. It works from the user's request and the "
                                 "Lead's task.")
            return "break", f"{name} needs {_plain(takes)}, but {sender} gives plain text, which is not handed to a part."
        if takes == "pdf_url" and gives in ("url", "urls"):
            return "check", (f"{name} opens each web address {sender} gives, but only PDFs can be read. "
                             "An address that is not a PDF gives nothing.")
        if not conscientia_steps.contract_feeds(gives, takes):
            return "break", (f"{name} needs {_plain(takes)}, but {sender} gives {_plain(gives)}. "
                             "Conscientia stops the task here.")
        return "ok", f"{sender} gives {_plain(gives)}, which is what {name} takes."

    step = conscientia_steps.get(target)
    if step is not None:
        return _step_rule(step, source, sender, gives, takes)
    if source == START and target == "save-file":
        return "break", f"{name} acts on finished work, and nothing has run yet."
    if source == target == "save-file":
        return "break", "The result is already saved."
    if target in READS_TASK:
        return "ok", READS_TASK[target]
    if after["kind"] == "programmatic":
        return "ok", f"{name} works on {sender}'s result."
    if source == START:
        return "ok", f"{name} gets the Lead's task and the user's request."
    return "check", (f"{name} reads {sender}'s result as free text. No code checks that its reply sticks to it, "
                     "so look at the facts marked after a test run.")


def _step_rule(step: Any, source: str, sender: str, gives: str, takes: str) -> tuple[str, str]:
    """An arrow into a step of the conscientia_steps component."""
    reads_task = getattr(step, "READS_TASK", "")
    if takes == "contract":
        if source == START:
            return "break", f"{step.NAME} compares the box before it with the box after it, and nothing comes before it."
        return "ok", reads_task
    if source == START:
        if reads_task:
            return "ok", reads_task
        reads_request = getattr(step, "READS_REQUEST", "")
        return ("check", reads_request) if reads_request else (
            "break", f"{step.NAME} acts on finished work, and nothing has run yet.")
    if conscientia_steps.step_takes(step, gives):
        return "ok", f"{step.NAME} works on {sender}'s result."
    if reads_task:
        return "check", f"{step.NAME} does not use what {sender} gives. {reads_task}"
    return "break", (f"{step.NAME} needs {_plain(takes)}, but {sender} gives {_plain(gives)}. "
                     "Conscientia stops the task here.")


def _senders(source: str, target: str, edges: list[tuple[str, str]], nodes: dict[str, dict[str, Any] | None],
             seen: frozenset[str] = frozenset()) -> list[str]:
    """The nodes whose data arrives over an arrow. A check or log step hands on the data of the box before it, and
    so does a file step when the receiver does not take the step's own result."""
    step, takes = conscientia_steps.get(source), _takes(nodes.get(target), target)[0]
    after = conscientia_steps.get(target)
    if step is None or step.KIND not in ("check", "output") or takes in ("contract", "task") or target == FINISH:
        return [source]
    if step.KIND == "output" and not hasattr(step, "PASSES_ON") and (conscientia_steps.step_takes(after, step.OUTPUT_CONTRACT) if after
                                  else conscientia_steps.contract_feeds(step.OUTPUT_CONTRACT, takes)):
        return [source]
    before = [node for node, end in edges if end == source and node not in seen and node not in (source, target)]
    found = [sender for node in before for sender in _senders(node, target, edges, nodes, seen | {source})]
    return list(dict.fromkeys(found)) or [source]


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


def folder_file_warnings(nodes: list[Any]) -> dict[str, str]:
    """A caution (not a block) for a "Read a document" box whose folder holds more files than the box will read,
    so the builder can warn as the pipeline is drawn: member id -> the warning. Counts the same readable files
    the step itself reads (conscientia_steps.readable_document_names), so builder and run agree."""
    step = conscientia_steps.get(READ_DOCUMENT_STEP)
    if step is None:
        return {}
    default, cap_max = step.DEFAULT_MAX_FILES, step.CAP_RANGE[1]
    warnings: dict[str, str] = {}
    for node in nodes:
        if getattr(node, "agent", None) != READ_DOCUMENT_STEP or not getattr(node, "folder", None):
            continue
        try:
            resolved = file_backend.check_folder(node.folder)  # a bad folder is reported by folder_problems
        except ValueError:
            continue
        found = len(conscientia_steps.readable_document_names(Path(resolved)))
        cap = getattr(node, "max_files", None) or default
        if found > cap:
            warnings[node.agent] = (f"This folder has {found} files; this box reads the first {cap}. "
                                    f"Raise its file limit (up to {cap_max}) to read more.")
    return warnings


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


def _shape_rule(buffer: dict[str, Any], target: str, sender: str, before: dict[str, Any] | None, after: dict[str, Any] | None,
                gives: str, takes: str) -> tuple[str, str] | None:
    """An arrow on which the buffer turns the data into the kind the receiver takes; None when it doesn't."""
    if buffer.get("shape") == "as_is" or before is None or after is None or not after.get("input_contract"):
        return None
    if any(fits(target, gives, kind) for kind in wanted_kinds(target, takes)):
        return None
    shape = shape_for(target, gives, takes, before["kind"] != "programmatic" and not before.get("part"))
    if not shape:
        return None
    name, held = after.get("name") or target, f"The buffer '{buffer['name']}'"
    step = conscientia_steps.get(target)
    instead = getattr(step, "READS_TASK", "") or ("It then searches with the user's request." if takes == "query" else "")
    otherwise = f"When there are none: {instead}" if instead else "When there are none, the task stops and says so."
    if shape == "text":
        return "ok", f"{name} takes text. {held} writes {_plain(gives)} from {sender} as text, with the sources."
    if shape == "searches":
        return "check", f"{name} takes search questions. {held} uses each line that {sender} writes as one search. {otherwise}"
    if shape == "files":
        return "check", (f"{name} takes file paths. {held} picks out the files that {sender}'s result names or was read from, and "
                         f"passes on those in {name}'s folder. {otherwise}")
    return "check", f"{name} takes {'PDF addresses' if takes == 'pdf_url' else 'web addresses'}. {held} picks them out of {sender}'s result. {otherwise}"


def _buffer_rule(buffer: dict[str, Any], target: str, after: dict[str, Any] | None, gives: str, takes: str,
                 level: str, message: str) -> tuple[str, str]:
    """An arrow that goes through a buffer: the sections of plain text can also go to a part, which free text can't."""
    name, held = (after or {}).get("name") or target, f"the buffer '{buffer['name']}'"
    if level == "break" and after and after.get("part") and gives == "text" and target not in NOT_SHAPED \
            and fits(target, gives, takes):
        return "ok", f"{name} works on one section of {held} at a time."
    if level == "break" or after is None and target != FINISH:
        return level, message
    if target == FINISH:
        return level, f"{message} It also gets what {held} holds, up to {buffer['limit']:,} characters."
    if after.get("part") or after["kind"] == "programmatic":
        return level, f"{message} It gets the sections of {held}."
    how = ("else a list, and it opens the sections it needs" if buffer["give"] == "list" else "else an equal share of each section")
    return level, f"{message} It gets the whole text of {held} up to {buffer['limit']:,} characters, {how}."


def check_arrows(edges: list[tuple[str, str]],
                 describe: Callable[[str], dict[str, Any] | None],
                 folders: dict[str, Any], buffers: list[dict[str, Any]] = ()) -> list[dict[str, Any]]:
    """One entry per edge, also for the ones that go through a buffer. ``describe`` gives a node by id, None when Conscientia does not have it; ``folders``
    gives the pipeline settings by member id."""
    nodes = {node_id: describe(node_id) for edge in edges for node_id in edge if node_id not in (START, FINISH)}
    result = []
    for source, target in edges:
        before, after = nodes.get(source), nodes.get(target)
        (gives, gives_note), (takes, takes_note) = _gives(before, source), _takes(after, target)
        own_list = takes == "urls" and bool(address_list(getattr(folders.get(target), "urls", None)))
        rules = []
        for sender in _senders(source, target, edges, nodes):
            node = nodes.get(sender)
            rule = _rule(sender, target, node, after, _gives(node, sender)[0], takes)
            if own_list and after and rule[0] == "break" and (sender == START or node):
                rule = "ok", f"{after.get('name') or target} works on the addresses listed on its own box."
            rules.append(rule)
        level, message = min(rules, key=lambda rule: ("break", "check", "ok").index(rule[0]))
        if level != "break":
            level, message = _folder_rule(source, target, before, after, folders, gives) or (level, message)
        buffer = next((item for item in buffers if source in item["from"] and target in item["to"]), None)
        shaped = buffer and _shape_rule(buffer, target, (before or {}).get("name") or source, before, after, gives, takes)
        if shaped:
            problem = folder_problems([folders[target]]).get(target) if target in folders else None
            level, message = shaped if not problem else (level, message)
        elif buffer:
            level, message = _buffer_rule(buffer, target, after, gives, takes, level, message)
        result.append({
            "from": source, "to": target, "level": level, "message": message,
            "gives": {"kind": gives, "description": gives_note},
            "takes": {"kind": takes, "description": takes_note},
            # An arrow that leads back can run again and again, up to the receiver's own call limit.
            "loop": target != FINISH and _reaches(edges, target, source),
        })
    return result
