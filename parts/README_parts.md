# Parts (Conscientia)

A **part** is one agent built from a single frame: code prepares a closed set of options, a model picks
letters from them or skips, code checks the reply, and code assembles the deliverable. The design is in
[agent_parts_design/](../app_documentation/agent_parts_design/) (v1 rules, v2 anatomy, v3 agent package + matrix). This pillar is the runtime that
makes a part testable alone, reusable across squads, and free of per-squad prepare/assemble code — the
three costs those docs name.

## One rule

**Code decides anything with one right answer; the model only chooses from options code prepared, and
replies with their letters, which code checks and assembles.** The model never writes a quote, URL, title or
number itself.

## The pieces

| File | What it holds |
| --- | --- |
| `schemas_parts.py` | `PartDefinition` (the fields `agent.yaml` declares), `Contract`, `Limits`, `ReliabilityBar` |
| `blocks.py` | the shared blocks: `options`, `split_passages`, `read_choice`, `assemble_from_picks` |
| `modes.py` | what the options are in each mode (`pick`, `label`, `command`), and the default results |
| `logic_parts.py` | `load_part`, `run_part`, `PartTask`, `PartContext`, `PartResult`, `contracts`, `is_part` |
| `interface_parts.py` | the public API (import from here) |

## The agent package

One part is one folder, `library/agents/<id>/`:

```
agent.yaml       category (the group it is listed under: Web, Files, RAG, Commands or one of your own), code_job and model_choice (the two short lines the squad creator shows), code_steps (prepare.py as pseudocode), objective,
                 mode, input/output contracts, labels, tools, skills, limits, reliability_bar
prepare.py       prepare(task, context) -> PreparedOptions           # find the options
assemble.py      assemble(options, accepted, context) -> deliverable # optional; the mode default is used when absent
check.py         check(accepted, context, options) -> list[str]      # optional extra checks (the letters are always checked)
cases/           recorded diagnostic cases: normal, missing-input, tool-error / misleading-evidence, invalid-reply
README_<id>.md   one job, what it needs, what it returns, the model's one choice, the cases
```

`agent.yaml` is **not** a part unless it declares both `objective` and `input_contract`. `prepare`/`assemble`/`check`
are `"<module>:<func>"` references into the folder; `assemble` is optional (the mode default builds the
deliverable when there is no `assemble.py`). The readme is named `README_<id>.md`, e.g. `README_page-reader.md`.

## run_part

```python
from parts import load_part, run_part, PartTask, PartContext

part = load_part("page-reader")
task = PartTask(question="What is the incubation period?", input={"url": "https://who.int/..."})
context = PartContext(ask=my_model_turn, run_tool=my_tool_dispatch)
result = run_part(part, task, context)   # PartResult(status, deliverable, accepted, problems, ...)
```

- `ask(system, user, schema) -> str` runs the model turn and returns its raw reply. Ollama holds the reply to the schema.
- `run_tool(name, args) -> str` dispatches a tool call — to the live tool in a run, or to recorded
  evidence in Agent Diagnostics. Because the same `prepare` runs both ways, a diagnostic and a live run
  give the same options (this closes lesson 36).

`run_part` never raises. It ends with one of three statuses:

| Status | When |
| --- | --- |
| `success` | the agent picked, and code built the result |
| `nothing_found` | the agent skipped, or a working tool returned nothing to choose from |
| `error` | an input is missing, a tool failed, the reply was refused twice, some code crashed, or a limit was reached |

A failed tool is never "nothing found": `PartContext.tool` stops the part when a tool reports an `error`, and
`task.need("url")` does when an input is missing.

The limits are small: `limits.max_tool_rounds` caps the tool calls, `limits.timeout_s` is the time for the whole
task, and a refused reply gets `limits.retries` more tries.

## The agent's choice

The agent always does the same thing, whatever the part is for. It reads options A, B, C and so on, and replies:

```json
{"pick": ["A", "C"], "skip": ""}          the options that fit
{"pick": [], "skip": "off-topic"}         no option fits
{"pick": [], "skip": "unsure"}            it can't tell
```

`read_choice` refuses any other reply and names the problem, so the agent can try again. The agent sees up to 10
options at a time; with more, it is asked again about the next ones, up to 100. What still does not fit is counted
and reported, never dropped in silence.

`mode` says what the options are:

| Mode | The options | It picks | Then code |
| --- | --- | --- | --- |
| `pick` | the passages, links or files `prepare` found | all that fit | builds one record per pick |
| `label` | the part's `labels`, below what code found | one | returns the label |
| `command` | the commands `prepare` listed | one | runs it, and keeps the result only if it passed |

## Skills that guide a choice

A part can list skills under `skills:`. The `## How to choose` section of `library/skills/<name>.md` is put in the
agent's prompt, for example `skills: [choose-passages]`. Such a skill has `roles: [part]` and needs no scripts. Keep it
to a few lines, and run the part's saved tests against your model after a change. In `command` mode the first skill is
the one whose commands run; the ones after it guide.

## Contracts

Each part declares an `input_contract` and `output_contract` (a `kind` tag such as `url`, `passages`,
`note`). The Lead and the Manager refuse a handoff where a producer's output does not satisfy the next
consumer's input (`parts.contracts(id)`), instead of letting a model paper over the mismatch.
