"""Schemas for a Conscientia agent *part*: the fields its ``agent.yaml`` declares, and the typed
result ``run_part`` returns.

A part is one agent built from the frame in ``app_documentation/agent_parts_design/02_agent_parts_v2_what_builds_an_agent.md``:
one objective, code that prepares a closed set of options, a model that picks their letters or skips, a
code check that accepts the reply or names the problem, and code that assembles the deliverable.
A definition without ``objective`` and ``input_contract`` is not a part (see ``logic_parts.is_part``).
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# The closed set of statuses a part run can end with (Conscientia v1 rules: a named exit is a gap, not a crash).
PartStatus = Literal["success", "nothing_found", "error"]

# What the lettered options are (see parts.modes). The model always picks letters or skips.
PartMode = Literal["pick", "label", "command"]


# The groups of the parts lists, in this order. A part may name another one, which then comes after these.
CATEGORIES = ("Web", "Files", "RAG", "Commands")
_CATEGORY_OF_KIND = {"url": "Web", "pdf_url": "Web", "file_path": "Files", "document_id": "RAG"}


class Contract(BaseModel):
    """What one step consumes or produces, so code can refuse a mismatched handoff rather than let a
    model paper over it. ``kind`` is a short tag (``url``, ``pdf_url``, ``passage``, ``query``,
    ``document_id``, ``file_path``, ``text``, ``passages``, ``note``, ``label``, ``section``)."""

    kind: str = Field(..., min_length=1, max_length=40)
    description: str = Field(default="", max_length=300)

    def satisfies(self, needed: "Contract") -> bool:
        """True when a producer of this contract can feed a consumer that needs ``needed``. A web address
        may lead to a PDF, so ``url`` feeds ``pdf_url``; an address that is no PDF finds nothing."""
        return (self.kind == needed.kind or needed.kind in ("", "any")
                or (self.kind, needed.kind) == ("url", "pdf_url"))


class ReliabilityBar(BaseModel):
    """What a part must clear in Agent Diagnostics before a squad may use it."""

    repeats: int = Field(default=5, ge=1, le=20, description="How many times each case is run")
    pass_rate: float = Field(default=1.0, ge=0.0, le=1.0, description="Share of repeats that must pass")
    require_expected_status: bool = Field(
        default=True, description="A case with no expected status stays unassessed and does not count"
    )


class Limits(BaseModel):
    """The balanced limits from the v2 table: small and bounded, one cheap retry."""

    model: str = Field(default="", max_length=120, description="Ollama model; the default when empty")
    max_tool_rounds: int = Field(default=4, ge=0, le=12)
    retries: int = Field(default=1, ge=0, le=3, description="Cheap retries on a correctable check failure")
    timeout_s: int = Field(default=300, ge=1, le=7200)


class CodeStep(BaseModel):
    """One line of pseudocode for a part's ``prepare.py``, and what it does in plain words. Only shown, never run."""

    code: str = Field(..., min_length=1, max_length=120)
    why: str = Field(default="", max_length=200)


class PartDefinition(BaseModel):
    """A parsed ``library/agents/<id>/agent.yaml``. The code modules (``prepare``/``assemble``/``check``)
    are named here and imported by ``load_part``; they are not stored on this model."""

    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=500)
    category: str = Field(default="", max_length=40, description="What the part works on, which groups it in the app: one of "
                          "CATEGORIES or a group of your own; worked out from the contracts when empty")
    code_job: str = Field(default="", max_length=60, description="What code puts in front of the model, in a few words for the app")
    model_choice: str = Field(default="", max_length=60, description="The question the model answers, in a few words for the app")
    code_steps: list[CodeStep] = Field(default_factory=list, max_length=8, description="prepare.py as pseudocode, for the app")
    version: int = Field(default=1, ge=1)
    kind: str = Field(default="agent", max_length=40)
    copied_from: str = Field(default="", max_length=64, description="The part this one is a copy of; only copies can be changed in the app")
    objective: str = Field(..., min_length=1, description="The one-verb job, shown to the model as its prompt")
    mode: PartMode = Field(default="pick", description="What the lettered options are")
    input_contract: Contract
    output_contract: Contract
    labels: list[str] = Field(default_factory=list, max_length=10, description="label mode: the options")
    tools: list[str] = Field(default_factory=list, max_length=8, description="Read-only tools, locked to the input")
    skills: list[str] = Field(default_factory=list, max_length=4, description="Skills whose \"How to choose\" guides the "
                              "model; in command mode the first one is the skill whose commands run")
    limits: Limits = Field(default_factory=Limits)
    reliability_bar: ReliabilityBar = Field(default_factory=ReliabilityBar)
    prepare: str = Field(default="prepare:prepare", description="<module>:<func>, module relative to the part folder")
    assemble: str = Field(default="assemble:assemble", description="<module>:<func>; mode default used when the file is absent")
    check: Optional[str] = Field(default=None, description="<module>:<func> for extra checks; the reply is always checked")

    @property
    def model(self) -> str:
        return self.limits.model

    @property
    def group(self) -> str:
        """The name of the group this part is listed under."""
        named = " ".join(self.category.split())
        if named:
            return next((known for known in CATEGORIES if known.lower() == named.lower()), named)
        kinds = (self.input_contract.kind, self.output_contract.kind)
        return next((_CATEGORY_OF_KIND[kind] for kind in kinds if kind in _CATEGORY_OF_KIND), "Other")

    @property
    def guides(self) -> list[str]:
        """The skills that help the model choose."""
        return self.skills[1:] if self.mode == "command" else self.skills


class PartResultModel(BaseModel):
    """The serialisable shape of a part run's outcome (the runtime object is ``logic_parts.PartResult``)."""

    part_id: str
    status: PartStatus
    deliverable: Any = None
    accepted: list[dict[str, Any]] = Field(default_factory=list)
    problems: list[str] = Field(default_factory=list)
    raw: str = ""
    retries_used: int = 0
