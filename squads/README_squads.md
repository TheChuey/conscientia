# squads/ — squad design

Design-time composition of squads: blueprints (a lead, ordered members and their tools), squad folders
(`library/squads/<id>/squad.json` with the pipeline graph the Squad Developer builder draws), and the skills
routes the Inventory and the builder read, and the builder's Prompt Starter. Runs are not started here: they
go through `/api/orchestration/run/start`. The Manager that organizes squads above their Leads lives in
orchestration (`logic_manager.py`, see `orchestration/MANAGER_ORCHESTRATION.md`); its graph is checked with
this component's `validate_pipeline`.

| File | What it holds |
| --- | --- |
| `interface_squads.py` | The doorway. Four routers: `router` (`/api/squads-architect/*`), `folders_router` (`/api/squads/*`, `/api/conscientia-steps/*`, `/api/blocks/*`), `skills_router` (`/api/skills/*`, `/api/skill-paths/*`) and `prompt_starter_router` (`/api/prompt-starter/*`); and the public API other components import (`squad_manager`, `squad_architect`, the pipeline functions). |
| `logic_blocks.py` | What is inside a part, step or tool: its stages, their code and who uses it. Copies a part, and changes or deletes a copy or a custom tool. Parts that come with Conscientia are never changed. |
| `schemas_squads.py` | Request and response models: blueprints, members, tool assignments, squad folders, drafts, rename, and the Prompt Starter requests. |
| `logic_squads.py` | `SquadArchitect` (`squad_architect`): overview, blueprints, members, prompts and tools, and the folder use-cases (create, save with rollback, delete to trash, step code). |
| `logic_arrows.py` | `check_arrows`: what each pipeline arrow carries, what the receiver takes, and whether the handoff works (`ok`, `check`, `break`). |
| `logic_squad_folders.py` | `SquadManager` (`squad_manager`): reads and writes `squad.json`, drafts, rename, trash, legacy migration; `normalize_pipeline`, `derive_linear_pipeline`, `validate_pipeline`. Imports nothing from orchestration at module level, so orchestration can read squad folders lazily. |
| `logic_buffer_shapes.py` | What a buffer turns its data into for the step or part after it: addresses, files and searches picked out of text, and data written as text (`shaped`). `logic_arrows.py` uses the same rules (`shape_for`). |
| `logic_squad_memory.py` | `MemoryCards` (`memory_cards`): what a squad's memory modules (`pipeline.memories`) hold, in `library/squads/<id>/.memory-cards.json`, and which of it the connected box can read. LeadPattern fills and reads them during a run. |
| `logic_squad_buffer.py` | `BufferStore` (`buffer_store`): what a squad's buffers (`pipeline.buffers`) hold, in `library/squads/<id>/.buffers.json`, and how it is split into sections and handed to steps, parts and agents. LeadPattern fills and reads them during a run. |
| `logic_prompt_starter.py` | The Prompt Starter the builder uses: the Lead prompt templates, saved choices and templates, the `## Available Tools` section a save writes, and prompt generation with a local model. |
| `data/prompt_starter/` | Its templates and saved choices (data, not code). |

Other components reach this one only through `squads.interface_squads`; this component reaches
orchestration, core_engine, library, conscientia_steps and squad_skills only through their interfaces (and
modelProfiles lazily, for prompt generation).

## Research Squad example

`library/squads/research-squad/` is the Lead squad that researches a topic. It has a Lead, the Web Researcher
(`discovery-agent`), the PDF Reader (`document-processing-agent`) and the Evidence Summarizer
(`analysis-agent`), plus its own `research-report-writer` micro agent. Every member can hand off to every other
member and to FINISH, because the Lead's next task comes from a progress table built in code. How a run goes is
in the application guide (`about/Conscientia_User_Guide.md`, "Research Squad").

It uses the research settings that `validate_pipeline` checks. The builder keeps them but has no fields for
them, so set them in `squad.json`:

| Setting | Where | Rule |
| --- | --- | --- |
| `topic_plan_calls` | one node, never a Conscientia step | 1 to 40. That member receives Topic Explorer's TOPIC PLAN (`orchestration/logic_topic_plan.py`). |
| `research_role` | node: `web`, `pdf` or `notes` | At most one node each, never a Conscientia step; the `web` node must be the `topic_plan_calls` node. These turn on the research flow (`orchestration/logic_topic_plan.py`, its last section). |
| `max_pdfs_per_subtopic` | the `pdf` node only | 3 to 5, default 4. |
| `report_micro` | the pipeline | A micro agent id; needs `research_role` nodes, and the engine uses it only when it is an `editor`. It writes each subtopic's report section at the finish. |
| `search_retry_micro` | a node, never a Conscientia step | A query-rephrasing micro worker run after a no-usable-sources reply backed by a completed search. It is off in the research flow, and the Research Squad no longer sets it. |

Its retired members and micro agents are kept in `_retired/`, which the library scanner skips (`PRUNED_DIRS` in
`core_engine/logic_library_sources.py`).

Offline tests pass, including a whole run from plan to report, but the rebuilt squad has not yet run live. Don't
describe it as complete until a live run ends with a report. Browser rendering, OCR and DOCX or table extraction
are not available. The members' check tools prove where each quote and link came from, not that a claim is
right.
No separate research component or duplicate orchestration manager was added.
