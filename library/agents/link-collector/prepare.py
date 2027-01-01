from __future__ import annotations

import json
import re

from parts import PreparedOptions, options

# Small words that are on almost every page, so searching for them finds nothing useful. These are not the agent's
# options: code drops them from the question before it searches.
WORDS_TO_IGNORE = {"the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "what", "is", "are", "how",
                   "why", "when", "where", "which", "this", "that", "its", "it", "by", "with", "as", "at"}


def _load(raw):
    try:
        return json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        return {}


def important_words(question):
    """The words of the question that are worth searching for."""
    words = re.findall(r"[A-Za-z0-9]+", str(question or "").lower())
    kept = [w for w in words if w not in WORDS_TO_IGNORE and len(w) > 2]
    return ", ".join(dict.fromkeys(kept)) or str(question or "").strip()


def prepare(task, context) -> PreparedOptions:
    """List the links on the one page (locked to the task URL); each link is its own group."""
    url = task.need("url")
    data = _load(context.tool("page_links", url=url, contains=important_words(task.question)))
    groups = []
    for link in data.get("links") or []:
        if not isinstance(link, dict) or not link.get("url"):
            continue
        text = str(link.get("text") or link.get("url"))
        groups.append({"url": link["url"], "title": text, "passages": [text]})
    return options(groups, max_groups=10, cap_chars=6000)
