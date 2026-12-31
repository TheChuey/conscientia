"""Looking inside parts, steps and tools, and changing a copy without touching the original."""

from __future__ import annotations

import json
import shutil

import pytest

import parts.logic_parts as logic_parts
from agent_diagnostics import parts_diagnostics
from parts import list_parts_ids
from squads import logic_blocks as blocks
from squads.logic_squad_folders import squad_manager
from squads.logic_squads import squad_architect
from tools import interface_tools  # noqa: F401  (registers the tools)


@pytest.fixture
def library(tmp_path, monkeypatch):
    """A throwaway library: the real parts copied into it, no squads, its own trash."""
    agents = tmp_path / "agents"
    shutil.copytree(logic_parts.AGENTS_ROOT, agents, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(logic_parts, "AGENTS_ROOT", agents)
    monkeypatch.setattr(parts_diagnostics, "AGENTS_ROOT", agents)
    monkeypatch.setattr(type(squad_manager), "SQUAD_ROOT", tmp_path / "squads")
    monkeypatch.setattr(type(squad_manager), "TRASH_ROOT", tmp_path / "trash")
    return tmp_path


def _code(part_id, file):
    return next(entry["code"] for stage in blocks.look_inside("part", part_id)["stages"]
                for entry in stage["files"] if entry["name"] == file)


@pytest.mark.parametrize("part_id", list_parts_ids())
def test_every_part_shows_its_four_stages_with_code(part_id):
    inside = blocks.look_inside("part", part_id)
    assert [stage["by"] for stage in inside["stages"]] == ["code", "model", "code", "code"]
    assert all(entry["code"].strip() for stage in inside["stages"] for entry in stage["files"])
    assert not inside["can_change"] and not any(e["editable"] for s in inside["stages"] for e in s["files"])


def test_every_step_and_tool_shows_its_code():
    for step in squad_architect.list_steps():
        assert blocks.look_inside("step", step["id"])["stages"][0]["files"][0]["code"].strip()
    tool = blocks.look_inside("tool", "find_in_pdf")
    assert "def find_in_pdf" in tool["stages"][0]["files"][0]["code"]
    assert {"kind": "part", "name": "PDF Reader"} in tool["used_by"]


def test_the_stages_name_the_tools_the_code_calls():
    assert blocks.look_inside("part", "page-reader")["stages"][0]["tools"] == ["find_in_page"]


def test_a_shipped_part_cannot_be_changed_or_deleted(library):
    for action in (lambda: blocks.save_code("part", "page-reader", "prepare.py", "x = 1"),
                   lambda: blocks.delete_block("part", "page-reader")):
        with pytest.raises(ValueError, match="comes with Conscientia"):
            action()
    with pytest.raises(PermissionError):
        blocks.save_code("tool", "find_in_pdf", "find_in_pdf", "def find_in_pdf(): pass")
    with pytest.raises(FileNotFoundError):
        blocks.look_inside("part", "../agents/page-reader")


@pytest.mark.parametrize("part_id", list_parts_ids())
def test_a_copy_works_like_its_original(library, part_id):
    copy = blocks.copy_part(part_id, "My: Copy 2")
    assert copy["id"] == "my-copy-2"
    run = {pid: parts_diagnostics.run_part_cases(pid, replay=True) for pid in (part_id, copy["id"])}
    assert [case["status"] for case in run[part_id]["cases"]] == [case["status"] for case in run["my-copy-2"]["cases"]]
    assert blocks.look_inside("part", "my-copy-2")["copied_from"] == part_id


def test_a_copy_is_changed_alone_and_broken_code_is_refused(library):
    blocks.copy_part("code-reviewer", "Strict Reviewer")
    original = _code("code-reviewer", "assemble.py")
    changed = 'def assemble(opts, accepted, context):\n    return "{}"\n'
    # same size, one right after the other: the second one must run, not Python's stored copy of the first
    for word in ("one", "two"):
        blocks.save_code("part", "strict-reviewer", "assemble.py", changed.format(word))
        assert logic_parts.load_part("strict-reviewer").assemble(None, [], None) == word
    for file, broken in (("assemble.py", "def assemble(:"), ("assemble.py", "x = 1"), ("prepare.py", "1/0"),
                         ("agent.yaml", "id: strict-reviewer")):
        before = _code("strict-reviewer", file)
        with pytest.raises(ValueError, match="Not saved"):
            blocks.save_code("part", "strict-reviewer", file, broken)
        assert _code("strict-reviewer", file) == before
    for file in ("../page-reader/prepare.py", "new.py", ""):
        with pytest.raises(ValueError, match="not a file"):
            blocks.save_code("part", "strict-reviewer", file, "x = 1")
    assert _code("code-reviewer", "assemble.py") == original


def test_a_used_copy_cannot_be_deleted(library):
    blocks.copy_part("page-reader", "My Reader")
    squad = library / "squads" / "news"
    squad.mkdir(parents=True)
    (squad / "squad.json").write_text(json.dumps({"name": "News", "members": ["my-reader"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="Still used by News"):
        blocks.delete_block("part", "my-reader")
    shutil.rmtree(squad)
    blocks.delete_block("part", "my-reader")
    assert "my-reader" not in list_parts_ids() and len(list((library / "trash").iterdir())) == 1


def test_a_taken_or_empty_name_is_refused(library):
    for name in ("Page Reader", "save file", "!!!"):
        with pytest.raises(ValueError):
            blocks.copy_part("pdf-reader", name)


@pytest.mark.parametrize("part_id", list_parts_ids())
def test_every_part_says_what_code_lists_and_what_the_agent_chooses(part_id):
    part = squad_architect.describe_agent(part_id)
    assert 0 < len(part["code_job"]) <= 25 and 0 < len(part["model_choice"]) <= 25  # one line each on a box
    listed = next(entry for entry in parts_diagnostics.list_parts() if entry["id"] == part_id)
    assert (listed["code_job"], listed["model_choice"]) == (part["code_job"], part["model_choice"])
    example = parts_diagnostics.part_example(part_id)
    assert "\nA) " in example["options"] and example["reply"] in ("A", "B")
    assert example["steps"] and all(step["code"] and step["why"] for step in example["steps"])
    called = blocks.look_inside("part", part_id)["stages"][0]["tools"]
    shown = " ".join(step["code"] for step in example["steps"])
    assert all(tool in shown for tool in called)  # the pseudocode names the real tools


def test_the_example_of_a_part_without_a_normal_case_is_empty_and_broken_code_is_named(library):
    blocks.copy_part("file-reader", "Mine")
    folder = library / "agents" / "mine"
    (folder / "prepare.py").write_text("def prepare(task, context):\n    return 1 / 0\n", encoding="utf-8")
    with pytest.raises(logic_parts.PartError, match="prepare.py failed"):
        parts_diagnostics.part_example("mine")
    (folder / "cases" / "normal.json").unlink()
    assert parts_diagnostics.part_example("mine")["options"] == ""
