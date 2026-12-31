# Conscientia

Conscientia is a local-first workspace for building and running AI agent squads. It combines a FastAPI
backend with a browser interface for squad orchestration, building, tools, skills, knowledge retrieval,
scratchpad memory, and run inspection.

It has two halves that run side by side:

- **Conscientia** (this folder), called Novous7 until 2026-12-26: the server that runs the agents, and its own pages.
- **The builder** (`builder/`): a drag-and-drop web app to design squads and Python windows. It is a changed copy of
  [PyUIBuilder](https://github.com/PaulleDemon/PyUIBuilder) by PaulleDemon.

## Run locally

You need [Python 3.14](https://www.python.org/downloads/), [Node.js](https://nodejs.org/) 18.12 or newer, and
[Ollama](https://ollama.com/). In PowerShell, from this folder:

```powershell
python -m pip install -r requirements.txt
python server.py
```

This starts both halves. The first time, it also installs the builder's libraries, which can take a few minutes. When the
window says `Builder: ready`, open [http://localhost:3000](http://localhost:3000).
[builder/CONSCIENTIA.md](builder/CONSCIENTIA.md) explains its screens. Ctrl+C stops both halves.

The `pip install` command is needed only the first time and after updates that change `requirements.txt`.

Conscientia's own pages are at [http://127.0.0.1:8000](http://127.0.0.1:8000). Configure `PROJECT_MANAGER_HOST` and
`PROJECT_MANAGER_PORT` to change the default host and port.

Agent inference uses the configured Ollama models. Start Ollama and make sure the models selected in
Conscientia are available before running agents. The web interface and non-inference features can be explored
without running a squad.

## Main features

- **Orchestrator Manager** (`/orchestrator-manager`): coordinates squads through a Manager-defined graph.
- **Squad Developer** (`/squad-developer`): builds Leads, squads, agent definitions, and prompts.
- **Runs and Run Inspector** (`/run-inspector`): follow runs and inspect their timeline, context, scratchpad,
  artifacts, routing, and final answer.
- **Tools, Inventory, Skills, Knowledge, File Manager, and MCP Servers:** available from the Support menu.
- **Code execution:** squads run Python in an isolated child process through the code tools.

Runs are serialized to reduce local model contention. Ollama chat and embedding requests also share a
process-local inference lock; these controls do not coordinate with other Conscientia processes or external
Ollama clients.

## Project layout

Each top-level backend folder is a component. Components expose routes and public APIs through an
`interface_<component>.py`, define data contracts in `schemas_<component>.py`, and keep implementation
classes and service objects in `logic_<component>.py`. See
[the software architecture](app_documentation/Conscientia_Software_Architecture.md) for the full import, load-order,
and component rules.

| Path | Purpose |
| --- | --- |
| `core_engine/` | Agent runtime, model integration, tool catalog, and core APIs |
| `orchestration/` | Squad execution, the code-squad pipeline, Manager, and run telemetry |
| `orchestration_engine/` | Artifact, execution, and telemetry capabilities; context, scratchpad, and router are skeletons |
| `squads/` | Squad definitions, folder management, and Prompt Starter |
| `library/` | Agent, sub-agent, skill, and tool definitions |
| `frontend/` | Browser pages, styles, and JavaScript |
| `codebuilder/`, `code_sandbox/` | Isolated code execution and the Tool Workbench |
| `file_manager/`, `editor/` | Sandboxed workspace operations and read-only file viewing |
| `ragMemory/`, `scratchpadMemory/` | Knowledge retrieval and run-scoped memory |
| `builder/` | The drag-and-drop builder |
| `builder_launcher/` | Starts and stops the builder with `server.py` |
| `app_preview/` | Runs the window designed in the builder, for its Preview button |
| `window_designs/` | Saves the windows designed in the builder, in `library/windows/` |
| `chat_agents/` | Runs the Chat agent widget of the builder and of exported windows |
| `app_documentation/` | Only the lessons learned and the blueprint of the app |

## Moving from Novous7

- Settings and run data are not in Git. To keep them, copy `path_change/paths.json`, `mcpServers/mcp_servers.json` and the
  `data` folders from the old folder, along with any squads or parts of your own in `library/`.
- Environment variables that began with `NOVOUS_` now begin with `CONSCIENTIA_`, for example `CONSCIENTIA_RAG_HOME`.
  `NOVOUS2_PYTHON` is now `CONSCIENTIA_PYTHON`. The old names are not read.
- Windows exported from the builder before the rename keep working. They bring their own `novous_client.py`.
- Your own Python code that imports `novous_steps` has to import `conscientia_steps`. This includes the tests in
  `E:\Novous5-misc`, which were written for the old names.

## Tests

```powershell
python -m pytest tests
```

## Documentation

Blueprint:

- [Software architecture](app_documentation/Conscientia_Software_Architecture.md)
- [Agent parts and matrix](app_documentation/CONSCIENTIA_AGENT_PARTS_AND_MATRIX.md), and the
  [design behind them](app_documentation/agent_parts_design/)
- [Agent Diagnostics design](app_documentation/AGENT_DIAGNOSTICS_STABILITY_CONTROL_PLAN.md)

Recent updates (kept separate from the blueprint above):

- [What's new and the builder overview](app_documentation/updates/README_updates.md) — the changelog
  for the latest updates, a dedicated builder write-up, and the Novous7 → Conscientia changes.

Lessons learned:

- [Test results and lessons](app_documentation/Conscientia_Test_Results_and_Lessons.md)
- [What the Webpage Developer Squad taught us](app_documentation/WEBPAGE_DEVELOPER_SQUAD_LEARNINGS.md)
- [Orchestration lessons](orchestration/LESSONS_orchestration.md)

How to use the app: [user guide](about/Conscientia_User_Guide.md).

## License of the builder

The builder keeps PaulleDemon's licenses, which are in `builder/License.txt` and in the `License.txt` files of
`builder/src/canvas`, `builder/src/components/draggable` and `builder/src/frameworks`. Those three folders may be changed
and shared as source code for non-commercial use only. Commercial use, or sharing them as a packaged program, needs the
author's permission. The rest of the builder is under AGPL v3.
