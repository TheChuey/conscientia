# Steps field guide — the Conscientia steps, in plain words

A companion to the parts guide ([library/agents/PARTS_FIELD_GUIDE.md](../library/agents/PARTS_FIELD_GUIDE.md)).
Where a **part** is a worker that uses the LLM to make one choice, a **step** is a fixed machine the app
already ships. Steps are the plumbing a squad's Lead can line up around its thinking agents.

## What a step is

A **Conscientia step** is a built-in pipeline stage written in **plain Python**. It is not an agent you create
by dropping a folder — it is code that lives in the app (`conscientia_steps/steps/` and a couple in
`orchestration/`). It does one set job: gather input, fetch context, rewrite the result, check the result,
or save it.

## How a step works

Every step is one function, `run(step_input) -> step_output`:

- **What it receives** (`StepInput`): the Lead's task text, the user's request, the **latest result so
  far** (`work_text`), and the **records of the member before it** (`data`) with a tag that says what they
  hold (`input_contract`, such as `urls` or `passages`). A step refuses data of a kind it does not take.
- **What it returns** (`StepOutput`): `ok` (pass/fail — `False` sends the task back), a `message` the Lead
  reads, optionally `text` — a **new version of the work** that later steps act on and `save-file`
  saves — and its own records with an `output_contract` tag for the next member.

The standalone steps come in four kinds:
- **input** — fetches or prepares material before an agent reads it.
- **rewrite** — produces a **new version** of the work that later steps build on.
- **check** — judges the handoff; the data before it goes on to the next member.
- **output** — saves, logs, indexes or cleans up; the squad's result stays what it was.

## How steps interact with the LLM  — they don't

This is the key difference from a part: **a step never calls the model.** The `conscientia_steps` package is
pure Python and is forbidden from importing the model or the rest of the app. A step's only relationship
to the LLM is *timing*:

- **Before the agents** — a step prepares what the LLM will work on
  (e.g. `rag-retriever` fetches passages from the knowledge base; `execute-search-queries` finds pages).
- **After the agents** — a step processes or inspects what the LLM produced
  (e.g. `check-evidence` checks its picks; `assemble-deliverable` builds the report; `create-file` saves it).

So in a squad: **parts and sub-agents do the thinking (they use the model); steps are the deterministic
glue before and after them.**

## Before or after the agent?

Both — it depends on the step's role and where the Lead places it in the pipeline. The mechanism: a step
receives `work_text` = the latest result so far; a **before** step runs when there is none yet and
produces the material, a **after** step runs on the agent's output.

- **Input steps run BEFORE the agent**: `questionnaire`, `rag-retriever`, `execute-search-queries`,
  `fetch-and-parse-url`, `clean-web-page`, `parse-pdf-document`, `read-and-inspect-file`, `read-document`,
  `chunk-passages`.
- **Rewrite and output steps run AFTER the agent**: `check-evidence`, `assemble-deliverable`, `create-file`,
  `knowledge-index`, `append-log-entry`, `archive-delete-file`, `save-file`.
- **`contract-validator` goes between any two boxes.**

### A worked pipeline

`execute-search-queries → fetch-and-parse-url → read-and-inspect-file → chunk-passages → [picker agent] → check-evidence → assemble-deliverable → create-file`

1. **execute-search-queries** — searches the web for the strings the Lead writes and gives the addresses.
2. **fetch-and-parse-url** — saves the text of each page in `scratch/`.
3. **read-and-inspect-file** — reads those files.
4. **chunk-passages** — numbers the text: 1, 2, 3 with passages a, b, c.
5. **picker agent** *(the LLM's turn)* — answers with lines such as `PICK 2 b`. **This is the only LLM step.**
6. **check-evidence** — does every pick exist, and is every quote in its passage word for word? If not, the task
   fails and **the Lead sends the agent back** with the problems. Draw an arrow from this step back to the agent.
7. **assemble-deliverable** — writes the report from the checked quotes, with sources.
8. **create-file** — writes it to the file the Lead names, for example `path: reports/tea.md`.

### One page straight into an agent

`START → clean-web-page → [your agent] → FINISH`, with the address in your request. The agent gets the page's title,
address, dates and content in its prompt. Use `fetch-and-parse-url` instead when you want files, and the `page-reader`
part when you only want the passages that answer a question.

## How steps help agents

1. **Feed the agent clean, real input** — the model works from text the app fetched, not from guesses.
2. **Do the work that has one right answer** — quotes, addresses and page numbers are copied by code.
3. **Catch the model's mistakes and force a redo** — `check-evidence` refuses a pick or quote that is not there.
4. **Finish the job reliably** — files, logs and the knowledge base are written the same way every time.
5. **Keep the agent's job small** — the model only makes the choice. A smaller job is a more reliable agent.

## The inventory of steps

No step uses the LLM.

| Step | Kind | Takes → gives | What it does (all in code) |
| --- | --- | --- | --- |
| **questionnaire** | input | the Lead's questions → text | Pops up the questions (one per line) to the **user** and returns their answers. |
| **rag-retriever** | input | the Lead's task → text | Searches the knowledge base and returns the matching passages. |
| **save-file** | output | text → text | Saves the last result as a `.txt`, named from the user's request and today's date. |
| **execute-search-queries** | input | queries → urls | Searches the web for each search string, one on each line, and passes on the web addresses found, each one once. |
| **fetch-and-parse-url** | input | url → file_path | Downloads web pages, takes the readable text out of each and saves it as a file in the scratch folder. |
| **clean-web-page** | input | url → text | Opens web pages, removes menus, ads and links, and passes on the content as tidy text with its headings, lists, dates and times. The next agent gets up to 12,000 characters of it. |
| **parse-pdf-document** | input | pdf_url → passages | Reads a PDF from the web or the workspace folder page by page and passes on its passages with their page numbers. |
| **chunk-passages** | input | text → passages | Cuts text into a numbered list of passages (1 to 10, each with a to j) that an agent can pick from. When the text is long, the passages closest to the request stay. |
| **create-file** | output | text → file_path | Writes the latest text, word for word, to the file named in the task. An existing file is only replaced when the task says so. |
| **read-and-inspect-file** | input | file_path → text | Reads a text file, or only some of its lines, or only its size, line count and row count, and passes that on. |
| **read-document** | input | file_path → text | Reads the documents in its folder, or the files the step before it gave, in full: text, PDF, Word, PowerPoint and Excel. The next agent gets up to 20,000 characters of it. |
| **append-log-entry** | output | note → file_path | Adds the Lead's note as one dated line at the end of a log file, and never changes older lines. |
| **archive-delete-file** | output | file_path → label | Moves files to the archive folder, or deletes them when they are scratch files. Other files can't be deleted. |
| **knowledge-index** | output | passages → document_id | Adds the latest passages, text or files to the squad's knowledge branch, one document for each source, so later runs can search them. |
| **contract-validator** | check | contract → label | Checks that the box before it gives the kind of data the box after it takes, and stops the run when it doesn't. |
| **check-evidence** | rewrite | pick_line → verified_quote | Checks that every passage the agent picked exists and that every quote is in it word for word. On a failure the agent is sent back with the problems. |
| **assemble-deliverable** | rewrite | verified_quote → text | Builds the report from the quotes that passed the evidence check, each with its source number, page and address. No model writes any of it. |

`questionnaire`, `rag-retriever` and `save-file` are built into `orchestration/`; the others are modules in
`conscientia_steps/steps/`.

### What the Lead can write in its task

| Step | Lines it reads |
| --- | --- |
| execute-search-queries | the search strings, one on each line |
| create-file | `path: reports/tea.md`, `overwrite: yes` |
| read-and-inspect-file | `path: notes.md`, `lines: 10-40`, `show: info` |
| read-document | `path: report.docx`, one line for each file; `files: 10` |
| append-log-entry | the note itself; `path: logs/other.txt` |
| archive-delete-file | `files: scratch` or `path: <file>`; `action: delete` (scratch files only) |
| parse-pdf-document | `path: report.pdf` for a PDF in the workspace folder |
| assemble-deliverable, knowledge-index | `title: ...` |

## Part vs step, at a glance

| | **Part** | **Step** |
| --- | --- | --- |
| What it is | a one-job agent | a fixed pipeline stage |
| Uses the LLM? | yes — for one choice | no — plain code |
| Where it lives | `library/agents/<id>/` (data you add) | `conscientia_steps/steps/` + a few in `orchestration/` (app code) |
| Add a new one by… | dropping a folder | writing a new step module and registering it |
| Role in a squad | does the thinking | the plumbing before/after the thinking |

## Adding a step (for reference)

Unlike a part, you can't add a step by dropping a folder — it's code. A new step module in
`conscientia_steps/steps/` defines `STEP_ID`, `NAME`, `ROLE`, `SUMMARY`, `KIND`, `INPUT_CONTRACT`, `OUTPUT_CONTRACT` and
`run(step) -> StepOutput`, is registered in `STEPS` in `interface_conscientia_steps.py`, and is listed in
`frontend/static/js/squads/pipeline_model.js` so the builder can offer it. See
[README_conscientia_steps.md](README_conscientia_steps.md).
