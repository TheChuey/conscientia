"""The contract between Conscientia and this component: the data each side gives the other, and the
error policy.

This module and every module in the package use only the Python standard library and import
nothing from Conscientia, so the package can be copied out together with the agents that use it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, NamedTuple

# --- The error policy, in one place -------------------------------------------------------------
# attempts:      how many tries a micro agent (or a Python step that raised) gets in all.
# on_exhausted:  the status once every attempt has failed: "error" (stop and report) or "fail"
#                (let the squad's own loop send the work back).
# Later, a micro agent or a Python script will carry its own policy in its configuration; until
# then everything reads this one.
POLICY: dict[str, Any] = {"attempts": 2, "on_exhausted": "error"}

PASS, FAIL, ERROR = "pass", "fail", "error"


# --- Contracts: what one member of a squad hands to the next ---------------------------------------

# Every kind of data a step (and a part, see parts.schemas_parts.Contract) can take or return.
CONTRACTS: dict[str, str] = {
    "queries": "search strings, one on each line",
    "query": "one search string",
    "urls": "web addresses",
    "url": "one web address",
    "pdf_url": "the address of a PDF",
    "file_path": "paths of files in the workspace folder",
    "text": "plain text",
    "passages": "numbered passages with their source",
    "pick_line": "PICK lines that name passages, such as PICK 2 b",
    "verified_quote": "quotes that Python found word for word in the passages",
    "note": "a line for a log",
    "document_id": "documents in the knowledge base",
    "contract": "what the member before a box gives and what the member after it takes",
    "label": "a short result, such as PASS",
}
# What a member that needs the second kind can also be given: one address or a list of them, and the plain text
# an agent writes for a step that reads lines out of it.
CONTRACT_FEEDS = frozenset({
    ("url", "urls"), ("urls", "url"), ("url", "pdf_url"), ("urls", "pdf_url"),
    ("query", "queries"), ("queries", "query"),
    ("text", "queries"), ("text", "pick_line"), ("text", "note"),
})


class StepProblem(ValueError):
    """Raised by a step for a problem with its input that another attempt cannot fix: the step then fails
    with this text, and is not run again."""


# --- Pipeline steps -------------------------------------------------------------------------------

@dataclass(frozen=True)
class StepServices:
    """What a step can use of the host. The package itself has only the standard library, so web access, PDF
    reading and the knowledge base come from the host; a step says so and fails when one is missing."""

    workspace: str = ""   # the full path of the folder files are read from and written to
    run_id: str = ""      # names the run's own scratch folder
    search: Callable[[str], list[dict[str, Any]]] | None = None        # query -> [{url, title}], best first
    fetch: Callable[[str], tuple[str, str, Any]] | None = None         # url -> (final url, "html" | "pdf", text or bytes)
    article: Callable[[str, str], tuple[str, str, dict[str, str]]] | None = None  # (HTML, url) -> (title, the main
    # content as Markdown, {"site"} when the page names it)
    pdf_pages: Callable[[bytes], tuple[str, list[str]]] | None = None  # a PDF's bytes -> (title, the text of each page)
    index: Callable[[str, str], str] | None = None                     # (title, text) -> the document's id
    read_document: Callable[[str], str] | None = None                  # workspace path -> one formatted file block (full text + metadata)


class ToolResult(NamedTuple):
    """One tool call's raw result, recorded by the host while the squad ran."""

    tool: str      # the tool's name, for example factual_lookup
    content: str   # exactly what the tool returned (usually JSON text)
    args: str = ""   # the arguments it was called with, as JSON ("" when not recorded)
    agent: str = ""  # the agent that called it ("" when not recorded)


@dataclass(frozen=True)
class StepInput:
    """Everything a step may look at. The host builds it from the squad run."""

    task: str = ""          # the Lead's task text for this step
    request: str = ""       # the user's request (the run's objective)
    work_text: str = ""     # the latest agent result the step acts on ("" when there is none)
    work_label: str = ""    # how messages name that result, for example "T4 (review_writer)"
    tool_results: tuple[ToolResult, ...] = ()  # every tool result recorded in this run, oldest first
    input_contract: str = ""  # what ``data`` holds: one of CONTRACTS. A step refuses a kind it does not take
    data: tuple[dict[str, Any], ...] = ()      # the records of the member before it, for example {"url", "title"}
    passages: tuple[dict[str, Any], ...] = ()  # the numbered passages an agent last picked from
    max_files: int = 0      # this box's file limit, from its pipeline node (0: the step's own default)
    services: StepServices = field(default_factory=StepServices)


@dataclass(frozen=True)
class StepOutput:
    """What a step returns to the host."""

    ok: bool                 # False fails the task, so the Lead can send the agent back
    message: str             # what the Lead (and an agent sent back) reads
    text: str | None = None  # a new version of the work: later steps act on it and Save to file saves it
    error: bool = False      # True: the step itself broke (after every attempt), not the work
    output_contract: str = ""  # what ``data`` holds: one of CONTRACTS
    data: tuple[dict[str, Any], ...] = ()  # the records handed to the next member
    halt: bool = False       # True: the squad itself is wired wrong, so the run stops here

    @property
    def status(self) -> str:
        return "PASS" if self.ok else "FAIL"


# --- Tools: what a tool's docstring promises ------------------------------------------------------

@dataclass(frozen=True)
class Field:
    """One key of a documented JSON shape."""

    optional: bool = False                 # written "key?" in the docstring
    items: "dict[str, Field] | None" = None  # for "key: [{...}]": the shape of each list item
    is_list: bool = False                  # "key: [...]"


@dataclass(frozen=True)
class ToolSpec:
    """What a tool's signature and docstring promise: built by logic_conscientia_steps.spec_from()."""

    name: str
    summary: str = ""                                       # the docstring's first line
    params: dict[str, dict[str, Any]] = field(default_factory=dict)  # name -> {"required": bool, "choices": [..]}
    returns: dict[str, Field] | None = None                 # from "Returns JSON: {...}"; None when not documented


@dataclass(frozen=True)
class ToolCall:
    tool: str
    args: dict[str, Any]
    output: str = ""
    error: str = ""          # set when the tool raised


@dataclass
class Verdict:
    """The result of a check, or of a whole micro agent run."""

    status: str = PASS                                  # pass | fail | error
    problems: list[str] = field(default_factory=list)
    attempts: int = 1

    @property
    def ok(self) -> bool:
        return self.status == PASS


# --- The micro agent bridge -----------------------------------------------------------------------

# ask(messages, json_schema) -> the model's JSON reply, parsed. Raise ValueError for a reply that is
# not valid JSON. The host chooses the model.
Ask = Callable[[list[dict[str, str]], dict[str, Any]], dict[str, Any]]
# call_tool(name, args) -> the tool's output text. Raise for a failed call.
CallTool = Callable[[str, dict[str, Any]], str]


@dataclass
class BridgeRun:
    """Everything one micro agent run did, for the host, the builder and tests."""

    verdict: Verdict
    answer: str = ""
    quotes: list[str] = field(default_factory=list)
    call: ToolCall | None = None
    trace: list[dict[str, Any]] = field(default_factory=list)  # every message, call and check, in order
