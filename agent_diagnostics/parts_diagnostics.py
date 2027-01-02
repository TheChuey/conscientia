"""Run a Conscientia part's recorded diagnostic cases through ``parts.run_part`` and report whether it clears
its reliability bar.

Each case under ``library/agents/<id>/cases/*.json`` carries a question, the single input, the recorded
tool results, and an ``expected_status``. The part's own ``prepare`` runs against the recorded tool output
(so a case gives the same options a live run would), the model picks, and code checks and assembles — the
same ``run_part`` a squad uses. This is the mechanism the Conscientia docs call "test each part alone", and it
closes lesson 36 (Diagnostics now sees real tool results).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from core_engine.interface_core_engine import serialized_ollama_chat, tool_catalog
from file_manager.interface_file_manager import file_backend
from orchestration.interface_orchestration import micro_host

from parts import (
    CATEGORIES, PartContext, PartTask, PreparedOptions, build_prompt, list_parts_ids, load_part, model_options, read_choice, read_definition,
    rounds, run_part, system_prompt,
)
from parts.logic_parts import AGENTS_ROOT, PartError

STATUSES = ("success", "nothing_found", "error")


def _cases(part_id: str) -> list[dict[str, Any]]:
    folder = AGENTS_ROOT / part_id / "cases"
    if not folder.is_dir():
        return []
    cases = []
    for path in sorted(folder.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict):
            data.setdefault("name", path.stem)
            cases.append(data)
    return cases


def list_parts() -> list[dict[str, Any]]:
    """Every part in ``library/agents/``, with its contracts, bar and case names, in the order the app
    lists them: by category, the parts that find sources before those that read them, then by name."""
    found = []
    for part_id in list_parts_ids():
        try:
            definition = read_definition(part_id)
        except PartError:
            continue
        found.append({
            "id": definition.id,
            "name": definition.name or definition.id,
            "description": definition.description,
            "category": definition.group,
            "code_job": definition.code_job,
            "model_choice": definition.model_choice,
            "version": definition.version,
            "copied_from": definition.copied_from,
            "mode": definition.mode,
            "model": definition.model,
            "input_contract": definition.input_contract.model_dump(),
            "output_contract": definition.output_contract.model_dump(),
            "reliability_bar": definition.reliability_bar.model_dump(),
            "tools": definition.tools,
            "guides": definition.guides,
            "objective": definition.objective.strip(),
            "prompt": system_prompt(definition),
            "cases": [case.get("name") for case in _cases(part_id)],
        })
    return sorted(found, key=_list_order)


def _list_order(part: dict[str, Any]) -> tuple[Any, ...]:
    category, finds = part["category"], part["output_contract"]["kind"] in ("url", "file_path", "document_id")
    known = CATEGORIES.index(category) if category in CATEGORIES else len(CATEGORIES)
    return known, category.lower(), not finds, part["name"].lower()


def _ask(model: str, timeout_s: float):
    def ask(system: str, user: str, schema: dict[str, Any]) -> str:
        response = serialized_ollama_chat(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            format=schema,
            options={"temperature": 0, "num_ctx": 8192},
            timeout=timeout_s,
        )
        message = response.get("message") if isinstance(response, dict) else getattr(response, "message", None)
        content = (message or {}).get("content") if isinstance(message, dict) else getattr(message, "content", "")
        return str(content or "")
    return ask


def _first_question(part, task: PartTask, recorded: dict[str, Any]) -> tuple[str, str, int]:
    """The messages of the first question to the model ("" when there is nothing to choose from), and how many
    options there are in all. ``prepare`` runs on the recorded tool output; no model or tool is called."""
    ctx = PartContext(ask=lambda *_: "", run_tool=lambda name, args: recorded.get(name, ""))
    ctx.max_tool_rounds = part.definition.limits.max_tool_rounds
    opts = part.prepare(task, ctx) or PreparedOptions()
    found = [] if opts.empty else model_options(part.definition, opts)
    return *(build_prompt(part, task, opts, rounds(found)[0]) if found else (system_prompt(part.definition), "")), len(found)


def _preview(part, task: PartTask, recorded: dict[str, Any]) -> dict[str, Any]:
    """The exact system and user messages this case would send to the model: ``prepare`` runs against the
    recorded tool output (so the options are the real closed set), then ``build_prompt`` renders them. No
    model is called — this is "what the part asks the LLM for"."""
    try:
        system, user, count = _first_question(part, task, recorded)
        return {"system": system, "user": user, "options_count": count}
    except Exception as exc:  # prepare can fail on bad input — show it instead of crashing the panel
        return {"error": f"{type(exc).__name__}: {exc}"}


def part_example(part_id: str) -> dict[str, Any]:
    """What code puts in front of the model, on the part's saved "normal" case: the steps as pseudocode, what the
    model reads, made from the stored tool output, and the letters of the stored reply. No model or tool is called."""
    part = load_part(part_id)
    steps = [step.model_dump() for step in part.definition.code_steps]
    case = next((case for case in _cases(part_id) if case["name"] == "normal"), None)
    if case is None:
        return {"steps": steps, "options": "", "reply": ""}
    recorded = {entry["tool"]: entry["output"] for entry in case.get("tool_results", [])}
    task = PartTask(question=str(case.get("question") or ""), input=dict(case.get("input") or {}))
    try:
        _, question, count = _first_question(part, task, recorded)
    except Exception as exc:  # a copy's own code can fail in any way
        raise PartError(f"The part's prepare.py failed on its saved example: {type(exc).__name__}: {exc}") from exc
    choice = read_choice(str(case.get("model_reply") or ""), count)
    return {"steps": steps, "options": question, "reply": ", ".join(choice.letters) or choice.skip}


def run_part_once(part_id: str, question: str = "", input_data: dict[str, Any] | None = None,
                  model: str = "", folder: str = "") -> dict[str, Any]:
    """Run one part a single time, live, on a caller-supplied question and input — the "try it" path for
    testing an agent by hand in the Parts panel. It builds the same locked, allow-listed tool context the
    Lead gives a part: the model only picks, and a web/PDF tool is refused any URL other than the input's.
    Returns the full outcome (status, deliverable, the model's raw reply, problems, and the tool calls)."""
    part = load_part(part_id)
    definition = part.definition
    use_model = model or definition.model or micro_host.default_model
    timeout_s = float(definition.limits.timeout_s)
    allowed = set(definition.tools)
    item = dict(input_data or {})
    locked = {str(value) for key, value in item.items() if key in ("url", "pdf_url") and value}

    def run_tool(name: str, args: dict[str, Any]) -> str:
        if name not in allowed:
            return json.dumps({"error": f"Tool {name} is not allowed for this part."})
        for key in ("url", "urls"):
            value = args.get(key)
            if value and locked and not locked.intersection(
                    {value} if isinstance(value, str) else {str(v) for v in value}):
                return json.dumps({"error": f"This part may only read {sorted(locked)}, not {value}."})
        functions = tool_catalog.get_tools([name])
        if not functions:
            return json.dumps({"error": f"Tool {name} is not available."})
        try:
            return str(functions[0](**{key: value for key, value in args.items()}))
        except Exception as exc:  # a tool failure is evidence, not a crash
            return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

    ctx = PartContext(ask=_ask(use_model, timeout_s), run_tool=run_tool, model=use_model)
    with file_backend.using_folder(folder):
        result = run_part(part, PartTask(question=str(question or ""), input=item), ctx)
    return {
        "part_id": part_id, "model": use_model, "mode": definition.mode,
        "input_contract": definition.input_contract.model_dump(),
        "output_contract": definition.output_contract.model_dump(),
        "status": result.status, "deliverable": result.deliverable,
        "problems": result.problems, "raw": result.raw, "retries_used": result.retries_used,
        "tool_calls": [{"tool": entry["tool"], "args": entry["args"], "error": entry["error"]} for entry in ctx.tool_results],
    }


def run_part_cases(part_id: str, model: str = "", repeats: int | None = None,
                   replay: bool = False) -> dict[str, Any]:
    """Run every case and report pass rates and whether the part meets its bar.

    ``replay=True`` feeds each case its recorded ``model_reply`` (the pre-established example answer)
    instead of calling the model, run once — so you see the case behave exactly as authored, isolating
    prepare/check/assemble from model variability. ``replay=False`` (default) lets the live model answer,
    each case run ``reliability_bar.repeats`` times. A case with no ``expected_status`` stays unassessed.

    Every case result also carries ``sent`` (the system and user messages the part would send the model)
    and ``recorded_reply`` (the example answer), so the panel can show what the part asks the LLM for and
    what it accepts back."""
    part = load_part(part_id)
    definition = part.definition
    bar = definition.reliability_bar
    runs = 1 if replay else (repeats or bar.repeats)
    live_model = model or definition.model or micro_host.default_model
    timeout_s = float(definition.limits.timeout_s)
    live_ask = None if replay else _ask(live_model, timeout_s)
    cases = _cases(part_id)
    if not cases:
        raise PartError(f"Part '{part_id}' has no cases to run.")

    results = []
    assessed_all_pass = True
    any_assessed = False
    for case in cases:
        expected = str(case.get("expected_status") or "")
        recorded = {entry["tool"]: entry["output"] for entry in case.get("tool_results", [])}
        recorded_reply = str(case.get("model_reply") or "")
        task = PartTask(question=str(case.get("question") or ""), input=dict(case.get("input") or {}))
        sent = _preview(part, task, recorded)
        counts = {status: 0 for status in STATUSES}
        passes = 0
        last = None
        started = time.perf_counter()
        runnable = (not replay) or bool(recorded_reply)
        if runnable:
            for _ in range(runs):
                ask = (lambda *_, rr=recorded_reply: rr) if replay else live_ask
                ctx = PartContext(ask=ask, run_tool=lambda name, args, r=recorded: r.get(name, ""))
                result = run_part(part, task, ctx)
                counts[result.status] = counts.get(result.status, 0) + 1
                if expected and result.status == expected:
                    passes += 1
                last = result
        assessed = bool(expected) and runnable
        pass_rate = passes / runs if (runs and runnable) else 0.0
        case_pass = assessed and pass_rate >= bar.pass_rate
        if assessed:
            any_assessed = True
            assessed_all_pass = assessed_all_pass and case_pass
        results.append({
            "name": case.get("name"),
            "expected_status": expected or None,
            "assessed": assessed,
            "runs": runs if runnable else 0,
            "counts": counts,
            "pass_rate": round(pass_rate, 3),
            "passed": case_pass if assessed else None,
            "ms": int((time.perf_counter() - started) * 1000),
            "recorded_reply": recorded_reply,
            "sent": sent,
            "replay": replay,
            "status": last.status if last else None,
            "raw": last.raw if last else "",
            "problems": list(last.problems) if last else (
                [] if runnable else ["This case has no recorded model_reply to replay."]),
            "deliverable": last.deliverable if last else None,
        })
    return {
        "part_id": part_id,
        "model": "recorded reply" if replay else live_model,
        "mode": definition.mode,
        "objective": definition.objective.strip(),
        "replay": replay,
        "reliability_bar": bar.model_dump(),
        "meets_bar": bool(any_assessed and assessed_all_pass),
        "cases": results,
    }
