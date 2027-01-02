"""The parts runtime: options, the model's one kind of reply, and run_part. No Ollama: the model is a stub."""

from __future__ import annotations

import json
import time

import pytest

import parts.logic_parts as logic
from parts import (
    Contract, PartContext, PartTask, PreparedOptions, choice_schema, load_part, options, read_choice, run_part, split_passages,
    system_prompt, tool_error,
)
from parts.logic_parts import LoadedPart, PartError
from parts.schemas_parts import Limits, PartDefinition

OFF_TOPIC = '{"pick": [], "skip": "off-topic"}'


def pick(*letters):
    return json.dumps({"pick": list(letters), "skip": ""})


def _part(prepare=None, **about):
    definition = PartDefinition(**{"id": "stub", "objective": "pick", "input_contract": Contract(kind="text"),
                                   "output_contract": Contract(kind="passages"), **about})
    prepare = prepare or (lambda task, context: options([{"url": "u", "title": "T", "passages": ["alpha", "beta"]}]))
    return LoadedPart(definition=definition, folder=None, prepare=prepare, assemble=None, check=None)


def _run(part, *replies, tools=None, question="q", given=None):
    """The result, and the (system, user, schema) of every question. The last reply is repeated."""
    asked, left = [], list(replies)

    def ask(*message):
        asked.append(message)
        return left.pop(0) if len(left) > 1 else left[0]

    context = PartContext(ask=ask, run_tool=lambda name, args: (tools or {}).get(name, ""))
    return run_part(part, PartTask(question, given or {}), context), asked


# --- the reply ---------------------------------------------------------------------------------

@pytest.mark.parametrize("reply,letters,skip", [
    (pick("A"), ["A"], ""), (pick("b", "A", "b"), ["B", "A"], ""), ("Sure:\n```json\n" + pick("B") + "\n```", ["B"], ""),
    (OFF_TOPIC, [], "off-topic"), ('{"pick": [], "skip": "unsure"}', [], "unsure"),
    ('{"pick": ["A"], "skip": "off-topic"}', ["A"], ""),  # letters win
])
def test_letters_or_a_skip_are_read(reply, letters, skip):
    choice = read_choice(reply, 2)
    assert (choice.letters, choice.skip, choice.problem) == (letters, skip, "")


@pytest.mark.parametrize("reply", [pick("C"), pick("1"), '{"pick": "A"}', '{"pick": [], "skip": ""}', "PICK 1 a", "", "[]", "{x}"])
def test_any_other_reply_names_its_problem(reply):
    assert read_choice(reply, 2).problem


def test_one_choice_takes_one_letter():
    assert read_choice(pick("A", "B"), 2, one=True).problem
    assert choice_schema(2, one=True)["properties"]["pick"] == {
        "type": "array", "items": {"type": "string", "enum": ["A", "B"]}, "maxItems": 1}


# --- the options -------------------------------------------------------------------------------

def test_options_drop_empty_passages_and_count_what_does_not_fit():
    prepared = options([{"passages": ["", " ", "kept", "too long", "x"]}], cap_chars=6)
    assert prepared.groups[0].passages == ["kept"] and prepared.left_out == 2
    assert options([{"passages": [""]}]).empty


def test_a_long_text_is_cut_without_losing_anything():
    text = "one\n\ntwo\nthree\n\n" + "\n".join(f"line {number}" for number in range(400)) + "\n\n" + "x" * 4500
    pieces = split_passages(text)
    assert pieces[:2] == ["one", "two\nthree"] and max(map(len, pieces)) <= 2000
    assert "".join("".join(pieces).split()) == "".join(text.split())


def test_contract_satisfies_same_kind_or_any():
    assert Contract(kind="passages").satisfies(Contract(kind="passages"))
    assert Contract(kind="passages").satisfies(Contract(kind="any"))
    assert not Contract(kind="passages").satisfies(Contract(kind="url"))
    assert Contract(kind="url").satisfies(Contract(kind="pdf_url"))
    assert not Contract(kind="pdf_url").satisfies(Contract(kind="url"))


# --- run_part ----------------------------------------------------------------------------------

def test_the_result_is_built_from_the_options():
    result, asked = _run(_part(), pick("B"))
    assert (result.status, result.retries_used) == ("success", 0)
    assert result.deliverable == [{"group_id": "1", "letter": "B", "quote": "beta", "url": "u", "title": "T", "page": ""}]
    system, user, schema = asked[0]
    assert "From T:\nA) alpha\nB) beta" in user and schema["properties"]["pick"]["items"]["enum"] == ["A", "B"]


def test_a_skip_is_nothing_found():
    result, _ = _run(_part(), OFF_TOPIC)
    assert (result.status, result.deliverable, result.problems) == ("nothing_found", [], ["The agent skipped: off-topic."])


def test_a_refused_reply_gets_one_more_try():
    result, asked = _run(_part(), "I like the first one", pick("B"))
    assert (result.status, result.retries_used, result.deliverable[0]["quote"]) == ("success", 1, "beta")
    assert "Your last reply was refused" in asked[1][1]
    result, asked = _run(_part(), pick("Z"))
    assert result.status == "error" and "no option Z" in result.problems[0] and len(asked) == 2


def test_without_options_the_model_is_not_asked():
    result, asked = _run(_part(lambda task, context: PreparedOptions()), pick("A"))
    assert result.status == "nothing_found" and asked == []


def test_many_options_are_asked_in_rounds():
    passages = [f"passage {number}" for number in range(1, 26)]
    part = _part(lambda task, context: options([{"passages": passages}]))
    result, asked = _run(part, OFF_TOPIC, pick("J"), pick("E"))
    assert [record["quote"] for record in result.deliverable] == ["passage 20", "passage 25"] and len(asked) == 3


def test_what_was_not_read_is_never_hidden():
    part = _part(lambda task, context: options([{"passages": ["x"] * 105}]))
    result, asked = _run(part, OFF_TOPIC)
    assert result.status == "error" and "5 passages were not read" in result.problems[0] and len(asked) == 10
    result, _ = _run(part, pick("A"))
    assert result.status == "success" and "5 passages were not read" in result.problems[0]


def test_an_extra_check_can_refuse_the_pick():
    part = _part()
    part.check = lambda accepted, context, opts: ["alpha is not supported"]
    result, _ = _run(part, pick("A"))
    assert result.status == "error" and "not supported" in result.problems[0]


def test_a_crash_is_an_error():
    part = _part()
    part.assemble = lambda *_: 1 / 0
    result, _ = _run(part, pick("A"))
    assert result.status == "error" and "assemble failed: ZeroDivisionError" in result.problems[0] and result.deliverable is None
    result, _ = _run(_part(lambda *_: 1 / 0), pick("A"))
    assert result.status == "error" and "prepare failed" in result.problems[0]


def test_a_failed_tool_or_a_missing_input_is_an_error():
    part = _part(lambda task, context: context.tool("look", at=task.need("web_page", "url")) and None)
    result, _ = _run(part, pick("A"), tools={"look": '{"error": "timeout"}'}, given={"url": "u"})
    assert (result.status, result.problems) == ("error", ["look failed: timeout"])
    result, _ = _run(part, pick("A"))
    assert (result.status, result.problems) == ("error", ["the input 'web page' is missing"])


@pytest.mark.parametrize("output,failed", [
    ('{"error": "no"}', "no"), ('{"status": "ERROR", "result": "1 failed"}', "1 failed"), ('{"status": "BLOCKED"}', "BLOCKED"),
    ('{"status": "PASS"}', ""), ('{"passages": []}', ""), ("plain error text", ""), ("", ""), ("[1]", "")])
def test_what_counts_as_a_failed_tool(output, failed):
    assert tool_error(output) == failed


def test_the_limits_stop_a_part():
    def busy(task, context):
        for _ in range(5):
            context.tool("x")

    result, _ = _run(_part(busy, limits=Limits(max_tool_rounds=2)), pick("A"))
    assert result.status == "error" and "budget" in result.problems[0]

    part = _part(limits=Limits(timeout_s=1))
    result = run_part(part, PartTask("q"), PartContext(ask=lambda *_: time.sleep(1.1) or pick("A")))
    assert result.status == "error" and "timed out" in result.problems[0]


# --- label and command -------------------------------------------------------------------------

def test_labels_are_the_options_and_the_evidence_is_shown_above():
    result, asked = _run(_part(mode="label", labels=["KEEP", "DROP"]), pick("B"))
    assert result.deliverable == {"label": "DROP"}
    assert "What code found:\n- alpha\n- beta" in asked[0][1] and "A) KEEP\nB) DROP" in asked[0][1]


def test_code_runs_the_picked_command_without_words_of_the_model():
    commands = {"commands": ["pytest", "ruff"]}
    ran = []

    def go(output):
        context = PartContext(ask=lambda *_: pick("B"), run_tool=lambda name, args: ran.append((name, args)) or output)
        return run_part(load_part("command-runner"), PartTask("check it", commands), context)

    passed = go('{"status": "PASS", "result": "RESULT: PASS"}')
    assert passed.status == "success" and passed.deliverable["command"] == "ruff"
    assert ran == [("run_skill", {"skill": "project-tests", "command": "ruff", "args": ""})]
    failed = go('{"status": "ERROR", "result": "2 failed"}')
    assert failed.status == "error" and "2 failed" in failed.problems[0]
    assert go("").status == "error"


# --- skills that guide a choice ----------------------------------------------------------------

def test_a_skill_guides_the_choice(tmp_path, monkeypatch):
    head = "---\ntitle: T\ndescription: D\nsection: choosing\nroles: [part]\n---\n"
    (tmp_path / "newest.md").write_text(head + "## How to choose\nPrefer the newest.\n## How it works\nFor people.\n", encoding="utf-8")
    (tmp_path / "empty.md").write_text(head, encoding="utf-8")
    monkeypatch.setattr(logic, "SKILLS_ROOT", tmp_path)
    prompt = system_prompt(_part(skills=["newest"]).definition)
    assert "How to choose:\nPrefer the newest." in prompt and "For people" not in prompt
    assert "How to choose" not in system_prompt(_part().definition)
    for name in ("empty", "gone"):
        with pytest.raises(PartError, match=f"{name}.md needs"):
            system_prompt(_part(skills=[name]).definition)


def test_the_shipped_skills_that_guide_are_sound():
    from squad_skills import interface_squad_skills as squad_skills
    guides = [skill for skill in squad_skills.all_skills(logic.SKILLS_ROOT).values() if skill.to_choose]
    assert len(guides) == 3 and all(skill.ok and skill.roles == ["part"] for skill in guides)


# --- what the shipped parts used to get wrong ----------------------------------------------------

def test_a_passage_with_quotation_marks_can_be_picked():
    page = json.dumps({"title": "t", "passages": [{"text": 'The motto is "never stop" since 1950.'}]})
    result, _ = _run(load_part("page-reader"), pick("A"), tools={"find_in_page": page}, given={"url": "u"})
    assert result.status == "success" and '"never stop"' in result.deliverable[0]["quote"]


def test_the_whole_file_is_read():
    text = "\n\n".join("The code is 7788." if number == 40 else f"Paragraph {number}." for number in range(1, 61))
    result, asked = _run(load_part("file-reader"), OFF_TOPIC, OFF_TOPIC, OFF_TOPIC, pick("J"), OFF_TOPIC,
                         tools={"read_file": json.dumps({"content": text})}, given={"file_path": "f"})
    assert [record["quote"] for record in result.deliverable] == ["The code is 7788."] and len(asked) == 6


@pytest.mark.parametrize("code,right,wrong", [("def f(:", "B", "A"), ("x = 1", "A", "B")])
def test_the_verdict_has_to_match_what_code_found(code, right, wrong):
    def review(letter):
        return _run(load_part("code-reviewer"), pick(letter), tools={"read_file": json.dumps({"content": code})}, given={"file_path": "f.py"})[0]

    assert review(right).status == "success" and review(wrong).status == "error"
