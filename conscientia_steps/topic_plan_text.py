"""The TOPIC PLAN text format: reading a plan back as data, and the exact calls that search one source.

The Research Squad reads the plans that earlier Topic Explorer runs wrote (a run's result, a Manager handoff or
text in the request), and builds the one-subtopic plan of a plain request with the same calls. Standard
library only.
"""
from __future__ import annotations

import re
from typing import Any

SEARCH_RESULTS = "6"
LOOKUP_RESULTS = "5"
KNOWLEDGE_RESULTS = 5


def assignments(source_id: str, phrase: str, pdf: bool = False) -> list[dict[str, Any]]:
    """The exact tool calls that search one source for a phrase, from its id: a site that offers PDFs
    also gets a search for its PDFs."""
    kind, _, target = source_id.partition(":")
    if kind == "lookup":
        calls = [("factual_lookup", {"query": phrase, "source": target, "max_results": LOOKUP_RESULTS})]
    elif kind == "site":
        calls = [("internet_Search_URL_finder", {"search_term": f"{phrase} site:{target}", "search": "general",
                                                 "max_results": SEARCH_RESULTS})]
        if pdf:
            calls.append(("internet_Search_URL_finder", {"search_term": f"{phrase} filetype:pdf site:{target}",
                                                         "search": "general", "max_results": SEARCH_RESULTS}))
    elif kind == "knowledge":
        calls = [("search_knowledge_branch", {"query": phrase, "knowledge_branch_id": target, "top_k": KNOWLEDGE_RESULTS})]
    else:
        calls = [("internet_Search_URL_finder", {"search_term": phrase, "search": target or "general",
                                                 "max_results": SEARCH_RESULTS})]
    return [{"source": source_id, "tool": name, "args": args} for name, args in calls]


def call_text(call: dict[str, Any]) -> str:
    args = ", ".join(f'{key}="{value}"' if isinstance(value, str) else f"{key}={value}"
                     for key, value in (call.get("args") or {}).items())
    return f"{call.get('tool')}({args})"


PLAN_TITLE = "TOPIC PLAN:"
DETAIL_TITLE = "--- Full detail ---"
_PLAN_START = re.compile(rf"(?m)^{re.escape(PLAN_TITLE)}")
_HEAD_SUB = re.compile(r'^(S\d+\.\d+) \[([^\]]*)\] "(.*?)" \((R\d+): (.*)\)$')
_HEAD_SEARCH = re.compile(r"^\s+search: (.*)$")
_DETAIL_SUB = re.compile(r'^(S\d+\.\d+) "(.*)"$')
_CALL = re.compile(r"^- (\S+?): (\w+)\((.*)\)$")
_ARG = re.compile(r'(\w+)=(?:"([^"]*)"|([^,\s)]+))')
_URL = re.compile(r"^((?:S\d+\.\d+)(?:, S\d+\.\d+)*) (https?://\S+)\s+\((.*)\)$")
_BACKGROUND = re.compile(r"^Background: (https?://\S+) \(Wikipedia: (.*)\)$")
_SOURCE_ABOUT = re.compile(r"^- (\S+?): (.*)$")
_DEFAULTED = " (its first candidates: none was chosen)"


def _call_args(text: str) -> dict[str, Any]:
    args: dict[str, Any] = {}
    for key, quoted, bare in _ARG.findall(text):
        args[key] = quoted if not bare else (int(bare) if bare.isdigit() else bare)
    return args


def _url_line(line: str, plan: dict[str, Any]) -> bool:
    """Read one SUGGESTED URLS line into plan["urls"] / plan["background"]; False when it is not one."""
    found = _BACKGROUND.match(line)
    if found:
        plan["background"] = {"url": found.group(1), "title": found.group(2)}
        return True
    found = _URL.match(line)
    if found:
        url = found.group(2)
        ids = found.group(1).split(", ")
        known = next((item for item in plan["urls"] if item["url"] == url), None)
        if known is None:
            plan["urls"].append({"url": url, "subtopics": ids, "label": found.group(3)})
        else:
            known["subtopics"] += [sid for sid in ids if sid not in known["subtopics"]]
        return True
    return False


def _head_lines(lines: list[str], plan: dict[str, Any], head: dict[str, dict[str, Any]]) -> None:
    current = None
    in_urls = False
    for line in lines:
        if line.startswith(PLAN_TITLE):
            topic, _, anchor = line[len(PLAN_TITLE):].partition(" | anchor: ")
            plan["topic"], plan["anchor"] = topic.strip(), anchor.strip()
        elif line.startswith("Readings: "):
            for part in re.split(r";\s(?=R\d+\s)", line[len("Readings: "):]):
                rid, _, text = part.strip().partition(" ")
                if re.fullmatch(r"R\d+", rid):
                    plan["readings"].append({"id": rid, "text": text.strip()})
        elif line.startswith(("Key terms: ", "Exclude: ")):
            for part in line.split(" | "):
                name, _, values = part.partition(": ")
                key = "terms" if name == "Key terms" else "exclude" if name == "Exclude" else ""
                if key:
                    plan[key] = [value.strip() for value in values.split("; ") if value.strip()]
        elif line.startswith("Never use: "):
            plan["never_use"] = [d.strip() for d in line[len("Never use: "):].split(",") if d.strip()]
        elif line.startswith("SUGGESTED URLS"):
            in_urls = True
        elif in_urls and _url_line(line, plan):
            continue
        elif _HEAD_SUB.match(line):
            sid, category, phrase, reading, title = _HEAD_SUB.match(line).groups()
            current = head.setdefault(sid, {"id": sid})
            current.update({"category": category, "phrase": phrase, "reading": reading, "title": title})
        elif current is not None and _HEAD_SEARCH.match(line):
            text = _HEAD_SEARCH.match(line).group(1).replace(_DEFAULTED, "").strip()
            ids = [] if text == "no sources" else [part.strip() for part in text.split(", ") if part.strip()]
            current["sources"] = [i.removesuffix(" (PDF)") for i in ids]
            current["pdf"] = [i.removesuffix(" (PDF)") for i in ids if i.endswith(" (PDF)")]


def _detail_lines(lines: list[str], plan: dict[str, Any], detail: dict[str, dict[str, Any]]) -> None:
    section, current = "", None
    for line in lines:
        if line.startswith("Exact calls for each subtopic"):
            section = "calls"
        elif line.startswith("SUGGESTED URLS"):
            section = "urls"
        elif line.startswith("Sources used:"):
            section = "sources"
        elif section == "calls" and _DETAIL_SUB.match(line):
            sid, phrase = _DETAIL_SUB.match(line).groups()
            current = detail.setdefault(sid, {"id": sid, "phrase": phrase, "calls": []})
        elif section == "calls" and current is not None and _CALL.match(line):
            source, tool, args = _CALL.match(line).groups()
            current["calls"].append({"source": source, "tool": tool, "args": _call_args(args),
                                     "text": f"{tool}({args})"})
        elif section == "urls":
            _url_line(line, plan)
        elif section == "sources" and _SOURCE_ABOUT.match(line):
            source, about = _SOURCE_ABOUT.match(line).groups()
            plan["about"][source] = about


def parse(text: Any) -> dict[str, Any] | None:
    """A TOPIC PLAN text as data, or None when the text holds no plan:
    {topic, anchor, readings:[{id, text}], terms, exclude, never_use, background:{url, title}|None,
     urls:[{url, subtopics, label}], about:{source id: what it is},
     subtopics:[{id, reading, category, phrase, title, sources, pdf, calls:[{source, tool, args, text}],
                 urls:[{url, label}]}]}"""
    found = _PLAN_START.search(str(text or ""))  # at a line's start: a Markdown summary of a plan is not one
    if found is None:
        return None
    head_text, _, detail_text = str(text)[found.start():].partition(DETAIL_TITLE)
    plan: dict[str, Any] = {"topic": "", "anchor": "", "readings": [], "terms": [], "exclude": [], "never_use": [],
                            "background": None, "urls": [], "about": {}, "subtopics": []}
    head: dict[str, dict[str, Any]] = {}
    detail: dict[str, dict[str, Any]] = {}
    _head_lines(head_text.splitlines(), plan, head)
    head_urls = plan["urls"]
    plan["urls"] = []
    _detail_lines(detail_text.splitlines(), plan, detail)
    if not plan["urls"]:  # no Full detail (a cut text): the head's first URL of each subtopic
        plan["urls"] = head_urls
    for sid in list(detail) + [sid for sid in head if sid not in detail]:
        sub = {"id": sid, "reading": "", "category": "", "phrase": "", "title": "", "sources": [], "pdf": [],
               "calls": [], **head.get(sid, {}), **detail.get(sid, {})}
        sub["phrase"] = (detail.get(sid) or {}).get("phrase") or (head.get(sid) or {}).get("phrase", "")
        if not sub["sources"]:
            sub["sources"] = list(dict.fromkeys(call["source"] for call in sub["calls"]))
        if not sub["calls"]:
            sub["calls"] = [{**call, "text": call_text(call)} for source in sub["sources"]
                            for call in assignments(source, sub["phrase"], source in sub["pdf"])]
        sub["urls"] = [{"url": item["url"], "label": item["label"]} for item in plan["urls"] if sid in item["subtopics"]]
        plan["subtopics"].append(sub)
    return plan if plan["subtopics"] else None
