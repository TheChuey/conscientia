# Updates — what's new, and where the line is

This folder documents the **recent updates to Conscientia** that were combined onto this working
copy in December 2026. It is deliberately kept **separate from the established documentation** so you
can tell new work from the settled architecture at a glance.

> **The distinct line.**
> - Everything in **this `updates/` folder** describes changes introduced by the combined pull
>   requests **PR #2 through PR #5** (see [WHATS_NEW.md](WHATS_NEW.md)). Treat it as the changelog
>   and the "read this to catch up" layer.
> - Everything **outside this folder** in `app_documentation/` is the **reference baseline** — the
>   settled description of how the app is built. It was not moved and nothing links into `updates/`.
>   Nothing here replaces it; this folder points back to it.

## Contents of this folder

| File | What it covers |
| --- | --- |
| [WHATS_NEW.md](WHATS_NEW.md) | The consolidated changelog of the combined updates (PR #2–#5): the new components, the step-catalog rework, and the builder changes. The main entry point. |
| [builder/BUILDER_OVERVIEW.md](builder/BUILDER_OVERVIEW.md) | A dedicated write-up of the drag-and-drop builder and everything recent that landed in it (Preview, night mode, window designs, Look inside, auto-start). |
| [NOVOUS7_TO_CONSCIENTIA.md](NOVOUS7_TO_CONSCIENTIA.md) | How the previous version (**Novous7**) became **Conscientia**: the rename, the renamed settings/env vars, and what a Novous7 user must carry over. |

## The reference baseline (unchanged, outside this folder)

- [../Conscientia_Software_Architecture.md](../Conscientia_Software_Architecture.md) — components, load order, import rules. (The new components already have one row each in its component table; their full docs are their own `README_<component>.md`.)
- [../CONSCIENTIA_AGENT_PARTS_AND_MATRIX.md](../CONSCIENTIA_AGENT_PARTS_AND_MATRIX.md) — the parts and the agent matrix.
- [../Conscientia_Test_Results_and_Lessons.md](../Conscientia_Test_Results_and_Lessons.md) — verified results and lessons.
- [../AGENT_DIAGNOSTICS_STABILITY_CONTROL_PLAN.md](../AGENT_DIAGNOSTICS_STABILITY_CONTROL_PLAN.md), [../WEBPAGE_DEVELOPER_SQUAD_LEARNINGS.md](../WEBPAGE_DEVELOPER_SQUAD_LEARNINGS.md), and [../agent_parts_design/](../agent_parts_design/).

## How these updates reached this copy

These pull requests are **parallel branches off `main`** on GitHub, each adding different features;
none is a superset of the others. (PR #5 shares PR #4's branch, rebased after PR #4 was merged into
`main`.) They were combined locally (cherry-picked) onto one branch so this computer has all of them at
once. See the repository root and the component READMEs for the
authoritative source; this folder is the human-readable summary.
