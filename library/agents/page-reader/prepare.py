"""Page Reader prepare: fetch the one page (locked to the task's URL) and letter its passages.

This is the agent's own input preparer, the code that used to live in a squad engine. It calls
``find_in_page`` through the context (the live tool in a run, or recorded evidence in Diagnostics) so
the same code builds the options either way.
"""

from __future__ import annotations

import json
import re

from parts import PreparedOptions, options

# Small words that are on almost every page, so searching for them finds nothing useful. These are not the agent's
# options: code drops them from the question before it searches.
WORDS_TO_IGNORE = {
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "what", "is", "are", "was", "were",
    "does", "do", "did", "how", "why", "when", "where", "which", "this", "that", "its", "it", "by",
    "with", "as", "at", "be", "from", "about",
}


def important_words(question: str) -> str:
    """The words of the question that are worth searching for."""
    words = re.findall(r"[A-Za-z0-9]+", question.lower())
    kept = [word for word in words if word not in WORDS_TO_IGNORE and len(word) > 2]
    return ", ".join(dict.fromkeys(kept)) or question.strip()


def prepare(task, context) -> PreparedOptions:
    url = task.need("url")
    raw = context.tool("find_in_page", url=url, terms=important_words(task.question))
    try:
        data = json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        data = {}
    title = str(data.get("title") or "")
    passages = [str(p.get("text")) for p in (data.get("passages") or [])
                if isinstance(p, dict) and p.get("text")]
    return options([{"id": "1", "title": title, "url": url, "passages": passages}],
                   max_groups=1, cap_chars=12_000)
