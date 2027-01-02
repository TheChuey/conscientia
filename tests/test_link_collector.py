"""Link Collector's own code: which of a page's links the agent is shown, in what order and with what text."""

from __future__ import annotations

import json

import pytest

from parts import PartContext, PartTask, load_part, run_part
from tools import web_tools

PAGE = "https://nodejs.org/learn"
MENU = [("", "/"), ("About Node.js", "/about"), ("Blog", "/blog")]


@pytest.fixture
def collect(monkeypatch):
    """Run the part on a page with these (text, address) links; the stand-in agent picks links with a word."""
    def run(links, question, pick):
        html = "".join(f'<a href="{href}">{text}</a>' for text, href in links)
        doc = {"url": PAGE, "title": "Learn", "pages": None, "links": web_tools._links(html, PAGE)}
        monkeypatch.setattr(web_tools, "_open_doc", lambda url: doc)
        asked = []

        def ask(system, user, schema):
            shown = user.split("Options:\n")[1].splitlines()
            asked.append(shown)
            letters = [line[0] for line in shown if pick in line]
            return json.dumps({"pick": letters, "skip": "" if letters else "off-topic"})

        context = PartContext(ask=ask, run_tool=lambda name, args: getattr(web_tools, name)(**args))
        return run_part(load_part("link-collector"), PartTask(question, {"url": PAGE}), context), asked
    return run


def test_a_link_far_down_a_long_page_is_shown_first(collect):
    links = MENU + [(f"Node.js topic {n}", f"/learn/topic-{n}") for n in range(100)] + [("Debugging Node.js", "/learn/debugging")]
    result, asked = collect(links, "How do I debug a Node.js app?", "Debugging")
    assert asked[0][0] == "A) Debugging Node.js (/learn/debugging)"
    assert [link["url"] for link in result.deliverable] == ["https://nodejs.org/learn/debugging"]
    assert result.problems == ["The agent was shown 40 of the page's 104 links."]


def test_a_link_that_uses_other_words_is_still_shown(collect):
    result, _ = collect(MENU + [("Node.js Releases", "/about/releases")], "Where can I find old versions?", "Releases")
    assert result.status == "success" and result.problems == []


def test_the_agent_reads_where_a_link_goes(collect):
    links = [("Read more", "/learn/reading%20files"), ("Read more", "https://example.org/shop/"), ("", "/learn/streams")]
    _, asked = collect(links, "How do I open files?", "nothing")
    assert sorted(line[3:] for line in asked[0]) == ["/learn/streams", "Read more (/learn/reading files)",
                                                      "Read more (example.org/shop)"]


def test_matching_links_that_were_not_shown_are_never_nothing_found(collect):
    result, _ = collect([(f"Debug guide {n}", f"/d/{n}") for n in range(45)], "How do I debug?", "nothing")
    assert result.status == "error" and "5 passages were not read" in " ".join(result.problems)


def test_nothing_on_a_long_page_is_nothing_found_and_says_how_much_was_shown(collect):
    result, _ = collect([(f"Topic {n}", f"/t/{n}") for n in range(60)], "measles incubation period", "nothing")
    assert result.status == "nothing_found" and "40 of the page's 60 links" in result.problems[0]


def test_page_links_matches_the_start_of_words(collect, monkeypatch):
    doc = {"url": PAGE, "title": "", "pages": None, "links": [
        {"text": "Thresholds", "url": "https://x.org/a", "kind": "page"},
        {"text": "Old", "url": "https://x.org/b", "kind": "page"},
        {"text": "Older versions", "url": "https://x.org/c", "kind": "page"}]}
    monkeypatch.setattr(web_tools, "_open_doc", lambda url: doc)
    found = json.loads(web_tools.page_links(PAGE, "old, version"))
    assert [link["text"] for link in found["links"]] == ["Older versions", "Old"]
