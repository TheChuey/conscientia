# The builder — overview and recent changes

A dedicated place for the **drag-and-drop builder** (the `builder/` folder at the repository root) and
the features that recently landed in it. This is **new documentation** under
[`updates/`](../README_updates.md); it summarizes and points at the authoritative sources rather than
replacing them.

**Authoritative sources (outside this folder):**
- [`builder/CONSCIENTIA.md`](../../../builder/CONSCIENTIA.md) — the full, screen-by-screen builder guide.
- The server-side components the builder talks to:
  [`window_designs/`](../../../window_designs/README_window_designs.md),
  [`app_preview/`](../../../app_preview/README_app_preview.md),
  [`builder_launcher/`](../../../builder_launcher/README_builder_launcher.md).

## What the builder is

The builder is PaulleDemon's **PyUIBuilder**, adapted to connect to Conscientia (its original
non-commercial license still applies). It has two modes, switched by **Window** / **Squad**:

- **Window** — design a Python GUI (customtkinter or tkinter), preview it live, and **Export code** to a
  standalone `main.py`.
- **Squad** — design a Conscientia squad: drag **Parts**, **Steps** and agents onto a canvas, drop tools
  on agents, and connect boxes to define the data flow.

## Getting it running

- **Simplest (new in PR #3):** `python server.py` in the repo root starts Conscientia **and** the
  builder. When the window shows `Builder: ready`, open http://localhost:3000. Needs **Node.js**; if Node
  is missing or port 3000 is busy, the builder is skipped and Conscientia still runs. (See
  [`builder_launcher/`](../../../builder_launcher/README_builder_launcher.md).)
- **On its own:** `npm install` once in `builder/`, then `npm run start:conscientia`.
- If Conscientia is not at `http://127.0.0.1:8000`, set `CONSCIENTIA_URL` before starting.

## Recent changes landed in the builder

Grouped by the update that introduced them. Full changelog: [../WHATS_NEW.md](../WHATS_NEW.md).

### Window designing
- **Preview** (PR #2 · [`app_preview/`](../../../app_preview/README_app_preview.md)) — runs the window as
  a real Python app on this computer and reopens it ~2 s after each change. Uses Conscientia's own Python,
  which therefore needs the window's libraries (e.g. `customtkinter`); a missing one shows its install
  command. One preview at a time.
- **Save / Designs** (PR #2 · [`window_designs/`](../../../window_designs/README_window_designs.md)) —
  save a window under a name in `library/windows/` with its uploads, and reopen/delete/start it later. A
  red dot on **Save** means unsaved changes (lost on reload). Replaced/deleted designs go to
  `library/.trash`; the open design returns on reload.
- **Export code** — downloads the window as Python (`pip install -r requirements.txt`, then
  `python main.py`).

### Squad designing
- **In / out on every box** (PR #5) — each box on the canvas shows the data it takes and the data it
  gives, so a chain's flow is readable at a glance (`builder/src/squads/inOut.js`, fed by
  `squads/logic_arrows.py`).
- **Box kind labels** (PR #5) — each box says whether it is a **part**, a **step** or an **agent**
  (`builder/src/squads/symbols.js`).
- **Look inside** (PR #4) — the magnifier on a part/step/tool, or **Look inside** in its side panel, opens
  a **large window** with the item's stages in order: which are code and which one asks the model, the
  file behind each stage, and what uses it. **Code** / **Model** toggle those views; Escape or **Close**
  exits.
- **Delete squad** (PR #2) — moves a squad folder to `library/.trash`; built-in `code-squad` / `rag-squad`
  can't be deleted.
- **Resizable panels** — drag the border of **Details** (right) or **Test run** (bottom); **Open large**
  (or double-clicking a box) shows a panel full-screen; Escape closes it.
- **Arrow inspection** — click an arrow to see what goes in and out (green ok, orange unguarded, red will
  break); after a test run each arrow also shows the real data, and **To check** flags numbers, addresses,
  file names and quotes that appear in none of the data the model was given.
- **Make a copy** of a built-in part to edit it; a change that would stop it loading is refused, and the
  part's saved tests run after each save.

### Appearance (PR #2)
- **Night mode** (the moon) and **two A buttons** for side-panel text size. The browser remembers both.
  The window on the canvas keeps its own colors, because those are what the exported window looks like.
