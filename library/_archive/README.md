# Archive of agents and squads from before the parts

These are the agents and squads archived on 2026-12-19, when the app was rebuilt from parts
(see [app_documentation/agent_parts_design/](../../app_documentation/agent_parts_design/)). They are kept for reference and for the lessons they produced; they are
**not loaded** by the app.

The library scanner skips any folder named `_archive` (see `core_engine/logic_library_sources.py`,
`PRUNED_DIRS`), so nothing here appears in the agent catalog, the squad list, or any run.

## What moved here

| From | Why archived |
| --- | --- |
| `library/squads/research-squad/` | Rebuilt from matrix parts (its flow is the `prepare → pick → assemble` precedent). |
| `library/squads/topic-explorer/` | Archived with its lessons; superseded by the agent matrix. |
| `library/squads/webpage-developer-squad/` | Superseded by Build/Command-Runner matrix agents. |
| `library/squads/skill-software-squad/` | Superseded by the Command Runner / skill parts. |
| `library/agents/codingagent/` | Standalone agent; not part of the agent matrix. |
| `library/agents/knowledge/` | Standalone agent + a duplicate `rag-retriever.yaml` (rag-squad keeps its own copy). |

The tests that exercised these definitions were moved to `tests/_archive/` at the same time.

## Still live (not archived)

`library/squads/code-squad/` and `library/squads/rag-squad/` remain loaded so the app still launches
during the rebuild. They are the built-in registry fallbacks and will be revisited in a later phase.

## Lessons

The run history and 38 lessons that these squads produced are in
[app_documentation/Conscientia_Test_Results_and_Lessons.md](../../app_documentation/Conscientia_Test_Results_and_Lessons.md).
