"""URL Picker prepare: open and check every address of a list, and offer the pages that pass."""

from __future__ import annotations

import json
from urllib.parse import urlparse

from parts import PartBlocked, PreparedOptions, address_list, options

MAX_PAGES = 40
CHECKS = ("free", "readable")   # both are on unless the box turns one off
NAMED = 10                      # how many removed pages the result names


def _short(url):
    address = urlparse(url)
    return (address.netloc.removeprefix("www.") + address.path.rstrip("/"))[:100]


def _why_not(page, checks):
    """Why a page is not offered to the agent, or ""."""
    if "free" in checks and page["free"] == "no":
        return f"not free: {page['free_why']}"
    if "readable" in checks and not page["readable"]:
        home = ", and it is a home page: list the page with the content, or put a search before this part"
        if page["opened"]:
            return f"has almost no text ({page['chars']} characters" + (home if urlparse(page["url"]).path in ("", "/") else "") + ")"
        return f"could not be opened: {page.get('reason') or 'not checked'}"
    return ""


def _shown(row, page):
    """What the agent reads for one page: the note beside its address, then what code found."""
    title = page.get("title") or row["title"]
    facts = [f"{title} ({_short(row['url'])})" if title else _short(row["url"])]
    if row["note"]:
        facts.append(f"Note: {row['note']}")
    facts.append(f"Free: {page['free']}")
    facts.append(f"Text: {page['chars']:,} characters" if page["opened"] else "Could not be opened")
    if page.get("official"):
        facts.append("Government, university or international organization")
    facts += [f"{name}: {page[key]}" for name, key in (("Author", "author"), ("Date", "date"), ("Site", "site")) if page.get(key)]
    if page.get("description"):
        facts.append(f'About: "{page["description"]}"')
    return ". ".join(facts)


def prepare(task, context) -> PreparedOptions:
    rows = address_list(task.input.get("urls"))
    if not rows:
        raise PartBlocked("the input 'urls' is missing: it needs at least one web address")
    given = task.input.get("checks")
    checks = CHECKS if given is None else given
    shown, skipped = rows[:MAX_PAGES], len(rows) - MAX_PAGES
    data = json.loads(context.tool("check_web_pages", urls=[row["url"] for row in shown]) or "{}")
    found = {page["url"]: page for page in data.get("pages") or []}
    pages = [(row, found.get(row["url"]) or {"opened": False, "readable": False, "free": "unknown"}) for row in shown]
    if not any(page["opened"] for _, page in pages):
        raise PartBlocked("none of the pages could be opened: " + "; ".join(
            f"{_short(row['url'])} ({page.get('reason') or 'not checked'})" for row, page in pages[:NAMED]))
    removed = [f"{_short(row['url'])} ({why})" for row, page in pages if (why := _why_not(page, checks))]
    kept = [(row, page) for row, page in pages if not _why_not(page, checks)]
    prepared = options([{"url": row["url"], "title": page.get("title") or row["title"] or _short(row["url"]),
                         "passages": [_shown(row, page)]} for row, page in kept], max_groups=MAX_PAGES, cap_chars=MAX_PAGES * 1_200)
    context.extras["about"] = {row["url"]: page.get("description") or "" for row, page in kept}
    notes = []
    if skipped > 0:
        notes.append(f"Only the first {MAX_PAGES} of {len(rows)} addresses were checked.")
    if removed:
        more = f"; and {len(removed) - NAMED} more" if len(removed) > NAMED else ""
        notes.append(f"{len(removed)} of {len(shown)} pages removed: {'; '.join(removed[:NAMED])}{more}.")
    prepared.note = " ".join(notes)
    return prepared
