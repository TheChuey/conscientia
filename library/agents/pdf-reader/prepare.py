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
    """Search the one PDF (locked to its URL) and group matching passages by page."""
    url = task.need("pdf_url", "url")
    data = _load(context.tool("find_in_pdf", url=url, terms=important_words(task.question)))
    title = str(data.get("title") or "")
    by_page = {}
    for found in data.get("found") or []:
        if not isinstance(found, dict) or not found.get("text"):
            continue
        by_page.setdefault(str(found.get("page") or ""), []).append(str(found["text"]))
    groups = [{"id": str(i + 1), "title": title, "url": url, "page": page, "passages": texts}
              for i, (page, texts) in enumerate(by_page.items())]
    return options(groups, max_groups=10, cap_chars=12000)
