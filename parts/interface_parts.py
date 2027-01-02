"""Public API of the parts pillar. Other components import from here, not from the logic module."""

from __future__ import annotations

from .blocks import (
    Choice,
    OptionGroup,
    PreparedOptions,
    assemble_from_picks,
    choice_schema,
    options,
    read_choice,
    split_passages,
)
from .logic_parts import (
    AGENTS_ROOT,
    LoadedPart,
    PartBlocked,
    PartBudgetError,
    PartContext,
    PartError,
    PartResult,
    PartTask,
    build_prompt,
    contracts,
    is_part,
    list_parts_ids,
    guide,
    load_part,
    model_options,
    part_folder,
    read_definition,
    render,
    rounds,
    run_part,
    system_prompt,
    tool_error,
)
from .modes import MODE_ASSEMBLE
from .schemas_parts import CATEGORIES, Contract, Limits, PartDefinition, ReliabilityBar

__all__ = [
    "options", "split_passages", "read_choice", "choice_schema", "assemble_from_picks", "tool_error",
    "PreparedOptions", "OptionGroup", "Choice",
    "run_part", "guide", "load_part", "read_definition", "is_part", "contracts", "part_folder", "list_parts_ids",
    "build_prompt", "system_prompt", "model_options", "rounds", "render", "AGENTS_ROOT", "MODE_ASSEMBLE",
    "PartTask", "PartContext", "PartResult", "LoadedPart", "PartError", "PartBudgetError", "PartBlocked",
    "PartDefinition", "CATEGORIES", "Contract", "Limits", "ReliabilityBar",
]
