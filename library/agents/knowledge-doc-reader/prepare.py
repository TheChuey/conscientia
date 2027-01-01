from __future__ import annotations

import json

from parts import PreparedOptions, options, split_passages


def _load(raw):
    try:
        return json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        return {}


def prepare(task, context) -> PreparedOptions:
    """Read the one document (locked to its path) and split its text into passages."""
    doc = task.need("document_id", "document_path")
    branch = str(task.input.get("branch") or task.input.get("knowledge_branch_id") or "").strip()
    data = _load(context.tool("read_knowledge_branch_document", document_path=doc, knowledge_branch_id=branch))
    return options([{"id": "1", "title": doc, "passages": split_passages(data.get("content"))}],
                   max_groups=1, cap_chars=60_000)
