"""Save web pages: downloads each page, takes the readable text out of its HTML and saves it in the scratch folder."""
from __future__ import annotations

import re
from html.parser import HTMLParser

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import (
    addresses, free_path, one_line, plural, relative, scratch_folder, slug, with_problems, workspace_path, write_text,
)

STEP_ID = "fetch-and-parse-url"
NAME = "Save web pages"
KIND = "input"
INPUT_CONTRACT, OUTPUT_CONTRACT = "url", "file_path"
READS_REQUEST = "It opens the web addresses in the user's request, so the request has to hold one."
FOLDER_USE = "Saves the pages in"
ROLE = ("Conscientia step: downloads the web pages the step before it found (or the ones in the user's request) and "
        "saves the text of each as a file in the scratch folder; name addresses in the task to open only those")
SUMMARY = ("Conscientia step: downloads web pages, takes the readable text out of each and saves it as a file in the "
           "scratch folder.")
MAX_PAGES = 10
# What holds no reading text: code, menus, forms and page furniture.
SKIPPED = frozenset("script style noscript template svg nav header footer aside form button select iframe".split())
CODE = frozenset("script style noscript template svg".split())
BLOCKS = frozenset("p div section article main h1 h2 h3 h4 h5 h6 ul ol table blockquote pre figure dl hr".split())
LINES = frozenset("br li tr dt dd figcaption".split())


class _Text(HTMLParser):
    def __init__(self, skipped: frozenset[str]):
        super().__init__(convert_charrefs=True)
        self.skipped, self.inside, self.parts, self.title, self.in_title = skipped, [], [], "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.skipped:
            self.inside.append(tag)
        self.in_title = self.in_title or (tag == "title" and not self.title and not self.inside)
        self.parts.append("\n\n" if tag in BLOCKS else "\n" if tag in LINES else " " if tag in ("td", "th") else "")

    def handle_endtag(self, tag):
        if tag in self.inside:  # closes it, and whatever was left open inside it
            del self.inside[self.inside.index(tag):]
        if tag == "title":
            self.in_title = False
        self.parts.append("\n\n" if tag in BLOCKS else "")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.inside:
            self.parts.append(re.sub(r"\s+", " ", data))


def _clean(text: str) -> str:
    lines = [one_line(line) for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def is_html(text: str) -> bool:
    return bool(re.search(r"<(?:!doctype|html|head|body|div|p|title|h\d|table)\b", text, re.IGNORECASE))


def page_text(html: str) -> tuple[str, str]:
    """(title, readable text) of a page. Text that is not HTML is only tidied."""
    if not is_html(html):
        return "", _clean(html)
    title = text = ""
    for skipped in (SKIPPED, CODE):  # a page built entirely inside a form or header still gives its text
        parser = _Text(skipped)
        parser.feed(html)
        parser.close()
        title, text = one_line(parser.title), _clean("".join(parser.parts))
        if text:
            break
    return title, text


def run(step: StepInput) -> StepOutput:
    wanted = addresses(step)
    if not wanted:
        raise StepProblem("There is no web address to open.")
    if step.services.fetch is None:
        raise StepProblem("Opening web pages is not available here.")
    folder = scratch_folder(step.services)
    problems = [f"Only the first {MAX_PAGES} of {len(wanted)} pages were opened."] if len(wanted) > MAX_PAGES else []
    records = []
    for record in wanted[:MAX_PAGES]:
        url = record["url"]
        try:
            final_url, kind, body = step.services.fetch(url)
        except Exception as exc:
            problems.append(f"{url}: {exc}")
            continue
        if kind == "pdf":
            problems.append(f"{url}: this is a PDF. Use the Read a PDF step for it.")
            continue
        title, text = page_text(str(body))
        if not text:
            problems.append(f"{url}: the page has no readable text.")
            continue
        title = title or one_line(record.get("title"))
        name = slug(title) or slug(re.sub(r"^https?://(www\.)?", "", final_url)) or "page"
        path = free_path(workspace_path(step.services, f"{folder}/{name}.txt"))
        write_text(path, text)
        records.append({"file_path": relative(step.services, path), "url": final_url, "title": title, "chars": len(text)})
    if not records:
        return StepOutput(False, with_problems("No page could be saved.", problems), output_contract=OUTPUT_CONTRACT)
    text = "\n".join(f"{record['file_path']}  ({record['chars']} characters from {record['url']})" for record in records)
    return StepOutput(True, with_problems(f"Saved the text of {plural(len(records), 'web page')}.", problems), text,
                      output_contract=OUTPUT_CONTRACT, data=tuple(records))
