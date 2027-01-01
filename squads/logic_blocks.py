"""Looking inside the building blocks of a squad (parts, steps and tools): the stages each one goes through,
the code behind every stage, and who uses it.

Only a copy of a part and a custom tool can be changed or deleted. The blocks that come with Conscientia stay
as they are, so there is always a working one to go back to, and nothing that is still used can be deleted.
"""

from __future__ import annotations

import ast
import inspect
import re
import shutil
from pathlib import Path
from typing import Any

import yaml

from parts import MODE_ASSEMBLE, interface_parts as part_api
from squads.logic_squad_folders import squad_manager
from squads.logic_squads import squad_architect
from squads.schemas_squads import PipelineDraft, SquadFolderSave
from tools.interface_tools import tool_registry

_LETTERS = "The agent picks {} by letter, or skips with off-topic or unsure. It never writes a fact itself."
MODEL_JOB = {
    "pick": _LETTERS.format("every option that fits"),
    "label": _LETTERS.format("one verdict"),
    "command": _LETTERS.format("one command"),
}
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
_IGNORED = shutil.ignore_patterns("__pycache__")


def _folder(part_id: str) -> Path:
    if not _ID.fullmatch(part_id) or not part_api.is_part(part_id):
        raise FileNotFoundError(f"There is no part '{part_id}'.")
    return part_api.part_folder(part_id)


def _tool_calls(code: str) -> list[str]:
    """The tools a part's code calls, in the order they appear."""
    calls = [node for node in ast.walk(ast.parse(code))
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "tool"
             and node.args and isinstance(node.args[0], ast.Constant)]
    return list(dict.fromkeys(str(call.args[0].value) for call in sorted(calls, key=lambda call: call.lineno)))


def _shared_file(function: Any) -> dict[str, Any]:
    """A function every part of one mode shares. It is shown, but changing it would change all of them."""
    return {"name": "", "path": f"parts/{Path(inspect.getsourcefile(function)).name}",
            "code": inspect.getsource(function), "editable": False}


def _part_stages(part_id: str) -> list[dict[str, Any]]:
    definition, folder = part_api.read_definition(part_id), _folder(part_id)

    def file(name: str) -> dict[str, Any]:
        return {"name": name, "path": f"library/agents/{part_id}/{name}",
                "code": (folder / name).read_text(encoding="utf-8-sig"), "editable": bool(definition.copied_from)}

    def module(ref: str) -> str:
        return f"{ref.partition(':')[0]}.py"

    prepare = file(module(definition.prepare))
    own_check = [file(module(definition.check))] if definition.check else []
    assemble = module(definition.assemble)
    return [
        {"name": "Get the data", "by": "code", "tools": _tool_calls(prepare["code"]), "files": [prepare],
         "does": "Takes the input, calls its tools and makes the list the model may choose from. "
                 "With nothing to choose from, the part stops here."},
        {"name": "Choose", "by": "model", "tools": [], "files": [file("agent.yaml")],
         "does": MODEL_JOB[definition.mode]},
        {"name": "Check the choice", "by": "code", "tools": [],
         "files": [*own_check, _shared_file(part_api.read_choice)],
         "does": f"Refuses a reply that breaks the rules. The model gets {definition.limits.retries} more "
                 f"{'try' if definition.limits.retries == 1 else 'tries'}."},
        {"name": "Build the result", "by": "code", "tools": [],
         "files": [file(assemble) if (folder / assemble).is_file() else _shared_file(MODE_ASSEMBLE[definition.mode])],
         "does": f"Turns the accepted choice into {definition.output_contract.kind.replace('_', ' ')} for the next box."},
    ]


def _names(value: Any) -> set[str]:
    """Every text anywhere in a squad's definition, so an id is found wherever a squad can mention it."""
    if isinstance(value, dict):
        return set().union(*(_names(item) for item in (*value.keys(), *value.values())))
    if isinstance(value, (list, tuple)):
        return set().union(*(_names(item) for item in value))
    return {value} if isinstance(value, str) else set()


def used_by(kind: str, block_id: str) -> list[dict[str, str]]:
    """The squads (saved or draft), parts and agents that use a block."""
    if kind == "tool":
        return [{"kind": "part" if agent.get("part") else "agent", "name": agent["name"]}
                for agent in squad_architect.list_agents() if block_id in agent["tools"]]
    found = []
    for squad in squad_manager.list_squads():
        try:
            saved = squad_manager.read_definition(squad["id"])
        except ValueError:
            saved = None  # list_squads already reports the broken file
        if block_id in _names([saved, squad_manager.read_draft(squad["id"])]):
            found.append({"kind": "squad", "name": squad["name"]})
    return found


def look_inside(kind: str, block_id: str) -> dict[str, Any]:
    """The stages of one block with the code of each, where it lives, and who uses it."""
    if kind == "part":
        definition = part_api.read_definition(_folder(block_id).name)
        about = {"name": definition.name or block_id, "description": definition.description,
                 "stages": _part_stages(block_id), "copied_from": definition.copied_from,
                 "can_copy": True, "can_change": bool(definition.copied_from),
                 "note": "" if definition.copied_from else "This one comes with Conscientia. Make a copy to change it."}
    elif kind == "step":
        code = squad_architect.step_code(block_id)
        step = next((step for step in squad_architect.list_steps() if step["id"] == block_id), None)
        about = {"name": code["name"], "description": step["description"] if step else "", "copied_from": "",
                 "can_copy": False, "can_change": False, "note": code["note"],
                 "stages": [{"name": "Run the code", "by": "code", "tools": [],
                             "does": "A step is code only. No model is asked, so it can't make anything up.",
                             "files": [{"name": "", "editable": False, **file} for file in code["files"]]}]}
    elif kind == "tool":
        tool = tool_registry.get_tool_details(block_id)
        about = {"name": block_id, "description": tool["docstring"], "copied_from": "",
                 "can_copy": False, "can_change": tool["custom"],
                 "note": "" if tool["custom"] else "This one comes with Conscientia, so it can only be read here.",
                 "stages": [{"name": "Run the code", "by": "code", "tools": [],
                             "does": "A tool is one Python function that a part or an agent calls.",
                             "files": [{"name": block_id, "path": tool["path"], "code": tool["source"],
                                        "editable": tool["custom"]}]}]}
    else:
        raise ValueError(f"'{kind}' is not a part, step or tool.")
    return {"kind": kind, "id": block_id, "used_by": used_by(kind, block_id), **about}


def _set_key(text: str, key: str, value: str) -> str:
    """An agent.yaml with one of its own keys changed. Its comments and every other line stay."""
    line = yaml.safe_dump({key: value}, allow_unicode=True, width=10_000).rstrip()
    # the value may go on over indented lines, with empty lines between them
    text, replaced = re.subn(rf"^{key}:.*(?:\n(?:[ \t]*\n)*[ \t]+\S.*)*", lambda _: line, text, count=1, flags=re.MULTILINE)
    return text if replaced else f"{line}\n{text}"


def copy_part(part_id: str, name: str) -> dict[str, str]:
    """Copy a part's whole folder, test cases included, under a new name."""
    source, name = _folder(part_id), " ".join(name.split())
    new_id = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not _ID.fullmatch(new_id):
        raise ValueError("Give the copy a name with letters or numbers, up to 63 characters.")
    target = part_api.part_folder(new_id)
    if target.exists() or squad_architect.describe_agent(new_id) or \
            new_id in {step["id"] for step in squad_architect.list_steps()}:
        raise ValueError(f"The name '{name}' is already used.")
    text = (source / "agent.yaml").read_text(encoding="utf-8-sig")
    for key, value in (("id", new_id), ("name", name), ("copied_from", part_id)):
        text = _set_key(text, key, value)
    shutil.copytree(source, target, ignore=_IGNORED)
    (target / "agent.yaml").write_text(text, encoding="utf-8", newline="\n")
    return {"id": new_id, "name": name}


def _own_part(part_id: str) -> Path:
    folder = _folder(part_id)
    if not part_api.read_definition(part_id).copied_from:
        raise ValueError(f"'{part_id}' comes with Conscientia. Make a copy and change that.")
    return folder


def save_code(kind: str, block_id: str, file: str, code: str) -> dict[str, Any]:
    """Change one file of a copied part, or a custom tool. Code that can't be loaded is refused, and the
    file goes back to what it was."""
    if kind == "tool":
        tool_registry.update_tool(block_id, code)
        return look_inside(kind, block_id)
    if kind != "part":
        raise ValueError("A step can't be changed here.")
    folder = _own_part(block_id)
    if file not in {entry["name"] for stage in _part_stages(block_id) for entry in stage["files"] if entry["editable"]}:
        raise ValueError(f"'{file}' is not a file of this part.")
    path = folder / file
    before = path.read_bytes()
    path.write_text(code, encoding="utf-8", newline="\n")
    # Python trusts compiled code of the same size and second, so an old version could run after a quick change
    shutil.rmtree(folder / "__pycache__", ignore_errors=True)
    try:
        definition = part_api.load_part(block_id).definition
        if definition.id != block_id or not definition.copied_from:
            raise ValueError("Keep the lines 'id' and 'copied_from' as they are.")
        return look_inside(kind, block_id)
    except Exception as exc:  # the part's own code runs while it loads, so any error can come out of it
        path.write_bytes(before)
        shutil.rmtree(folder / "__pycache__", ignore_errors=True)
        raise ValueError(f"Not saved, the part would stop working: {exc}") from exc


def _copy_as(part_id: str, name: str) -> dict[str, str]:
    """A copy under the name the user gave, else under the first free one of "My Web Searcher", "My Web Searcher 2"..."""
    if name.strip():
        return copy_part(part_id, name)
    base = f"My {part_api.read_definition(part_id).name or part_id}"
    for number in range(1, 100):
        try:
            return copy_part(part_id, base if number == 1 else f"{base} {number}")
        except ValueError as exc:
            if "already used" not in str(exc):
                raise
    raise ValueError(f"There are too many copies named '{base}'. Give this one a name.")


def _rename(value: Any, ids: dict[str, str]) -> Any:
    """A pipeline with other ids for some of its boxes, wherever it mentions them."""
    if isinstance(value, dict):
        return {ids.get(key, key): _rename(item, ids) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_rename(item, ids) for item in value]
    return ids.get(value, value) if isinstance(value, str) else value


def _with_copies(draft: SquadFolderSave, pipeline: dict[str, Any], copies: dict[str, dict[str, str]]) -> SquadFolderSave:
    """The squad with each copy in the place of its original: its box, its arrows and where the Lead's prompt names it."""
    ids = {old: copy["id"] for old, copy in copies.items()}
    lead_prompt = draft.lead.prompt or squad_architect.get_agent_prompt(draft.lead.agent_id) or ""
    for member in draft.members:
        if member.agent_id in copies:
            copy = copies[member.agent_id]
            names = {member.agent_id: copy["id"], part_api.read_definition(member.agent_id).name or member.agent_id: copy["name"]}
            found = "|".join(re.escape(name) for name in names)
            lead_prompt = re.sub(rf"(?<![\w-])(?:{found})(?![\w-])", lambda match: names[match.group()], lead_prompt)
    return draft.model_copy(update={
        "lead": draft.lead.model_copy(update={"prompt": lead_prompt}),
        "members": [member.model_copy(update={"agent_id": ids[member.agent_id], "name": copies[member.agent_id]["name"]})
                    if member.agent_id in ids else member for member in draft.members],
        "pipeline": PipelineDraft.model_validate(_rename(pipeline, ids)),
    })


def save_squad(squad_id: str, draft: SquadFolderSave) -> dict[str, Any]:
    """Save a squad. A part's prompt belongs to the part and not to the squad, so a changed one goes into the user's
    own copy of the part, which takes the original's place in this squad. ``copied_parts`` says which ones were made."""
    changed = [member for member in draft.members if member.part_prompt is not None and part_api.is_part(member.agent_id)
               and member.part_prompt.strip() != part_api.read_definition(member.agent_id).objective.strip()]
    if not changed:
        return {**squad_architect.save_folder(squad_id, draft), "copied_parts": {}}
    # everything is checked before a part is copied or changed
    _, pipeline = squad_architect._plan_folder_save(squad_manager.folder(squad_id), draft)
    copies: dict[str, dict[str, str]] = {}
    before: dict[Path, bytes] = {}
    try:
        for member in changed:
            part_id = member.agent_id
            if not part_api.read_definition(part_id).copied_from:
                copies[part_id] = _copy_as(part_id, member.copy_name)
                part_id = copies[part_id]["id"]
            path = _own_part(part_id) / "agent.yaml"
            text = path.read_text(encoding="utf-8-sig")
            if member.agent_id not in copies:
                before[path] = path.read_bytes()
            path.write_text(_set_key(text, "objective", member.part_prompt.strip()), encoding="utf-8", newline="\n")
            part_api.load_part(part_id)
        if copies:
            draft = _with_copies(draft, pipeline, copies)
        saved = squad_architect.save_folder(squad_id, draft)
    except Exception:
        for path, content in before.items():
            path.write_bytes(content)
        for copy in copies.values():
            shutil.rmtree(part_api.part_folder(copy["id"]), ignore_errors=True)
        raise
    return {**saved, "copied_parts": copies}


def delete_block(kind: str, block_id: str) -> dict[str, Any]:
    """Delete a custom tool, or move a copied part to ``library/.trash``, when nothing uses it."""
    if kind == "step":
        raise ValueError("A step can't be deleted.")
    folder = _own_part(block_id) if kind == "part" else None
    users = used_by(kind, block_id)
    if users:
        raise ValueError(f"Still used by {', '.join(user['name'] for user in users)}. Take it out there first.")
    if folder is None:
        tool_registry.remove_tool(block_id)
        return {"deleted": True, "trash": ""}
    return {"deleted": True, "trash": squad_manager.trash_folder(block_id, folder)}
