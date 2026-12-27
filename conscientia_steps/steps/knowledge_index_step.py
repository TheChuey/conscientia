"""Add to knowledge: puts passages or documents in the squad's knowledge branch, so later runs can search them."""
from __future__ import annotations

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import plural, read_text, setting, slug, with_problems

STEP_ID = "knowledge-index"
NAME = "Add to knowledge"
KIND = "output"
INPUT_CONTRACT, OUTPUT_CONTRACT = "passages", "document_id"
ALSO_TAKES = ("verified_quote", "text", "file_path")
FOLDER_USE = "Reads files from"
ROLE = ("Conscientia step: adds the latest passages, text or files to the squad's knowledge branch, one document for each "
        "source; a short task such as 'Add this to the knowledge base' is enough")
SUMMARY = ("Conscientia step: adds the latest passages, text or files to the squad's knowledge branch, one document "
           "for each source, so later runs can search them.")


def _documents(step: StepInput, problems: list[str]) -> dict[str, dict]:
    """The records of one source together: {source: {"title", "parts"}}."""
    documents: dict[str, dict] = {}
    for record in step.data:
        text = str(record.get("quote") or record.get("text") or "").strip()
        if not text and record.get("file_path"):
            try:
                _, text = read_text(step.services, record["file_path"])
            except StepProblem as exc:
                problems.append(str(exc))
                continue
        if not text.strip():
            continue
        source = record.get("url") or record.get("file_path") or record.get("title") or ""
        title = setting(step, "title") or record.get("title") or source or slug(step.request) or "note"
        document = documents.setdefault(source, {"title": str(title), "parts": [f"Source: {source}"] if source else []})
        document["parts"].append(f"(p.{record['page']}) {text}" if record.get("page") else text)
    return documents


def run(step: StepInput) -> StepOutput:
    problems: list[str] = []
    documents = _documents(step, problems)
    if not documents:
        return StepOutput(False, with_problems("There is nothing to add to the knowledge base yet.", problems),
                          output_contract=OUTPUT_CONTRACT)
    if step.services.index is None:
        raise StepProblem("The knowledge base is not available here.")
    records, used = [], set()
    for source, document in documents.items():
        title, number = document["title"], 2
        while title in used:  # two sources with one title stay two documents
            title, number = f"{document['title']} ({number})", number + 1
        used.add(title)
        try:
            document_id = step.services.index(title, "\n\n".join(document["parts"]))
        except Exception as exc:
            problems.append(f"{title}: {exc}")
            continue
        records.append({"document_id": document_id, "title": title, "url": source if source.startswith("http") else ""})
    message = with_problems(f"Added {plural(len(records), 'document')} to the knowledge base."
                            + "".join(f"\n{record['document_id']}" for record in records), problems)
    return StepOutput(bool(records), message, output_contract=OUTPUT_CONTRACT, data=tuple(records))
