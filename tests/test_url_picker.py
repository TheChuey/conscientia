"""URL Picker: what the page checks find, which pages its agent is offered, and where a squad's list comes from."""

from __future__ import annotations

import json

import pytest

import orchestration.logic_orchestration as lo
from parts import PartContext, PartTask, address_list, load_part, outside_input, run_part
from parts.logic_parts import PartResult
from squads.logic_squad_folders import normalize_pipeline, validate_pipeline
from squads.logic_squads import squad_architect
from squads.schemas_squads import ArrowCheckRequest, PipelineNodeDraft
from tests.test_buffer_shapes import _part_run
from tests.test_squad_buffer import AGENT, READ, _buffer, squad  # noqa: F401 (squad is a fixture)
from tools import web_tools

PART = "url-picker"
LONG = "Solar panels last for 25 to 30 years. " * 30


# --- The page checks ------------------------------------------------------------------------------------

@pytest.mark.parametrize("html, text, free", [
    ("<p>", LONG, "yes"),
    ('<script type="application/ld+json">{"isAccessibleForFree": false}</script>', LONG, "no"),
    ('<script type="application/ld+json">{"isAccessibleForFree":"http://schema.org/False"}</script>', LONG, "no"),
    ('<script type="application/ld+json">{"isAccessibleForFree": true}</script>', LONG, "yes"),
    ('<meta property="article:content_tier" content="metered">', LONG, "no"),
    ("<p>", "Solar news. Subscribe to continue reading.", "no"),
    ('<input type="password">', "Welcome back", "no"),
    ("<p>", "Loading", "unknown"),
    ("<p>", LONG * 5 + "Many sites say: subscribe to continue reading.", "yes"),  # an article about paywalls
])
def test_a_page_is_free_paid_or_unknown(html, text, free):
    assert web_tools._free_to_read(html, text)[0] == free


def test_every_page_gets_facts_or_the_reason_it_did_not_open(monkeypatch):
    def fetch(url, client):
        if "gone" in url:
            raise ValueError("HTTP 404")
        return url, "html", f"<html><title>Panels</title><body><p>{LONG}</p></body></html>"
    monkeypatch.setattr(web_tools, "_fetch_page", fetch)
    good, gone = json.loads(web_tools.check_web_pages(["https://energy.gov/panels", "https://a.org/gone"]))["pages"]
    assert (good["opened"], good["readable"], good["free"], good["official"]) == (True, True, "yes", True)
    assert (gone["opened"], gone["free"], gone["reason"]) == (False, "unknown", "HTTP 404")


@pytest.mark.parametrize("html, text, description", [
    ('<meta name="description" content="How long solar panels last &amp; why.">', LONG, "How long solar panels last & why."),
    ("<meta content='All you need to know about solar panels.' property='og:description'>", LONG, "All you need to know about solar panels."),
    ('<meta name="description" content="Home">', "# Solar\n\nMenu\n\nSolar panels last for 25 to 30 years on most roofs.", "Solar panels last for 25 to 30 years on most roofs."),
])
def test_a_description_is_the_page_s_own_or_its_first_sentences(html, text, description):
    assert web_tools.page_description(html, text) == description


def test_a_long_description_ends_after_a_sentence():
    found = web_tools.page_description("", LONG)
    assert len(found) <= 300 and found.endswith("years.")


# --- What the agent is offered --------------------------------------------------------------------------

def _page(url, **changes):
    return {"url": url, "opened": True, "title": url[8:], "chars": 5000, "readable": True, "free": "yes", "free_why": "", "official": False,
            "description": "", **changes}


def _run(urls, pages, pick="A", **given):
    asked = []
    context = PartContext(ask=lambda system, user, schema: asked.append(user) or json.dumps({"pick": [pick], "skip": ""}),
                          run_tool=lambda name, args: json.dumps({"pages": pages}))
    return run_part(load_part(PART), PartTask("How long do panels last?", {"urls": urls, **given}), context), asked


PAGES = [_page("https://a.org/x"), _page("https://b.org/paid", free="no", free_why="the page says it is for subscribers"),
         _page("https://c.org/gone", opened=False, readable=False, free="unknown", reason="HTTP 404"), _page("https://d.org/y", free="unknown")]
LIST = "https://a.org/x - my favorite\nhttps://b.org/paid\nhttps://c.org/gone\nhttps://d.org/y"


def test_paid_and_unreadable_pages_are_removed_and_named_and_unknown_ones_stay():
    result, (asked,) = _run(LIST, PAGES)
    assert [record["url"] for record in result.deliverable] == ["https://a.org/x"]
    assert "Note: my favorite" in asked and "Free: unknown" in asked and "b.org" not in asked and "c.org" not in asked
    assert "2 of 4 pages removed" in result.problems[0] and "b.org/paid (not free" in result.problems[0] and "HTTP 404" in result.problems[0]


@pytest.mark.parametrize("checks, offered", [([], 4), (["free"], 3), (["readable"], 3)])
def test_each_check_can_be_turned_off(checks, offered):
    _, (asked,) = _run(LIST, PAGES, checks=checks)
    assert asked.count("Free: ") == offered


def test_when_no_page_opens_it_is_an_error_and_when_all_are_paid_nothing_is_found():
    assert _run("https://c.org/gone", PAGES[2:3])[0].status == "error"
    assert _run("https://b.org/paid", PAGES[1:2])[0].status == "nothing_found"


def test_a_long_list_says_what_was_not_checked():
    urls = [f"https://a.org/{n}" for n in range(45)]
    result, asked = _run(urls, [_page(url) for url in urls[:40]])
    assert "Only the first 40 of 45" in result.problems[0] and len(asked) == 4


def test_a_list_keeps_notes_and_drops_repeats_and_locks_the_tool():
    rows = address_list("1. https://a.org/x (free)\n\nnothing here\nhttp://www.a.org/x/\nhttps://b.org")
    assert [(row["url"], row["note"]) for row in rows] == [("https://a.org/x", "free"), ("https://b.org", "")]
    assert len(rows) == 2
    assert outside_input({"urls": rows}, {"urls": ["https://a.org/x", "https://evil.org"]}).endswith("not https://evil.org.")
    assert outside_input({"urls": rows}, {"urls": ["https://a.org/x"]}) == ""


def test_each_chosen_page_comes_with_its_title_address_and_description():
    page = _page("https://a.org/x", title="Solar panels", description="How long they last.")
    (record,) = _run("https://a.org/x - mine", [page])[0].deliverable
    assert record == {"url": "https://a.org/x", "title": "Solar panels", "description": "How long they last."}


def test_requirements_are_shown_to_the_agent():
    _, (asked,) = _run("https://a.org/x", PAGES[:1], requirements="Official\nAbout Spain")
    assert "meets all of them:\nOfficial\nAbout Spain" in asked and "Input:" not in asked
    assert "Requirements" not in _run("https://a.org/x", PAGES[:1])[1][0]


# --- Where a squad's list comes from -------------------------------------------------------------------

def test_an_agents_text_comes_as_one_list_with_notes(squad, monkeypatch):
    seen = []
    _part_run(monkeypatch, seen)
    squad([AGENT, PART], [_buffer([AGENT], [PART])], turn=lambda prompt, **kwargs: "- https://a.org/tea: free, no login\n- https://b.org")
    (item,) = seen
    assert [(row["url"], row["note"]) for row in item["urls"]] == [("https://a.org/tea", "free, no login"), ("https://b.org", "")]


def test_addresses_from_a_notepad_file_replace_the_box_s_own_list(squad, monkeypatch):
    seen = []
    _part_run(monkeypatch, seen)
    (squad.docs / "links.txt").write_text("https://a.org/tea - from Notepad\r\nhttps://own.org\r\n", encoding="utf-8")
    squad([READ, PART], [_buffer([READ], [PART])], settings={PART: {"urls": "https://own.org - mine\nhttps://old.org", "page_checks": []}})
    (item,) = seen
    assert [(row["url"], row["note"]) for row in item["urls"]] == [("https://a.org/tea", "from Notepad"), ("https://own.org", "")]
    assert item["checks"] == []


def test_its_own_list_is_enough_and_without_any_address_it_stops(squad, monkeypatch):
    seen = []
    _part_run(monkeypatch, seen)
    squad([PART], [], settings={PART: {"urls": "https://own.org"}})
    result = squad([AGENT, PART], [_buffer([AGENT], [PART])], turn=lambda prompt, **kwargs: "No links.", settings={PART: {"urls": "https://own.org"}})
    assert [[row["url"] for row in item["urls"]] for item in seen] == [["https://own.org"]] * 2
    assert "No addresses came in, so the list typed on the box was used" in str(result.result_payload["exchanges"][1])
    failed = squad([PART], []).result_payload["exchanges"][0]
    assert failed["status"] == "failed" and len(seen) == 2


def test_addresses_the_lead_made_up_do_not_reach_the_agent(squad, monkeypatch):
    asked = []
    monkeypatch.setattr(lo.part_api, "run_part", lambda part, task, context: (asked.append(task.question), PartResult(
        part_id="x", status="nothing_found", deliverable=[]))[1])
    go = lo.LeadPattern._run_part_member

    def with_address(self, state, task, previous):
        return go(self, state, {**task, "task": "Check https://made-up.org/x for prices"}, previous)
    monkeypatch.setattr(lo.LeadPattern, "_run_part_member", with_address)
    squad([PART], [], settings={PART: {"urls": "https://own.org"}})
    assert asked == ["Check for prices\nThe user asked: Sum it up"]


def test_an_arrow_into_it_knows_about_its_own_list():
    def level(source, urls=None):
        members = [PART] if source == "START" else [source, PART]
        return squad_architect.check_arrows(ArrowCheckRequest(members=members, edges=[(source, PART)], nodes=[
            PipelineNodeDraft(agent=PART, urls=urls)]))["arrows"][0]["level"]
    assert [level("START"), level("START", "https://own.org"), level("START", "no address"), level("web-searcher")] == ["break", "ok", "break", "ok"]


def test_the_settings_are_saved_and_wrong_ones_refused():
    def pipeline(**node):
        return normalize_pipeline({"nodes": [{"agent": PART, **node}], "edges": [["START", PART], [PART, "FINISH"]]})
    saved = pipeline(urls="https://own.org", page_checks=[])
    assert saved["nodes"][0]["urls"] == "https://own.org" and saved["nodes"][0]["page_checks"] == []
    assert validate_pipeline(saved, "lead", [PART]) == []
    assert validate_pipeline(pipeline(page_checks=["cheap"]), "lead", [PART])


def test_the_chosen_pages_are_cleaned_held_and_written_to_a_text_file(squad, monkeypatch):
    """URL Picker -> Clean web page -> a buffer -> Create a file: each page's address, description and text."""
    html = f'<html><title>Tea</title><meta name="description" content="Everything about green tea and caffeine."><body><p>{LONG}</p></body></html>'
    monkeypatch.setattr(web_tools, "_fetch_page", lambda url, client: (url, "html", html))
    boxes = [PART, "clean-web-page", "create-file"]
    monkeypatch.setattr(lo.LeadPattern, "_part_context", lambda self, state, agent, model, item: PartContext(
        ask=lambda *args: '{"pick": ["A", "B"], "skip": ""}', run_tool=lambda name, args: getattr(web_tools, name)(**args)))
    result = squad(boxes, [_buffer(["clean-web-page"], ["create-file"])], edges=[(PART, "clean-web-page")],
                   settings={PART: {"urls": "https://a.org/tea\nhttps://b.org/tea"}})
    assert [task["status"] for task in result.result_payload["exchanges"]] == ["done"] * 3
    (written,) = squad.docs.rglob("*.md")
    text = written.read_text(encoding="utf-8")
    for expected in ("Source: https://a.org/tea", "Source: https://b.org/tea", "Description: Everything about green tea", "25 to 30 years"):
        assert expected in text


@pytest.mark.parametrize("url, hint", [("https://weather.com/", True), ("https://weather.com/today", False)])
def test_a_home_page_without_text_says_what_to_do(url, hint):
    result, _ = _run(url, [_page(url, chars=298, readable=False, free="unknown")])
    assert result.status == "nothing_found" and "298 characters" in result.problems[0]
    assert ("it is a home page" in result.problems[0]) == hint


@pytest.mark.parametrize("target", ["page-reader", "clean-web-page"])
def test_the_next_box_says_that_no_page_passed(squad, monkeypatch, target):
    monkeypatch.setattr(lo.part_api, "run_part", lambda part, task, context: PartResult(part_id="x", status="nothing_found", deliverable=[]))
    for buffers in ([], [_buffer([PART], [target])]):
        result = squad([PART, target], buffers, edges=[(PART, target)], settings={PART: {"urls": "https://own.org"}})
        last = result.result_payload["exchanges"][1]
        assert last["status"] == "failed" and "gave no web addresses" in last["error"]


def test_a_squad_that_ends_without_a_page_is_not_complete(squad, monkeypatch):
    for found in ([], [{"url": "https://own.org", "title": "", "description": ""}]):
        monkeypatch.setattr(lo.part_api, "run_part", lambda part, task, context: PartResult(
            part_id="x", status="success" if found else "nothing_found", deliverable=found))
        states = []
        go = lo.LeadPattern._consolidate
        monkeypatch.setattr(lo.LeadPattern, "_consolidate", lambda self, state: states.append(state) or "Answer.")
        squad([PART], [], settings={PART: {"urls": "https://own.org"}})
        assert states[0].finish_allowed() == bool(found)
        monkeypatch.setattr(lo.LeadPattern, "_consolidate", go)


def test_the_addresses_of_a_web_search_go_to_it_as_one_list(squad, monkeypatch):
    seen = []
    _part_run(monkeypatch, seen)
    monkeypatch.setattr(lo.steps_host, "call_tool", lambda name, args: json.dumps({"results": [
        {"title": "10 days", "url": "https://weather.example/lancaster/tenday"}, {"title": "Today", "url": "https://other.example/lancaster"}]}))
    result = squad(["execute-search-queries", PART], [], edges=[("execute-search-queries", PART)], settings={PART: {"urls": "https://own.org"}})
    assert [row["url"] for row in seen[0]["urls"]] == ["https://weather.example/lancaster/tenday", "https://other.example/lancaster"]
    assert "Used the addresses that came in" in str(result.result_payload["exchanges"][1])


def test_when_nothing_passes_no_address_of_the_lead_is_opened(squad, monkeypatch):
    opened = []
    monkeypatch.setattr(web_tools, "_fetch_page", lambda url, client: opened.append(url))
    monkeypatch.setattr(lo.part_api, "run_part", lambda part, task, context: PartResult(part_id="x", status="nothing_found", deliverable=[]))
    go = lo.LeadPattern._run_conscientia_step
    monkeypatch.setattr(lo.LeadPattern, "_run_conscientia_step", lambda self, state, task: go(self, state, {**task, "task": "Open https://made-up.org"}))
    result = squad([PART, "clean-web-page"], [], edges=[(PART, "clean-web-page")], settings={PART: {"urls": "https://own.org", "requirements": "Official"}})
    last = result.result_payload["exchanges"][1]
    assert last["status"] == "failed" and "gave no web addresses" in last["error"] and opened == []
