from __future__ import annotations

import json
import re
from urllib.parse import unquote, urlparse

from parts import PreparedOptions, options

# Small words that are on almost every page, so searching for them finds nothing useful. These are not the agent's
# options: code drops them from the question before it searches.
WORDS_TO_IGNORE = {"the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "what", "is", "are", "how",
                   "why", "when", "where", "which", "this", "that", "its", "it", "by", "with", "as", "at"}

MAX_LINKS = 40      # the agent reads them 10 at a time
FEW = 10            # with fewer links than this that share a word with the question, the others are shown too
MAX_ADDRESS = 100   # the end of a long address says the most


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


def _search_words(question, url):
    """The question's words, without the site's own name: on nodejs.org, "node" is in almost every link. A last "s"
    is dropped, because the search looks for how words start: "version" finds "versions" too."""
    words = important_words(question).split(", ")
    site = re.sub(r"[^a-z0-9]", "", urlparse(url).netloc.lower())
    kept = [w for w in words if w not in site] or words
    return ", ".join(w[:-1] if w.endswith("s") and len(w) > 3 else w for w in kept)


def _shown(link, page_url):
    """What the agent reads for one link: its text, and where it goes, because "Read more" alone says nothing."""
    address = urlparse(link["url"])
    here = address.netloc == urlparse(page_url).netloc
    goes_to = unquote(("" if here else address.netloc) + address.path).rstrip("/") or "/"
    text = str(link.get("text") or "").strip()
    return f"{text} ({goes_to[-MAX_ADDRESS:]})" if text else goes_to[-MAX_ADDRESS:]


def prepare(task, context) -> PreparedOptions:
    """List the links on the one page (locked to the task URL) that share words with the question, best first.
    When only a few do, the page's other links come after them: a link that fits can use different words."""
    url = task.need("url")
    matching = _load(context.tool("page_links", url=url, contains=_search_words(task.question, url)))
    every = _load(context.tool("page_links", url=url, contains=""))
    listed = matching.get("links") or []
    if len(listed) < FEW:
        listed = [*listed, *(every.get("links") or [])]
    links = {link["url"]: link for link in listed if isinstance(link, dict) and link.get("url")}
    shown = list(links.values())[:MAX_LINKS]
    found = options([{"url": link["url"], "title": str(link.get("text") or _shown(link, url)),
                      "passages": [_shown(link, url)]} for link in shown],
                    max_groups=MAX_LINKS, cap_chars=MAX_LINKS * 300)
    found.left_out += max(0, int(matching.get("total") or 0) - len(shown))  # these could hold the answer
    total = int(every.get("total") or 0)
    if total > len(shown):
        found.note = f"The agent was shown {len(shown)} of the page's {total} links."
    return found
