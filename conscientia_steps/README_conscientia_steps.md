# Conscientia steps

This component checks what models produce, using plain Python. Other components import **`conscientia_steps.interface_conscientia_steps`** and nothing else. The component never imports Conscientia: Conscientia passes in whatever the component needs.

## Modules

| Module | What it holds |
| --- | --- |
| `schemas_conscientia_steps.py` | The data each side passes: `CONTRACTS` (every kind of data a step takes or gives), `StepInput`, `StepOutput`, `StepServices`, `ToolResult`, `ToolSpec`, `ToolCall`, `Verdict` and `BridgeRun`. It also holds the error policy `POLICY`. |
| `logic_conscientia_steps.py` | The functions, in three sections:<br>• **toolspec**: reads what a tool promises from its signature and docstring: allowed values (`source: wikipedia (…), wikidata (…)`) and the return shape (`Returns JSON: {query, results: [{title, url}], error?}`);<br>• **checks**: three deterministic checks, each returning a `Verdict`: `check_input` (the arguments match the docstring), `check_output` (the output matches the documented shape), `check_claims` (a model's quotes, links and numbers are in the real output);<br>• **bridge**: the micro agent ↔ Python exchange (`run_micro_tool`) and Python steps under the policy (`run_step`), which refuses input of the wrong contract. |
| `interface_conscientia_steps.py` | The only entry point. |
| `steps/` | The 13 built-in pipeline steps, one module each. |
| `step_support.py` | What the steps share: settings in the Lead's task, safe workspace paths, numbered passages. |
| `citations.py` | APA references and citation checks, used by the citation-checker micro agent's tools. |
| `topic_plan_text.py` | Reads a TOPIC PLAN text back as data, for the Research Squad. |

## The pipeline steps and their contracts

| Step | Name | Takes | Gives | Kind |
| --- | --- | --- | --- | --- |
| `execute-search-queries` | Run web searches | `queries` | `urls` | input |
| `fetch-and-parse-url` | Save web pages | `url` | `file_path` | input |
| `clean-web-page` | Clean web page | `url` | `text` | input |
| `parse-pdf-document` | Read a PDF | `pdf_url` | `passages` | input |
| `chunk-passages` | Number the passages | `text` | `passages` | input |
| `create-file` | Create a file | `text` | `file_path` | output |
| `read-and-inspect-file` | Read a file | `file_path` | `text` | input |
| `read-document` | Read a document | `file_path` | `text` | input |
| `append-log-entry` | Add to a log | `note` | `file_path` | output |
| `archive-delete-file` | Clean up files | `file_path` | `label` | output |
| `knowledge-index` | Add to knowledge | `passages` | `document_id` | output |
| `contract-validator` | Check the handoff | `contract` | `label` | check |
| `check-evidence` | Check the evidence | `pick_line` | `verified_quote` | rewrite |
| `assemble-deliverable` | Build the report | `verified_quote` | `text` | rewrite |

A step gets a `StepInput` whose `input_contract` says what its `data` records hold, and returns a `StepOutput` with a
`status` (`PASS` or `FAIL`), an `output_contract` and its own `data` for the next member. `CONTRACT_FEEDS` lists the
kinds that fit although their names differ, such as `urls` into `url`. Conscientia fills the input in
`LeadPattern.step_input`: `typed_input` finds the data, looking past checks and log lines.

A step reads its settings from lines in the Lead's task, for example `path: reports/tea.md`. Web access, PDF reading
and the knowledge base come from the host as `StepServices`, so the package stays standard library only.

## The bridge: a micro agent and Python

The micro agent sends only two JSON messages. Each is forced by a JSON schema:

```
{"tool": "<name>", "args": {...}}          run this tool
{"answer": "...", "quotes": ["..."]}       my answer, and the exact words of the result it rests on
```

Python replies with one message shape:

```
{"status": "pass" | "fail", "problems": [...], "result": "<tool output, capped>"}
```

`run_micro_tool(task, specs, ask, call_tool)` runs these steps in order:

1. Ask for a tool call.
2. Check its input.
3. Call the tool.
4. Check the output.
5. Ask for the answer.
6. Check the answer's claims.

When a check fails, its problems go back to the micro agent and it tries again. The result is a `BridgeRun`: a verdict, the answer, the tool call and a trace of every step.

Conscientia's side is `StepsHost` in `orchestration/logic_orchestration.py`. It provides:
- `ask`: an Ollama call with a JSON schema;
- `call_tool`: the tool catalog;
- `spec`: a tool's docstring and signature.

To try the bridge, send a request to `POST /api/orchestration/micro/tool-check` with a body like `{"task": "...", "tools": ["factual_lookup"], "model": "optional"}`.

## Error policy, in one place for now

`schemas_conscientia_steps.POLICY = {"attempts": 2, "on_exhausted": "error"}`

- **`fail`**: a check found problems that another attempt may fix.
- **`error`**: every attempt failed, or something broke, such as bad JSON or a tool or step that raised.
- **A Python step** that raises is retried. A step that returns `ok=False` is not retried: the work failed, and the squad's own loop sends it back.

Later, the micro agents component will pass its own policy for each micro agent or script.

## Other users of the checks

- **Micro agents:** a checker's quotes go through `check_claims`, and an editor's text through `new_facts`, which
  refuses links and numbers that the original and its evidence lack.
- **The Research Squad's check tools** (`tools/research_checks.py`) compare titles and quotes with
  `normalise` and refuse numbers in a note that its source lacks with `new_facts`.
- **The Research Squad's report:** its Report Writer is the editor named by the pipeline's `report_micro`, so
  `new_facts` keeps it from adding a link or number that the subtopic's notes lack.

## The rule: standalone

Modules here import only the Python standard library and each other, never Conscientia code. `tests/test_conscientia_steps.py` checks the whole package. This means the package, the squad folders and a small host can later be copied out as a standalone system.

## Adding a pipeline step

1. Add a module in `steps/` that defines:
   - `STEP_ID` and `NAME`;
   - `ROLE`, the line the Lead reads;
   - `SUMMARY`, the line the builder shows;
   - `KIND`: `"input"`, `"rewrite"`, `"check"` (later steps look past it) or `"output"` (its result is not the squad's work);
   - `INPUT_CONTRACT` and `OUTPUT_CONTRACT`, from `CONTRACTS`;
   - `run(step: StepInput) -> StepOutput`.

   For a problem with its input it raises `StepProblem`. It imports the contract with `from ..schemas_conscientia_steps import …`.
2. Optionally, add:
   - `ALSO_TAKES`: other contracts it accepts;
   - `READS_TASK` or `READS_REQUEST`: one sentence, when the Lead's task or the user's request can hold its input;
   - `FOLDER_USE`: the label of its folder setting in the builder;
   - `CONTEXT_CHARS`: the step's default for how much of its result the next agent is given, when the usual 3,000
     characters are too few. A box can override this in the builder with its **Chars into next agent's context**
     field (node `context_chars`, 500–100,000) — handy for measuring how much of a step's output a model actually sees;
   - `PASSES_ON = True`: the next member gets the data from before this step;
   - `brief(step_input)` and `BRIEF_TITLE`, for the agent whose arrow leads here, and `PROBLEMS_TITLE`.
3. Register the step in `STEPS` in `interface_conscientia_steps.py`.
4. Add the step to `CONSCIENTIA_STEPS` in `frontend/static/js/squads/pipeline_model.js`, so it can be added from the builder, and to `STEP_KINDS` in `views/inventory_view.js`.

The builder's **View Python code** button shows the step's module and every package module it imports.

A step can also carry a **per-box numeric setting**: add the key to `NODE_LIMITS` (`squads/logic_squad_folders.py`)
and to `PipelineNodeDraft`, then render it in the builder's node panel. **Read a document** (`read-document`) is the
worked example: with no file path it reads every readable document in its box's "Reads documents from" folder in full
(skipping images, video, other binaries and system files) up to its **Most files to read** limit (node `max_files`, default 5,
max 25), and hands the next node their text as labelled sections with each file's metadata. The builder warns, as you
draw, when the chosen folder holds more files than the limit. The next agent gets up to 20,000 characters of it. Because its output can be larger, send it to a following
**Create a file** step to keep every document whole (word for word, no cap), or raise the reader box's
**Chars into next agent's context** (`context_chars`) to feed more of it into an agent.

## Tests

- `tests/test_conscientia_steps.py`: every step, the contracts, the standalone rule and a whole research squad.
- `Novous5-misc/tests/test_conscientia_steps_bridge.py`: the docstring reader, the checks, the bridge, the policy and the route.
- `tests/test_research_pipeline.py`: the Research Squad's check tools, including quotes and numbers.
