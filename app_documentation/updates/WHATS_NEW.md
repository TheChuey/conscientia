# What's new — combined updates (December 2026)

This is the consolidated changelog for the updates combined onto this copy of Conscientia (PR #2–#5).
It is **new documentation**; the settled architecture lives in the
[reference baseline](README_updates.md#the-reference-baseline-unchanged-outside-this-folder) one level up.

Each update was a separate pull request (parallel branch off `main`). They are grouped below by PR.

---

## PR #2 — Save and reopen window designs  ·  night mode, live preview, text size, Delete squad

**New component: [`window_designs/`](../../window_designs/README_window_designs.md)**

- Windows you design in the builder can now be **saved by name** and **reopened later**. Each design is
  one JSON file in `library/windows/`, together with its uploaded files.
- The builder's **Save** / **Designs** buttons drive it, through routes under `/api/window-designs`.
- Saving over an existing design is confirmed first; the replaced one (and anything deleted) moves to
  `library/.trash`. The design that was open returns when the page reloads.

**New component: [`app_preview/`](../../app_preview/README_app_preview.md)** (the builder's **Preview**)

- Runs the window you are designing as a **real Python app on this computer**, without exporting it
  first, and reopens it about two seconds after each change.
- One preview at a time; a new start closes the open window.
- It uses **the same Python that runs Conscientia**, so that interpreter needs the window's libraries
  (e.g. `customtkinter`). If one is missing, the builder shows the exact install command.

**Builder quality-of-life** (see [builder/BUILDER_OVERVIEW.md](builder/BUILDER_OVERVIEW.md)): night mode
(the moon), two **A** buttons for side-panel text size (remembered in the browser), and **Delete squad**
(moves a squad folder to `library/.trash`; the built-in `code-squad` / `rag-squad` cannot be deleted).

---

## PR #3 — `python server.py` starts the builder and stops it again

**New component: [`builder_launcher/`](../../builder_launcher/README_builder_launcher.md)**

- `python server.py` now also **launches the drag-and-drop builder** (`builder/`) and **stops it when
  Conscientia stops** — no separate terminal needed. The window reports `Builder: ready`, then the
  builder is at http://localhost:3000.
- It does the work of `npm install` + `npm run start:conscientia` in the background. `npm install` runs
  **only** when `builder/node_modules` is missing, incomplete, or older than `builder/package-lock.json`.
- **Requires Node.js.** If Node is missing or **port 3000 is in use**, the builder is skipped, the
  terminal says so, and Conscientia still runs. Node's output is hidden except the last lines on failure.
- It starts in `server.py`'s main process, so a reload after editing a Python file leaves the builder
  running. If Conscientia is killed rather than closed, the builder notices and ends itself.

---

## PR #4 — Replace the step catalog with 12 typed harness steps  ·  "Look inside" opens large

**Reworked component: [`conscientia_steps/`](../../conscientia_steps/README_conscientia_steps.md)**

The old step catalog (`build_topic_plan.py`, `build_references.py`, `check_citations.py`) was replaced
with **12 small, typed pipeline steps**, one module each, every one declaring the contract kinds it
takes and gives. See also [STEPS_FIELD_GUIDE.md](../../conscientia_steps/STEPS_FIELD_GUIDE.md).

| Step module | What it does |
| --- | --- |
| `execute_search_queries_step` | Search the web: run every planned query, return each address once. |
| `fetch_and_parse_url_step` | Save web pages: download, extract the readable text, save to the scratch folder. |
| `parse_pdf_document_step` | Read a PDF (web or workspace), page by page. |
| `chunk_passages_step` | Number the passages into a closed 1..10 / a..j list an agent can only pick from. |
| `read_and_inspect_file_step` | Read a file's text, a line range, or just its facts (size, lines, words, rows). |
| `check_evidence_step` | Check evidence: every picked passage exists and every quote is in it word for word. |
| `assemble_deliverable_step` | Build the report from the quotes that passed, each with its source, by code. |
| `create_file_step` | Create a file: write the latest text to the workspace folder, word for word. |
| `append_log_entry_step` | Append one dated line to a log file; the rest stays. |
| `archive_delete_file_step` | Move files to the archive folder, or delete scratch files. |
| `knowledge_index_step` | Add passages/documents to the squad's knowledge branch for later search. |
| `contract_validator_step` | Stop the run when one member doesn't give what the next member takes. |

Supporting files added: `step_support.py` (shared settings, safe workspace paths, numbered passages),
`topic_plan_text.py` (reads a TOPIC PLAN back as data), and `citations.py` moved up from `steps/`.

**Builder "Look inside".** The magnifier on a part, step or tool — or **Look inside** in its side panel
— now opens a **large window** showing its stages in order, which stages are code and which one asks the
model, the file behind each stage, and what uses it. **Code** and **Model** toggle those two views.
Press Escape or **Close** to return.

---

## PR #5 — Builder: show what goes in and out of every box · label each box by kind

Two more builder changes, on top of PR #4 (this PR shares PR #4's branch; PR #4 itself was merged into
`main` as a squashed commit).

- **Show what goes in and out of every box.** Each box on the squad canvas now shows the data it takes
  and the data it gives, so a chain's flow is readable at a glance. New builder modules:
  `builder/src/squads/inOut.js`, `guide.js`, `levels.js`; `squads/logic_arrows.py` was extended to feed
  it. (Replaces the old `hints.js`.)
- **Each box says if it is a part, a step or an agent.** Boxes are now labelled by kind (part / step /
  agent) via `builder/src/squads/symbols.js`, so you can tell the three apart on the canvas.

---

## Impact notes

- **No new Python dependencies** were added by these updates. (`customtkinter` / `pillow`, needed by the
  Preview feature, are already in `requirements.txt`.)
- **Node.js** is now expected if you want `python server.py` to also bring up the builder (PR #3).
- **Known pre-existing test gap (upstream, not from combining):** PR #4 reworded the file-finder folder
  error to "Give the full path of the folder…" but did not update `tests/test_squad_box_folders.py`,
  which still asserts the old "Folder not found" text — 3 tests there fail on PR #4 by itself. All other
  suites pass (330 of 333). A fix belongs in PR #4 upstream.
