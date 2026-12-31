# From Novous7 to Conscientia — the previous version and what changed

This app was called **Novous7 until 2026-12-26** (and **Novous5** / **Novous6** before that). It is now
**Conscientia**. This page collects, in one place, what the rename changed and what a Novous7 user must
carry over. It is **new/summary documentation** under [`updates/`](README_updates.md).

**Authoritative sources (outside this folder):**
- [`../../README.md`](../../README.md) — the "Moving from Novous7" section is the canonical migration list.
- [`../Conscientia_Software_Architecture.md`](../Conscientia_Software_Architecture.md) — the note on the
  name at the top; the rest describes the current, renamed structure.
- [`../Conscientia_Test_Results_and_Lessons.md`](../Conscientia_Test_Results_and_Lessons.md) — older
  entries still mention the old names and files that stayed in the Novous7 repository.

## What the name change touched

| Area | Novous7 | Conscientia (now) |
| --- | --- | --- |
| App / server name | Novous7 | Conscientia (`python server.py`, pages at http://127.0.0.1:8000) |
| Environment variables | prefix `NOVOUS_` (e.g. `NOVOUS_RAG_HOME`) | prefix `CONSCIENTIA_` (e.g. `CONSCIENTIA_RAG_HOME`). **Old names are not read.** |
| Python-path env var | `NOVOUS2_PYTHON` | `CONSCIENTIA_PYTHON` |
| Steps package (imports) | `novous_steps` | `conscientia_steps` (your own Python that imported the old name must change) |
| Exported builder windows | brought their own `novous_client.py` | **still work** — older exports keep running with their bundled client |

## What a Novous7 user must carry over

Settings and run data are **not in Git**, so a fresh Conscientia checkout does not include them. To keep
them, copy from the old Novous7 folder:

- `path_change/paths.json`
- `mcpServers/mcp_servers.json`
- the `data` folders
- any of your own squads or parts under `library/`

## Where old names still appear (on purpose)

Older entries in the lessons and test history keep the old names and reference plans that stayed in the
Novous7 repository (for example `RESEARCH_SQUAD_REDESIGN_PLAN.md`). These are kept for the record and the
lessons they produced; they are history, not instructions for the current app.

## Relationship to the recent updates

The Novous7 → Conscientia rename (2026-12-26) is the **baseline** this working copy started from. The
feature updates documented in this folder ([WHATS_NEW.md](WHATS_NEW.md) — PR #2/#3/#4) all sit **on top
of** the renamed app; none of them re-introduces the old names.
