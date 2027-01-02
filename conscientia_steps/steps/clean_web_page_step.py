"""Clean a web page: opens web addresses and passes on each page's own content, tidied, with its dates and times.

The menus, ads, forms and links around the content go; its headings, lists and tables stay. No model is involved,
so nothing is summed up or reworded.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from html.parser import HTMLParser
from typing import Any

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import addresses, one_line, plural, with_problems
from .fetch_and_parse_url_step import is_html, page_text

STEP_ID = "clean-web-page"
NAME = "Clean web page"
KIND = "input"
INPUT_CONTRACT, OUTPUT_CONTRACT = "url", "text"
READS_REQUEST = "It opens the web addresses in the user's request, so the request has to hold one."
ROLE = ("Conscientia step: opens the web pages the step before it found (or the ones in the user's request) and hands "
        "the next agent their content as tidy text with the dates and times, without menus or ads; name addresses in "
        "the task to open only those")
SUMMARY = ("Conscientia step: opens web pages, removes menus, ads and links, and passes on the content as tidy text "
           "with its headings, lists, dates and times.")
# How much of this step's result the next agent is given. Other results are cut sooner, which would lose most of a page.
CONTEXT_CHARS = 12_000
MAX_PAGES = 10  # as many as the other steps work through
SHORT_PAGE_CHARS = 200  # less than this is often a page that only shows its content in a browser or after signing in

DATES = ("Published", "Updated", "Starts", "Ends")
# Where pages declare their dates: <meta> names, and the keys of their schema.org data (JSON-LD or itemprop).
META = {
    "article:published_time": "Published", "og:published_time": "Published", "datepublished": "Published",
    "parsely-pub-date": "Published", "dc.date.issued": "Published", "dcterms.created": "Published",
    "article:modified_time": "Updated", "og:updated_time": "Updated", "datemodified": "Updated",
    "last-modified": "Updated", "dcterms.modified": "Updated",
}
SCHEMA = {"datepublished": "Published", "datemodified": "Updated", "startdate": "Starts", "enddate": "Ends"}
# Lines that belong to the site and not to the text, when they stand alone.
FURNITURE = re.compile(
    r"(?:advertisement|sponsored|continue reading(?: the main story)?|read more|related(?: articles| stories)?|"
    r"share(?: this)?(?: (?:article|story|page|post))?|skip to (?:main )?content|back to top|sign up|subscribe(?: now)?|"
    r"log in|sign in|print|e-?mail|tweet|loading)[.:…]*", re.IGNORECASE)


class _Dates(HTMLParser):
    """The dates a page declares about itself. The first value of each kind counts, and <meta> wins."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.schema: dict[str, str] = {}
        self.marked: dict[str, str] = {}
        self.times: set[str] = set()  # every <time datetime="..."> of the page
        self.script: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        given = {name: value or "" for name, value in attrs}
        kind = META.get((given.get("property") or given.get("name") or "").lower()) if tag == "meta" else None
        if kind:
            self.meta.setdefault(kind, given.get("content", ""))
        kind = SCHEMA.get(given.get("itemprop", "").lower())
        if kind:
            self.marked.setdefault(kind, given.get("datetime") or given.get("content") or "")
        if tag == "time" and re.match(r"\d{4}-\d\d-\d\d", given.get("datetime", "")):
            self.times.add(given["datetime"])
        if tag == "script" and given.get("type", "").lower() == "application/ld+json":
            self.script = []

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            text, self.script = "".join(self.script), None
            try:
                self._read(json.loads(text, strict=False))
            except (ValueError, RecursionError):
                pass  # broken data on the page: its other dates still count

    def _read(self, data: Any) -> None:
        """Only the top level of the data describes the page: what is nested can be a comment or another article."""
        for item in data if isinstance(data, list) else [data]:
            if not isinstance(item, dict):
                continue
            for key, value in item.items():
                if key.lower() in SCHEMA and isinstance(value, str):
                    self.schema.setdefault(SCHEMA[key.lower()], value)
            if isinstance(item.get("@graph"), list):
                self._read(item["@graph"])


def readable_date(value: str) -> str:
    """2026-03-04T14:30:00Z -> 2026-03-04 14:30 (UTC). A date without a time stays one; other text stays as it is."""
    value = one_line(value)
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return value[:60]
    if not re.search(r"\d[T ]\d", value):
        return f"{moment:%Y-%m-%d}"
    zone = f" ({moment.tzname()})" if moment.tzinfo else ""
    return f"{moment:%Y-%m-%d %H:%M}{zone}"


def page_dates(html: str, url: str = "") -> dict[str, str]:
    """{"Published": ..., "Updated": ..., "Starts": ..., "Ends": ...}, only those the page declares. A page that
    declares none was published on the date in its address (/2026/03/04/), or on the only date it marks as one."""
    parser = _Dates()
    parser.feed(html)
    parser.close()
    found = {**parser.marked, **parser.schema, **{kind: value for kind, value in parser.meta.items() if value.strip()}}
    dates = {kind: readable_date(found[kind]) for kind in DATES if found.get(kind, "").strip()}
    in_url = re.search(r"/((?:19|20)\d\d)/(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])(?:/|$)", url)
    if not dates and in_url:
        dates["Published"] = "{}-{:0>2}-{:0>2}".format(*in_url.groups())
    elif not dates and len(parser.times) == 1:
        dates["Published"] = readable_date(*parser.times)
    return dates


def tidy(text: str, title: str) -> str:
    """The text without site lines ("Advertisement"), a heading that repeats the title, or empty list items.
    Code blocks stay as they are."""
    lines: list[str] = []
    code = False
    for line in text.splitlines():
        fence = line.lstrip().startswith("```")
        if fence or code:
            code = code != fence
            lines.append(line.rstrip())
            continue
        words = one_line(re.sub(r"^\s*(?:#{1,6}|[-*•>])(?:\s+|$)", "", line)).strip("*_ ")
        repeats_title = line.startswith("#") and words.casefold() == title.casefold()
        if (line.strip() and not words) or FURNITURE.fullmatch(words) or repeats_title:
            continue
        indent = re.match(r"\s*(?=[-*+]\s|\d+[.)]\s)", line)  # only a nested list needs its indent
        lines.append((indent.group() if indent else "") + one_line(line))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _page(step: StepInput, record: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """(the page's record for the next member, how many characters of content it has)."""
    url, kind, body = step.services.fetch(record["url"])
    if kind == "pdf":
        raise StepProblem("this is a PDF. Use the Read a PDF step for it.")
    html = str(body)
    title, text, about = "", "", {}
    if is_html(html) and step.services.article is not None:
        title, text, about = step.services.article(html, url)
    if not text.strip():
        plain_title, text = page_text(html)
        title = title or plain_title
    title = one_line(title) or one_line(record.get("title"))
    text = tidy(text, title)
    if not text:
        raise StepProblem("the page has no readable text.")
    dates = page_dates(html, url) if is_html(html) else {}
    head = [f"# {title or url}", f"Source: {url}"]
    head += [f"Site: {one_line(about['site'])}"] if about.get("site") else []
    description = one_line(about.get("description")) or one_line(record.get("description"))
    head += [f"Description: {description}"] if description else []
    head += [f"{label}: {dates[label]}" for label in DATES if label in dates]
    if not dates:  # said, so that an agent does not guess one
        head.append("Published: not declared by the page (look for a date in the text)")
    head.append(f"Read: {datetime.now():%Y-%m-%d %H:%M}")
    return {"text": "\n".join(head) + f"\n\n{text}", "url": url, "title": title,
            **({"description": description} if description else {})}, len(text)


def run(step: StepInput) -> StepOutput:
    wanted = addresses(step)
    if not wanted:
        raise StepProblem("There is no web address to open.")
    if step.services.fetch is None:
        raise StepProblem("Opening web pages is not available here.")
    problems = [f"Only the first {MAX_PAGES} of {len(wanted)} pages were opened."] if len(wanted) > MAX_PAGES else []
    records = []
    for source in wanted[:MAX_PAGES]:
        try:
            record, size = _page(step, source)
        except Exception as exc:
            problems.append(f"{source['url']}: {exc}")
            continue
        if size < SHORT_PAGE_CHARS:
            problems.append(f"{source['url']}: only {size} characters of text were found. The page may need a browser "
                            "or a sign-in to show the rest.")
        records.append(record)
    if not records:
        return StepOutput(False, with_problems("No page could be read.", problems), output_contract=OUTPUT_CONTRACT)
    return StepOutput(True, with_problems(f"Cleaned {plural(len(records), 'web page')}.", problems),
                      "\n\n---\n\n".join(record["text"] for record in records), output_contract=OUTPUT_CONTRACT,
                      data=tuple(records))
