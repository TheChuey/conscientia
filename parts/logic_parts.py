"""``run_part``: the one runner that drives a Conscientia part the same way for Agent Diagnostics, a squad
and the Manager.

    prepare (code)  ->  the model picks letters or skips  ->  read_choice (code)  ->  assemble (code)

The model only ever returns ``{"pick": ["A"], "skip": ""}``. Code prepares the options, checks the letters
and builds the deliverable, so the model never copies a quote, URL or number by hand.

A part is a self-contained folder, ``library/agents/<id>/``:

    agent.yaml   objective, mode, tools, skills, limits, input/output contracts, bar
    prepare.py   prepare(task, context) -> PreparedOptions
    assemble.py  optional assemble(options, accepted, context) -> deliverable
    check.py     optional check(accepted, context, options) -> list[str] problems
    cases/       diagnostic cases with recorded tool results
"""

from __future__ import annotations

import importlib.util
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

from squad_skills import interface_squad_skills as squad_skills

from .blocks import LETTERS, PreparedOptions, address_list, choice_schema, read_choice
from .modes import MODE_ASSEMBLE, MODE_OPTIONS, Option, evidence
from .schemas_parts import Contract, PartDefinition

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_ROOT = REPO_ROOT / "library" / "agents"
SKILLS_ROOT = REPO_ROOT / "library" / "skills"

ROUND = 10              # the most options the model sees at once
ROUND_CHARS = 8_000     # and the most text in them
MAX_ROUNDS = 10         # how often one task may ask, so a huge input can't run for ever


class PartError(ValueError):
    """A part folder is missing, malformed, or not a part."""


class PartBudgetError(RuntimeError):
    """A part exceeded its small limits (tool-call budget or per-task timeout)."""


class PartBlocked(RuntimeError):
    """The part can't do its job: an input is missing, or a tool failed. That is never "nothing found"."""


def tool_error(output: Any) -> str:
    """Why a tool call failed, or "" when it worked: tools report it as ``error`` in their JSON, and a skill
    command that did not pass as its ``status``."""
    try:
        data = json.loads(output) if isinstance(output, str) else output
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    if data.get("error"):
        return str(data["error"])
    if data.get("status") in ("ERROR", "BLOCKED", "FAIL"):
        return str(data.get("result") or data["status"])
    return ""


def outside_input(item: dict[str, Any], args: dict[str, Any]) -> str:
    """Why a tool may not be called with these addresses, or "": a part only reads the addresses it was given."""
    allowed = {str(item[key]) for key in ("url", "pdf_url") if item.get(key)}
    allowed |= {row["url"] for row in address_list(item.get("urls"))}
    asked = [str(url) for key in ("url", "urls") if args.get(key)
             for url in (args[key] if isinstance(args[key], (list, tuple)) else [args[key]])]
    other = [url for url in asked if url not in allowed]
    return f"This part may only read the addresses it was given, not {other[0]}." if allowed and other else ""


@dataclass
class PartTask:
    """One unit of work for a part: the single question and the single input it is locked to."""

    question: str
    input: dict[str, Any] = field(default_factory=dict)
    item_id: str = ""

    def need(self, *names: str) -> str:
        """The first of these inputs that was given. Without one, the part stops and says which is missing."""
        for name in names:
            value = str(self.input.get(name) or "").strip()
            if value:
                return value
        raise PartBlocked(f"the input '{names[0].replace('_', ' ')}' is missing")


@dataclass
class PartContext:
    """What a part needs at run time, supplied the same way live or from a recorded case.

    ``ask(system, user, schema)`` runs the model turn, held to the JSON schema, and returns its raw text. ``run_tool`` dispatches a tool call (to the live
    tool, or to recorded evidence in Diagnostics) and returns its text output. ``tool_results`` collects
    every call's output so checks can confirm a quote really came from a tool."""

    ask: Callable[[str, str, dict[str, Any]], str]
    run_tool: Callable[[str, dict[str, Any]], str] | None = None
    tool_results: list[dict[str, Any]] = field(default_factory=list)
    model: str = ""
    extras: dict[str, Any] = field(default_factory=dict)
    # Small-limits budget, set by run_part from the part's Limits (0 / 0.0 means "no cap", for ad-hoc use).
    max_tool_rounds: int = 0
    deadline: float = 0.0
    _tool_calls: int = field(default=0, init=False, repr=False)

    def on_time(self, timeout_s: int) -> None:
        if self.deadline and time.monotonic() > self.deadline:
            raise PartBudgetError(f"the task timed out after {timeout_s}s")

    def tool(self, name: str, **args: Any) -> str:
        if self.deadline and time.monotonic() > self.deadline:
            raise PartBudgetError("the task timed out before this tool call")
        if self.max_tool_rounds and self._tool_calls >= self.max_tool_rounds:
            raise PartBudgetError(f"the tool-call budget of {self.max_tool_rounds} was exhausted")
        self._tool_calls += 1
        output = self.run_tool(name, args) if self.run_tool else ""
        failed = tool_error(output)
        self.tool_results.append({"tool": name, "args": args, "output": output, "error": failed})
        if failed:
            raise PartBlocked(f"{name} failed: {failed}")
        return output

    def evidence_text(self) -> str:
        """All tool output seen so far, for a check that a quote appears in this run's evidence."""
        return "\n".join(_plain_text(entry.get("output")) for entry in self.tool_results)


def _plain_text(output: Any) -> str:
    """The words in a tool's output, without the escapes JSON puts around quotation marks and line ends."""
    try:
        found = json.loads(output)
    except (TypeError, ValueError):
        return str(output or "")
    texts, left = [], [found]
    while left:
        value = left.pop()
        if isinstance(value, (dict, list)):
            left.extend(reversed(list(value.values()) if isinstance(value, dict) else value))
        else:
            texts.append(str(value))
    return "\n".join(texts)


@dataclass
class PartResult:
    part_id: str
    status: str                       # "success" | "nothing_found" | "error"
    deliverable: Any = None
    accepted: list[dict[str, Any]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    raw: str = ""
    retries_used: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_id": self.part_id, "status": self.status, "deliverable": self.deliverable,
            "accepted": self.accepted, "problems": self.problems,
            "raw": self.raw, "retries_used": self.retries_used,
        }


@dataclass
class LoadedPart:
    definition: PartDefinition
    folder: Path
    prepare: Callable[[PartTask, PartContext], PreparedOptions]
    assemble: Callable[[PreparedOptions, list[dict[str, Any]], PartContext], Any] | None
    check: Callable[[list[dict[str, Any]], PartContext, PreparedOptions], list[str]] | None

    @property
    def id(self) -> str:
        return self.definition.id


def _import_callable(folder: Path, ref: str, part_id: str) -> Callable[..., Any]:
    """Import ``<module>:<func>`` from a file inside the part folder (our own code; no sys.path change)."""
    module_name, _, func_name = ref.partition(":")
    func_name = func_name or "main"
    path = folder / f"{module_name}.py"
    if not path.is_file():
        raise PartError(f"Part '{part_id}' names '{ref}', but {path.name} is missing.")
    spec = importlib.util.spec_from_file_location(f"parts._loaded.{part_id}.{module_name}", path)
    if spec is None or spec.loader is None:
        raise PartError(f"Part '{part_id}': {path.name} cannot be imported.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    func = getattr(module, func_name, None)
    if not callable(func):
        raise PartError(f"Part '{part_id}': {path.name} has no callable '{func_name}'.")
    return func


def part_folder(part_id: str) -> Path:
    return AGENTS_ROOT / part_id


def list_parts_ids() -> list[str]:
    """Every folder under ``library/agents/`` that is a part (see ``is_part``)."""
    if not AGENTS_ROOT.is_dir():
        return []
    return sorted(child.name for child in AGENTS_ROOT.iterdir() if child.is_dir() and is_part(child.name))


def is_part(part_id: str) -> bool:
    """True when an agent id resolves to a part package (an ``agent.yaml`` with an objective and an input contract)."""
    path = part_folder(part_id) / "agent.yaml"
    if not path.is_file():
        return False
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
    except (OSError, yaml.YAMLError):
        return False
    return isinstance(data, dict) and bool(data.get("objective")) and bool(data.get("input_contract"))


def read_definition(part_id: str) -> PartDefinition:
    path = part_folder(part_id) / "agent.yaml"
    if not path.is_file():
        raise PartError(f"No part '{part_id}' at {path}.")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except yaml.YAMLError as exc:
        raise PartError(f"Part '{part_id}': agent.yaml is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise PartError(f"Part '{part_id}': agent.yaml must be a mapping.")
    data.setdefault("id", part_id)
    if not data.get("objective") or not data.get("input_contract"):
        raise PartError(f"Part '{part_id}' is not a part: it needs both 'objective' and 'input_contract'.")
    try:
        return PartDefinition(**data)
    except Exception as exc:  # pydantic ValidationError and friends
        raise PartError(f"Part '{part_id}': agent.yaml is invalid: {exc}") from exc


def load_part(part_id: str) -> LoadedPart:
    """Read a part's ``agent.yaml`` and import its prepare/assemble/check code.

    ``prepare`` is required. ``assemble`` is optional: when the named module file is absent, the part uses
    the mode default (``modes.MODE_ASSEMBLE[mode]``). ``check`` is an optional *extra* check; the
    letters are always checked in ``run_part``. A skill that can't guide the model is refused here."""
    definition = read_definition(part_id)
    guide(definition)
    folder = part_folder(part_id)
    prepare = _import_callable(folder, definition.prepare, part_id)
    assemble_module = folder / f"{definition.assemble.partition(':')[0]}.py"
    assemble = _import_callable(folder, definition.assemble, part_id) if assemble_module.is_file() else None
    check = _import_callable(folder, definition.check, part_id) if definition.check else None
    return LoadedPart(definition=definition, folder=folder, prepare=prepare, assemble=assemble, check=check)


def contracts(part_id: str) -> tuple[Contract, Contract]:
    """(input_contract, output_contract) for a part, for the Lead/Manager handoff check."""
    definition = read_definition(part_id)
    return definition.input_contract, definition.output_contract


def guide(d: PartDefinition) -> str:
    """The "How to choose" text of the part's skills, which helps the model choose."""
    texts = []
    for name in d.guides:
        path = SKILLS_ROOT / f"{name}.md"
        text = squad_skills.load_skill(path).to_choose if path.is_file() else ""
        if not text:
            raise PartError(f"Part '{d.id}': library/skills/{name}.md needs a \"## How to choose\" section to guide a choice.")
        texts.append(text)
    return "\n".join(texts)


def system_prompt(d: PartDefinition) -> str:
    """The fixed instructions a part's model gets on every turn."""
    letters = "the letters of all options that fit" if d.mode == "pick" else "the letter of the one option that fits"
    how = guide(d)
    return (f"{d.objective.strip()}\n\n" + (f"How to choose:\n{how}\n\n" if how else "")
            + f'Reply with JSON: {{"pick": [{letters}], "skip": ""}}.\n'
              'When no option fits, reply {"pick": [], "skip": "off-topic"}.\n'
              'When you can\'t tell, reply {"pick": [], "skip": "unsure"}.')


def model_options(d: PartDefinition, opts: PreparedOptions) -> list[Option]:
    """Everything the model may choose from, before it is cut into rounds."""
    return MODE_OPTIONS[d.mode](d, opts)


def rounds(found: list[Option]) -> list[list[Option]]:
    """The options in the portions the model sees, each within ``ROUND`` and ``ROUND_CHARS``."""
    cut: list[list[Option]] = []
    size = 0
    for option in found:
        if not cut or len(cut[-1]) == ROUND or size + len(option.text) > ROUND_CHARS:
            cut.append([])
            size = 0
        cut[-1].append(option)
        size += len(option.text)
    return cut


def render(shown: list[Option]) -> str:
    """The lettered list the model reads: A) ..., B) ..., under where each option comes from."""
    lines, heading = [], ""
    for letter, option in zip(LETTERS, shown):
        if option.heading and option.heading != heading:
            lines.append(f"From {option.heading}:")
        heading = option.heading
        lines.append(f"{letter}) {option.text}")
    return "\n".join(lines)


def build_prompt(part: LoadedPart, task: PartTask, opts: PreparedOptions, shown: list[Option],
                 correction: str = "") -> tuple[str, str]:
    """The system and user messages for one model turn. The model only picks; code did and will do the rest."""
    body = [f"Question: {task.question.strip()}"]
    # A list of addresses is not shown: its options are the ones that passed the code's checks.
    given = ", ".join(f"{key}: {value}" for key, value in task.input.items() if key not in ("urls", "requirements") and isinstance(value, str) and 0 < len(value) <= 200)
    if given:
        body.append(f"Input: {given}")
    must = str(task.input.get("requirements") or "").strip()
    if must:
        body.append(f"\nRequirements, and an option fits only when it meets all of them:\n{must}")
    found = evidence(part.definition, opts)
    if found:
        body.append(f"\nWhat code found:\n{found}")
    body.append(f"\nOptions:\n{render(shown)}")
    if correction:
        body.append(f"\nYour last reply was refused: {correction}")
    return system_prompt(part.definition), "\n".join(body)


def _check(part: LoadedPart, accepted: list[dict[str, Any]], context: PartContext, opts: PreparedOptions) -> list[str]:
    return list(part.check(accepted, context, opts) or []) if part.check else []


def _choose(part: LoadedPart, task: PartTask, context: PartContext, opts: PreparedOptions, shown: list[Option],
            result: PartResult) -> tuple[list[dict[str, Any]], str]:
    """One question to the model about up to ``ROUND`` options. A refused reply gets ``limits.retries`` more tries."""
    limits, one = part.definition.limits, part.definition.mode != "pick"
    problems: list[str] = []
    for attempt in range(limits.retries + 1):
        if attempt:
            result.retries_used += 1
        system, user = build_prompt(part, task, opts, shown, " ".join(problems))
        context.on_time(limits.timeout_s)
        reply = str(context.ask(system, user, choice_schema(len(shown), one)) or "")
        result.raw = f"{result.raw}\n{reply}".strip()
        context.on_time(limits.timeout_s)
        choice = read_choice(reply, len(shown), one)
        accepted = [{**shown[LETTERS.index(letter)].record, "letter": letter} for letter in choice.letters]
        problems = [choice.problem] if choice.problem else _check(part, accepted, context, opts)
        if not problems:
            return accepted, choice.skip
    raise PartBlocked(" ".join(problems))


def run_part(part: LoadedPart, task: PartTask, context: PartContext) -> PartResult:
    """Run one part over one task: prepare the options, let the model pick from them, check, assemble. It never
    raises: a missing input, a failed tool, a refused reply, a crash or a limit becomes an ``error`` result, and
    only a model that skipped, or an input with nothing in it, is ``nothing_found``.

    With more options than fit in one question, the model is asked in rounds. ``limits.max_tool_rounds`` caps the
    tool calls, ``limits.timeout_s`` is the time for the whole task and ``limits.retries`` the second tries."""
    limits = part.definition.limits
    context.max_tool_rounds = limits.max_tool_rounds
    context.deadline = time.monotonic() + max(1, limits.timeout_s)
    result = PartResult(part.id, "error")
    doing = "prepare"
    try:
        opts = part.prepare(task, context) or PreparedOptions()
        cut = [] if opts.empty else rounds(model_options(part.definition, opts))
        if part.definition.mode != "pick" and len(cut) > 1:
            raise PartBlocked("there are more options than fit in one question")
        left_out = opts.left_out + sum(len(shown) for shown in cut[MAX_ROUNDS:])
        doing = "the model turn"
        skips = []
        for shown in cut[:MAX_ROUNDS]:
            accepted, skip = _choose(part, task, context, opts, shown, result)
            result.accepted += accepted
            skips += [skip] if skip else []
        if opts.note:
            result.problems.append(opts.note)
        if left_out:
            result.problems.append(f"It was too long: {left_out} passages were not read.")
        if result.accepted:
            doing = "assemble"
            assemble = part.assemble or MODE_ASSEMBLE[part.definition.mode]
            result.deliverable = assemble(opts, result.accepted, context)
            result.status = "success"
        elif not left_out:  # what was not read could hold the answer
            result.deliverable, result.status = [], "nothing_found"
            result.problems.append("There was nothing to choose from." if not cut else
                                   "The agent skipped: " + ("unsure." if "unsure" in skips else "off-topic."))
    except (PartBlocked, PartBudgetError) as exc:
        result.problems.append(str(exc))
    except Exception as exc:  # a part's own code can fail in any way
        result.problems.append(f"{doing} failed: {type(exc).__name__}: {exc}")
    return result
