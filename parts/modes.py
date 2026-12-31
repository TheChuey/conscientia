"""What the lettered options of a part are, by ``mode``, and the result when the part has no ``assemble.py``.

The model does the same thing in every mode: it picks letters, or it skips.

- ``pick``: every passage is an option, and any number of them may fit.
- ``label``: the part's ``labels`` are the options, and one fits. What code found is shown above them.
- ``command``: every command is an option, and one fits. Code runs it and keeps the result only if it passed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .blocks import PreparedOptions, assemble_from_picks
from .schemas_parts import PartDefinition


@dataclass
class Option:
    text: str                  # what the model reads behind the letter
    record: dict[str, Any]     # what code keeps when it is picked
    heading: str = ""          # where the text comes from, shown once above the options that share it


def _passages(opts: PreparedOptions) -> list[str]:
    return [passage for group in opts.groups for passage in group.passages]


def pick_options(d: PartDefinition, opts: PreparedOptions) -> list[Option]:
    found = []
    for group in opts.groups:
        heading = group.title + (f" (page {group.page})" if group.page else "")
        for passage in group.passages:
            found.append(Option(passage, {"group_id": group.id, "text": passage, "url": group.url,
                                          "title": group.title, "page": group.page},
                                "" if group.title and group.title in passage else heading))
    return found


def label_options(d: PartDefinition, opts: PreparedOptions) -> list[Option]:
    return [Option(label, {"label": label}) for label in d.labels]


def command_options(d: PartDefinition, opts: PreparedOptions) -> list[Option]:
    skill = d.skills[0] if d.skills else ""
    return [Option(command, {"command": command, "skill": skill}) for command in _passages(opts)]


def evidence(d: PartDefinition, opts: PreparedOptions) -> str:
    """What code found, when the options themselves do not show it."""
    return "\n".join(f"- {passage}" for passage in _passages(opts)) if d.mode == "label" else ""


def assemble_pick(opts: PreparedOptions, accepted: list[dict[str, Any]], context: Any) -> Any:
    return assemble_from_picks(opts, accepted)


def assemble_label(opts: PreparedOptions, accepted: list[dict[str, Any]], context: Any) -> Any:
    return {"label": accepted[0]["label"]}


def assemble_command(opts: PreparedOptions, accepted: list[dict[str, Any]], context: Any) -> Any:
    """Run the picked command. ``context.tool`` stops the part when it did not pass."""
    picked = accepted[0]
    done = json.loads(context.tool("run_skill", skill=picked["skill"], command=picked["command"], args=""))
    if done.get("status") != "PASS":
        raise ValueError(f"{picked['command']} did not say that it passed")
    return {"command": picked["command"], "result": done.get("result", ""), "status": "PASS"}


MODE_OPTIONS = {"pick": pick_options, "label": label_options, "command": command_options}
MODE_ASSEMBLE = {"pick": assemble_pick, "label": assemble_label, "command": assemble_command}
