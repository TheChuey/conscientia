# Conscientia agent parts and the agent matrix

This is the authoritative reference for Conscientia **parts**: the one-job agents the app is built from, the
single runner that drives them, the contracts that let them chain, and the full agent matrix. It replaces
the older "one big agent per squad" shape with many small, self-contained, testable parts.

The design record is in [`agent_parts_design/`](agent_parts_design/) (v1 rules, v2 anatomy, v3 agent package + matrix) and the
runtime lives in [`parts/`](../parts/README_parts.md). This document is what to read first.

> **Current inventory (pruned):** the shipped set is the **10 tool/skill-using parts** listed in the
> per-agent summary below. The 8 tool-less "thinking" parts (the Judge, Query-writer and Prose-writer
> cells) were removed so every part is an agent that works a tool behind a good prompt. The matrix still
> shows those cells (marked ➖) as design slots that can be re-added later.

## The one rule

**Code decides anything with one right answer; the model only chooses from a closed set of options code
prepared, and replies with a fixed line code checks and assembles.** The model never writes a quote, URL,
title, number or label by hand. A job that needs two verbs is two parts, not one.

## The runner: `run_part`

Every part — in Agent Diagnostics, in a squad, and under the Manager — runs through one function,
`parts.run_part(part, task, context)`:

```
prepare (code)  ->  the agent picks letters or skips  ->  check (code)  ->  assemble (code)
```

- **prepare** fetches the one input and builds the closed set of options.
- **the agent** picks options A, B, C by letter, or skips with `off-topic` or `unsure`. It sees up to 10 at a time.
- **check** accepts the letters or names the problem. One cheap retry.
- **assemble** builds the deliverable from the picked options only.

`run_part` ends in one of three statuses: `success`, `nothing_found` (the agent skipped, or there was nothing to
choose from), or `error` (a missing input, a failed tool, a refused reply, a crash or a limit).

### Small limits (enforced)

Each part declares `limits` and `run_part` enforces them: `max_tool_rounds` caps the tool calls a part may
make (through `PartContext.tool`), `timeout_s` is a per-task deadline checked between steps, and `retries`
is the single cheap retry. A slip costs one retry, never a long correction loop.

## The three modes

The agent always does the same thing. `agent.yaml`'s `mode` only says what the options are: `pick` (what `prepare`
found, any number fits), `label` (a fixed set of verdicts, one fits) or `command` (commands, one fits, code runs it).
See [README_parts.md](../parts/README_parts.md).

Ollama holds the reply to a JSON schema with only the given letters, and code checks them again. There is nothing to
tune: the agent can't write a quote, URL, number, label or command itself.

**Fixing a failing diagnostic case (the drift rule).** Invented evidence or a skipped tool call means the
agent is *too autonomous* — move that work into code or tighten the evidence layer. A correct-but-unusual
answer that fails means the options are unclear: make them better or smaller, or add a skill that guides the choice.
Never fix a case by writing a longer prompt, and never widen a knob to accept invented evidence.

## The agent package

One agent is one folder, `library/agents/<id>/`:

```
agent.yaml                 id, name, mode, objective, input/output contracts, labels, tools,
                           skills, limits, reliability_bar
prepare.py                 prepare(task, context) -> PreparedOptions         # builds the options
assemble.py                assemble(options, accepted, context) -> deliverable # optional; mode default otherwise
check.py                   check(accepted, context, options) -> list[str]     # optional extra checks
cases/                     normal, missing-input, tool-error / misleading-evidence, invalid-reply (each a
                           recorded case with an `expected_status` and a stub `model_reply`)
README_<id>.md             one job, input, output, tools, the model's one choice, and the cases
```

The readme is named **`README_<id>.md`** (e.g. `README_page-reader.md`), matching the repo's
`README_<component>.md` convention. `agent.yaml` is a part only if it declares both `objective` and
`input_contract`.
`assemble.py` is optional: when the file is absent the part uses the mode default.

## Contracts

Each part declares an `input_contract` and an `output_contract`, each a `kind` tag from a small shared
vocabulary: `query, url, pdf_url, document_id, file_path, passages, note, section, label, issues, text`.
A squad's members are listed in chain order, and code refuses a squad where one member's output contract
does not satisfy the next member's input — instead of letting a model paper over the mismatch.

## The agent matrix

Jobs × targets. Each filled cell is one small agent; problems are solved by chaining cells, not by growing
an agent. Status: ✅ shipped, ➖ pruned (was tool-less; removed so the inventory is tool-using parts
only), ⬜ deferred.

| Job ↓ / Works on → | Web | PDF | Knowledge base | Local files | Text only |
| --- | --- | --- | --- | --- | --- |
| **Find** (locations) | ✅ web-searcher, ✅ link-collector | | ✅ knowledge-searcher | ✅ file-finder | |
| **Read** (passages) | ✅ page-reader | ✅ pdf-reader | ✅ knowledge-doc-reader | ✅ file-reader | |
| **Judge** (a label) | ➖ source-rater | | | | ➖ relevance-judge, ➖ claim-checker, ➖ labeler |
| **Write** (new text) | | | | | ➖ query-writer, ➖ question-splitter, ➖ note-writer, ➖ section-writer |
| **Build** (change) | | | ⬜ knowledge-indexer | ⬜ file-writer, ✅ command-runner | |
| **Check code** (issues) | | | | ✅ code-reviewer | |

### Per-agent summary (the 10 shipped parts)

| Agent (id) | Mode | Input → Output | Tools | The model's one choice |
| --- | --- | --- | --- | --- |
| `web-searcher` | pick | query → url | `internet_Search_URL_finder` | which result URLs to read |
| `link-collector` | pick | url → url | `page_links` | which on-page links fit the question |
| `knowledge-searcher` | pick | query → document_id | `search_knowledge_branch` | which branch hits are on-topic |
| `file-finder` | pick | file_path → file_path | `map_files` | which files match |
| `page-reader` | pick | url → passages | `find_in_page`, `scrape_urls` | which page passages answer it |
| `pdf-reader` | pick | pdf_url → passages | `find_in_pdf`, `open_pdf`, `read_pdf_pages` | which PDF passages answer it |
| `knowledge-doc-reader` | pick | document_id → passages | `read_knowledge_branch_document` | which doc passages answer it |
| `file-reader` | pick | file_path → passages | `read_file` | which file lines answer it |
| `code-reviewer` | label | file_path → issues | `read_file` | a verdict over code-computed findings |
| `command-runner` | command | text → label | `run_skill` | which offered command (2+) to run |

Pruned (tool-less, removed from the inventory): `source-rater`, `relevance-judge`, `claim-checker`,
`labeler` (label); `query-writer`, `question-splitter` (list); `note-writer`, `section-writer` (write).

### Deferred cells (code decides one right answer, so not model agents yet)

- **`file-writer`** — writing a file is deterministic once its content is known, so it is a harness step,
  not a model agent. It earns a part only if a code-writing Write agent is added later to produce the
  content.
- **`knowledge-indexer`** — there is no agent-facing indexing tool (indexing goes through the ragMemory
  daemon), and indexing one document has one right outcome. Deferred as a documented gap.

## Squads built from the matrix

| Squad | Chain (all contracts line up) |
| --- | --- |
| `research-lite` | web-searcher → page-reader |

`research-full` and `knowledge-answer` were removed with the prune: both relied on the pruned
query-writer / note-writer / section-writer steps, so they could gather evidence but no longer write an
answer. `research-lite` (the find → read smoke chain) is the surviving part-built squad. Rebuild richer
squads once the tool-using set is settled — and if a squad needs a written answer, the Lead's abstract is
the synthesis step today (re-adding a write part is a later option).

## Testing a part

- **In code:** `python -m pytest tests/test_part_modes.py tests/test_matrix_agents.py` runs every mode's
  two-layer check and drives every agent through its recorded cases with a stubbed model (no Ollama). This
  is the reliability-bar **build criterion**: each agent must pass all of its cases.
- **In the app:** Agent Diagnostics → the **Parts** panel lists every part with its contracts and bar;
  `GET /api/agent-diagnostics/parts` returns the same, and `POST /api/agent-diagnostics/parts/{id}/run`
  runs its cases against the real model.

## Still open

- A live Ollama run of a full chain (the only step not covered by tests here).
- The reliability-bar **engine gate** (a squad refusing a part that has not passed its cases) — the bar is
  a build criterion today, not yet enforced by the engine.
- A branching contract model so a judge's `label` can gate a downstream part.
- `file-writer` / `knowledge-indexer` (above).
