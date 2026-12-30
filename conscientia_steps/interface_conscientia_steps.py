"""conscientia_steps doorway: the one module other Conscientia components import from this component.

Pipeline steps:
    STEPS, get(id), ids_of_kind(kind), run_step(id, StepInput), source_files(id)
    CONTRACTS, contract_feeds(produced, needed), step_takes(step, produced)   what one member may hand to the next
Tool checks and the micro agent bridge:
    tool_spec(name, doc, params), check_tool_call(spec, args, output, answer, quotes), run_micro_tool(...),
    check_expectations(expect, status, tool, args, answer)   a run against its test condition
Data and policy:
    StepInput, StepOutput, StepServices, ToolResult, ToolSpec, Verdict, BridgeRun, POLICY

The host gives the component what it needs (a model call, a tool call, a tool's docstring and
signature, the run's tool results); the component never calls back into Conscientia.
"""
from __future__ import annotations

import ast
from pathlib import Path
from types import ModuleType
from typing import Any, Iterable

from . import citations, topic_plan_text
from . import logic_conscientia_steps as logic
from .schemas_conscientia_steps import (
    CONTRACTS, POLICY, BridgeRun, StepInput, StepOutput, StepServices, ToolCall, ToolResult, ToolSpec, Verdict,
)
from .steps import (
    append_log_entry_step, archive_delete_file_step, assemble_deliverable_step, check_evidence_step, chunk_passages_step,
    clean_web_page_step, contract_validator_step, create_file_step, execute_search_queries_step, fetch_and_parse_url_step,
    knowledge_index_step, parse_pdf_document_step, read_and_inspect_file_step, read_document_step,
)

PACKAGE_DIR = Path(__file__).resolve().parent
STEPS: dict[str, ModuleType] = {module.STEP_ID: module for module in (
    # Web search and research
    execute_search_queries_step, fetch_and_parse_url_step, clean_web_page_step, parse_pdf_document_step,
    chunk_passages_step,
    # Files and knowledge
    create_file_step, read_and_inspect_file_step, read_document_step, append_log_entry_step, archive_delete_file_step,
    knowledge_index_step,
    # Safeguards and routing
    contract_validator_step, check_evidence_step, assemble_deliverable_step,
)}

__all__ = ["CONTRACTS", "POLICY", "STEPS", "BridgeRun", "StepInput", "StepOutput", "StepServices", "ToolCall", "ToolResult",
           "ToolSpec", "Verdict", "check_claims", "check_expectations", "citable_sources", "citation_problems",
           "check_tool_call", "contract_feeds", "evidence_text", "get", "new_facts", "normalise", "ids_of_kind",
           "parse_topic_plan", "readable_document_names", "run_micro_tool", "run_step", "source_files", "step_takes",
           "tool_spec", "topic_call_text", "topic_source_calls"]

# A TOPIC PLAN text (a run's result, a Manager handoff) read back as data, for the Research Squad.
parse_topic_plan = topic_plan_text.parse
# The exact calls that search one source id for a phrase, and a call's text: the Research Squad builds the
# one-subtopic plan of a plain request (no topic plan) the same way.
topic_source_calls = topic_plan_text.assignments
topic_call_text = topic_plan_text.call_text

contract_feeds = logic.contract_feeds
step_takes = logic.step_takes

# The readable files directly in a folder, by name (binary types left out): the host counts these at design time
# for the "Read a document" box's over-cap warning, so the builder and the step agree on what counts as a file.
readable_document_names = read_document_step.readable_document_names


# --- Pipeline steps -----------------------------------------------------------------------------

def get(step_id: str) -> ModuleType | None:
    """A step by its id (create-file) or its module's name (create_file_step)."""
    name = str(step_id or "")
    return STEPS.get(name.removesuffix("_step").replace("_", "-") if name.endswith("_step") else name)


def ids_of_kind(kind: str) -> tuple[str, ...]:
    return tuple(step_id for step_id, module in STEPS.items() if module.KIND == kind)


def run_step(step_id: str, step_input: StepInput, policy: dict[str, Any] | None = None) -> StepOutput:
    """Run a pipeline step under the error policy (see schemas_conscientia_steps.POLICY)."""
    step = get(step_id)
    if step is None:
        return StepOutput(False, f"There is no Conscientia step '{step_id}'.", error=True)
    return logic.run_step(step, step_input, policy)


def _local_imports(path: Path) -> list[Path]:
    """The package files a module imports with relative imports, in order."""
    found: list[Path] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not (isinstance(node, ast.ImportFrom) and node.level):
            continue
        base = path.parent
        for _ in range(node.level - 1):
            base = base.parent
        names = [node.module] if node.module else [alias.name for alias in node.names]
        for name in names:
            target = base.joinpath(*name.split("."))
            found.append(target.with_suffix(".py") if not target.is_dir() else target / "__init__.py")
    return list(dict.fromkeys(found))


def source_files(step_id: str) -> list[Path]:
    """The step's module first, then every package module it relies on, each once."""
    module = get(step_id)
    if module is None:
        return []
    ordered: list[Path] = []
    pending = [Path(module.__file__).resolve()]
    while pending:
        path = pending.pop(0)
        if path in ordered or not path.is_file() or not path.is_relative_to(PACKAGE_DIR):
            continue
        ordered.append(path)
        pending.extend(_local_imports(path))
    return ordered


# --- Tool checks and the micro agent bridge -----------------------------------------------------

def tool_spec(name: str, doc: str, params: Iterable[tuple[str, bool]]) -> ToolSpec:
    """What a tool promises, from its docstring and its (parameter, required) pairs."""
    return logic.spec_from(name, doc, params)


def check_tool_call(spec: ToolSpec, args: dict[str, Any], output: str, answer: str = "",
                    quotes: list[str] | None = None) -> Verdict:
    """All three checks on one tool call that already ran; the first failing check's problems."""
    for verdict in (logic.check_input(spec, args, spec.name), logic.check_output(spec, output)):
        if not verdict.ok:
            return verdict
    if answer or quotes:
        return logic.check_claims(answer, quotes or [], output)
    return Verdict()


run_micro_tool = logic.run_micro_tool
check_expectations = logic.check_expectations
check_claims = logic.check_claims          # quotes, links and numbers against evidence text
check_input = logic.check_input
check_output = logic.check_output
new_facts = logic.new_facts                # links and numbers a text adds that its sources lack
normalise = logic.normalise                # case, accents, quotes and spacing folded, for comparing
evidence_text = logic.evidence_text        # a tool output as plain text (JSON values joined)


def citation_problems(text: str, tool_results: Iterable[ToolResult]) -> tuple[list[str], int]:
    """Check a text's references and in-text citations: (problems, references checked), against the tool
    results (squad notepad reads left out)."""
    return citations.citation_problems(text, citations.run_evidence(tool_results))


def citable_sources(tool_results: Iterable[ToolResult]) -> list[dict[str, str]]:
    """The sources the tools returned (factual_lookup and scrape_urls), each with the exact in-text
    citation to use and its APA 7 reference."""
    return [{"citation": source.citation, "reference": citations.reference(source), "title": source.title,
             "url": getattr(source, "url", "")} for source in citations.collect_sources(tuple(tool_results))]
