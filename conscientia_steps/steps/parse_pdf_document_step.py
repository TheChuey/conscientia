"""Read a PDF: the text of a PDF, from the web or the workspace folder, page by page."""
from __future__ import annotations

import re

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import (
    LETTERS, addresses, passage_record, plural, render_passages, settings, split_passages, with_problems, workspace_path,
)

STEP_ID = "parse-pdf-document"
NAME = "Read a PDF"
KIND = "input"
INPUT_CONTRACT, OUTPUT_CONTRACT = "pdf_url", "passages"
ALSO_TAKES = ("file_path",)
READS_REQUEST = "It opens the PDF addresses in the user's request, so the request has to hold one."
FOLDER_USE = "Reads PDFs from"
ROLE = ("Conscientia step: reads the PDFs the step before it found (or the ones in the user's request) page by page and "
        "returns their passages with the page numbers; for a PDF in the workspace folder write 'path: <file>' in the task")
SUMMARY = ("Conscientia step: reads a PDF from the web or the workspace folder page by page and passes on its "
           "passages with their page numbers.")
MAX_PDFS = 5
MAX_PDF_BYTES = 25_000_000


def normalise_page(raw: str) -> str:
    """A page's text with words split over two lines joined again, and lines joined into paragraphs."""
    text = re.sub(r"(\w)[-\u00ad\u2010]\n(?=[a-z])", r"\1", raw.replace("\r\n", "\n").replace("\u00a0", " "))
    return re.sub(r"[ \t]*(?<!\n)\n(?!\s*\n)[ \t]*", " ", text).strip()


def _bytes(step: StepInput, record: dict) -> bytes:
    if record.get("url"):
        if step.services.fetch is None:
            raise StepProblem("opening web addresses is not available here")
        _, kind, body = step.services.fetch(record["url"])
        if kind != "pdf":
            raise StepProblem("this is a web page, not a PDF")
        return body
    path = workspace_path(step.services, record["file_path"])
    if not path.is_file():
        raise StepProblem("there is no such file in the workspace folder")
    if path.stat().st_size > MAX_PDF_BYTES:
        raise StepProblem(f"the PDF is larger than {MAX_PDF_BYTES // 1_000_000} MB")
    return path.read_bytes()


def run(step: StepInput) -> StepOutput:
    files = [{"file_path": path} for path in settings(step, "path")]
    if not files and step.input_contract == "file_path":
        files = [{"file_path": record["file_path"]} for record in step.data if record.get("file_path")]
    wanted = files or addresses(step)
    if not wanted:
        raise StepProblem("There is no PDF to read.")
    if step.services.pdf_pages is None:
        raise StepProblem("Reading PDFs is not available here.")
    problems = [f"Only the first {MAX_PDFS} of {len(wanted)} PDFs were read."] if len(wanted) > MAX_PDFS else []
    records: list[dict] = []
    group = pages_read = 0
    for source in wanted[:MAX_PDFS]:
        where = source.get("url") or source["file_path"]
        try:
            title, pages = step.services.pdf_pages(_bytes(step, source))
        except Exception as exc:
            problems.append(f"{where}: {exc}")
            continue
        for number, raw in enumerate(pages, 1):
            passages = split_passages(normalise_page(raw))
            pages_read += bool(passages)
            for index, quote in enumerate(passages):
                group += index % len(LETTERS) == 0
                records.append(passage_record(group, LETTERS[index % len(LETTERS)], quote,
                                              {**source, "title": title or source.get("title"), "page": str(number)}))
    if not records:
        return StepOutput(False, with_problems("No PDF could be read.", problems), output_contract=OUTPUT_CONTRACT)
    return StepOutput(True, with_problems(f"Read {plural(len(records), 'passage')} from {plural(pages_read, 'page')}.",
                                          problems),
                      render_passages(records), output_contract=OUTPUT_CONTRACT, data=tuple(records))
