"""Search the web: runs every planned search string and returns the addresses found, each one once."""
from __future__ import annotations

import re
from itertools import zip_longest
from typing import Any

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import one_line, with_problems

STEP_ID = "execute-search-queries"
NAME = "Run web searches"
KIND = "input"
INPUT_CONTRACT, OUTPUT_CONTRACT = "queries", "urls"
READS_TASK = "It searches the web for each line the Lead writes in the task."
ROLE = ("Conscientia step: searches the web for each search string and returns the web addresses found; write the "
        "search strings in the task, one on each line and nothing else")
SUMMARY = ("Conscientia step: searches the web for each search string, one on each line, and passes on the web "
           "addresses found, each one once.")
MAX_QUERIES = 5
MAX_URLS = 10  # as many as a part or step after this one works through
QUERY_CHARS = 200


def planned(step: StepInput) -> list[str]:
    values = [record.get("query") or record.get("text") or "" for record in step.data]
    lines = "\n".join(map(str, values)).splitlines() if any(values) else step.task.splitlines()
    cleaned = (re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip().strip("\"“”") for line in lines)
    # A line that ends in a colon introduces the list; it is not a search.
    return list(dict.fromkeys(one_line(line)[:QUERY_CHARS] for line in cleaned if line and not line.endswith(":")))


def address_key(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url.split("#")[0], flags=re.IGNORECASE).rstrip("/").lower()


def run(step: StepInput) -> StepOutput:
    queries = planned(step)
    if not queries:
        raise StepProblem("There is nothing to search for. Write the search strings in the task, one on each line.")
    if step.services.search is None:
        raise StepProblem("Web search is not available here.")
    problems = [f"Only the first {MAX_QUERIES} of {len(queries)} searches were run."] if len(queries) > MAX_QUERIES else []
    found: list[list[dict[str, Any]]] = []
    for query in queries[:MAX_QUERIES]:
        try:
            results = [{"url": str(item["url"]), "title": one_line(item.get("title")), "query": query}
                       for item in step.services.search(query) if item.get("url")]
        except Exception as exc:
            problems.append(f"The search '{query}' failed: {exc}")
            continue
        if not results:
            problems.append(f"The search '{query}' found nothing.")
        found.append(results)
    # Every search's first result, then every second one, so the cap never drops a whole search.
    unique: dict[str, dict[str, Any]] = {}
    for row in zip_longest(*found):
        for record in filter(None, row):
            unique.setdefault(address_key(record["url"]), record)
    records = tuple(unique.values())[:MAX_URLS]
    if not records:
        return StepOutput(False, with_problems("The searches found no web addresses.", problems),
                          output_contract=OUTPUT_CONTRACT)
    message = f"Web addresses found: {len(records)}."
    text = "\n".join(f"{number}. {record['title'] or record['url']}\n   {record['url']}"
                     for number, record in enumerate(records, 1))
    return StepOutput(True, with_problems(message, problems), text, output_contract=OUTPUT_CONTRACT, data=records)
