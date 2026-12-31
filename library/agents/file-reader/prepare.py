from __future__ import annotations

import json

from parts import PreparedOptions, options, split_passages


def _load(raw):
    try:
        return json.loads(raw) if raw else {}
    except (ValueError, TypeError):
        return {}


def prepare(task, context) -> PreparedOptions:
    """Read the one file (locked to its path) and split its text into passages."""
    path = task.need("file_path", "path")
    data = _load(context.tool("read_file", path=path))
    return options([{"id": "1", "title": path, "passages": split_passages(data.get("content"))}],
                   max_groups=1, cap_chars=60_000)
