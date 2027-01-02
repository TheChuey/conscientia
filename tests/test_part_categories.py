"""The groups the app lists parts under: the category in agent.yaml, or what the contracts say without one."""

from __future__ import annotations

import pytest

from agent_diagnostics import parts_diagnostics
from parts import CATEGORIES, PartDefinition, list_parts_ids, read_definition

BUILT_IN = [
    ("Web", ["link-collector", "web-searcher", "page-reader", "pdf-reader"]),
    ("Files", ["file-finder", "code-reviewer", "file-reader"]),
    ("RAG", ["knowledge-searcher", "knowledge-doc-reader"]),
    ("Commands", ["command-runner"]),
]


def _part(takes, gives, category="", **more):
    return PartDefinition(id="x", objective="x", input_contract={"kind": takes}, output_contract={"kind": gives},
                          category=category, **more)


def test_the_built_in_parts_are_listed_by_category_and_finders_come_first():
    built_in = {part_id for _, ids in BUILT_IN for part_id in ids}
    listed = [(part["category"], part["id"]) for part in parts_diagnostics.list_parts() if part["id"] in built_in]
    assert listed == [(category, part_id) for category, ids in BUILT_IN for part_id in ids]


@pytest.mark.parametrize("category, group", [("web", "Web"), (" rag ", "RAG"), ("My  reports", "My reports")])
def test_a_named_category_is_used(category, group):
    assert _part("text", "label", category).group == group


@pytest.mark.parametrize("part_id", list_parts_ids())
def test_a_part_without_a_category_gets_one_from_its_contracts(part_id):
    """A copy made before there were categories still lands in the right group."""
    definition = read_definition(part_id)
    expected = "Other" if part_id == "command-runner" else definition.group
    assert definition.model_copy(update={"category": ""}).group == expected


def test_a_group_of_your_own_comes_after_the_known_ones(monkeypatch):
    definitions = {"mine": _part("url", "url", "A list"), "command": _part("text", "label", "Commands")}
    monkeypatch.setattr(parts_diagnostics, "list_parts_ids", lambda: list(definitions))
    monkeypatch.setattr(parts_diagnostics, "read_definition", definitions.get)
    assert [part["category"] for part in parts_diagnostics.list_parts()] == [CATEGORIES[-1], "A list"]
