"""Small helpers the pipeline steps share: settings in the Lead's task, safe workspace paths, and the numbered
passages. Standard library only.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

from .schemas_conscientia_steps import StepInput, StepProblem, StepServices

SCRATCH_FOLDER = "scratch"
ARCHIVE_FOLDER = "archive"
LOG_FOLDER = "logs"
MAX_FILE_BYTES = 1_000_000

PASSAGE_CHARS = 600     # a longer paragraph is split at the end of a sentence
MIN_PASSAGE_CHARS = 40  # a shorter one, such as a heading, goes in front of the paragraph after it
LETTERS = "abcdefghij"

URL_RE = re.compile(r"https?://[^\s\"'<>()\[\]{},]+", re.IGNORECASE)
_BAD_NAME = re.compile(r'[<>:"|?*\x00-\x1f]')  # Windows refuses these in a file name


# --- The Lead's task ------------------------------------------------------------------------------

def settings(step: StepInput, name: str) -> list[str]:
    """The values of the lines "name: value" in the Lead's task, for example "path: reports/tea.md"."""
    found = re.findall(rf"(?im)^[ \t>*-]*{re.escape(name)}[ \t]*[:=][ \t]*(.+)$", step.task)
    return [value.strip().strip("`\"'").strip() for value in found if value.strip()]


def setting(step: StepInput, name: str, default: str = "") -> str:
    return next(iter(settings(step, name)), default)


def urls_in(text: str) -> list[str]:
    return list(dict.fromkeys(url.rstrip(".;:!?") for url in URL_RE.findall(str(text or ""))))


def addresses(step: StepInput) -> list[dict[str, Any]]:
    """The web addresses to open, as records: those of the member before the step, else those in the user's
    request, else those in the Lead's task. When the task names some of them, only these."""
    known = [record for record in step.data if record.get("url")] or [{"url": url} for url in urls_in(step.request)]
    named = urls_in(step.task)
    if not known:
        return [{"url": url} for url in named]
    return [record for record in known if record["url"] in named] or known


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def with_problems(message: str, problems: list[str]) -> str:
    return message + ("\nProblems:\n" + "\n".join(f"- {problem}" for problem in problems) if problems else "")


# --- Files ----------------------------------------------------------------------------------------

def workspace_path(services: StepServices, path: str) -> Path:
    """The full path of a workspace file; "/workspace/" at the start means the workspace folder. Raises
    StepProblem for a path outside the folder."""
    if not services.workspace:
        raise StepProblem("No workspace folder was given to this step.")
    root = Path(services.workspace).resolve()
    clean = str(path or "").strip().replace("\\", "/")
    clean = re.sub(r"^/workspace(/|$)", "", clean)
    if Path(clean).is_absolute():
        target = Path(clean).resolve()
        name = target.relative_to(root).as_posix() if target.is_relative_to(root) else ""
    else:
        target, name = (root / clean).resolve(), clean
    if not target.is_relative_to(root):
        raise StepProblem(f"'{path}' is outside the workspace folder.")
    if target == root:
        raise StepProblem(f"'{path}' is not a file name.")
    if _BAD_NAME.search(name):
        raise StepProblem(f"'{path}' has a character that a file name can't have.")
    return target


def relative(services: StepServices, path: Path) -> str:
    return path.relative_to(Path(services.workspace).resolve()).as_posix()


def free_path(path: Path) -> Path:
    """``path``, or the first name beside it that is not taken: report-2.md, report-3.md, ..."""
    candidate, number = path, 2
    while candidate.exists():
        candidate, number = path.with_name(f"{path.stem}-{number}{path.suffix}"), number + 1
    return candidate


def scratch_folder(services: StepServices) -> str:
    return f"{SCRATCH_FOLDER}/{slug(services.run_id) or 'run'}"


def write_text(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise StepProblem(f"{path.name} could not be written: {exc.strerror or exc}") from exc


def read_text(services: StepServices, name: str) -> tuple[Path, str]:
    path = workspace_path(services, name)
    if not path.is_file():
        raise StepProblem(f"There is no file '{name}' in the workspace folder.")
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise StepProblem(f"'{name}' is larger than {MAX_FILE_BYTES // 1_000_000} MB.")
        return path, path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise StepProblem(f"'{name}' is not a text file.") from None
    except OSError as exc:
        raise StepProblem(f"'{name}' could not be read: {exc.strerror or exc}") from exc


def slug(text: str, limit: int = 60) -> str:
    """Lower-case words joined by hyphens, accents dropped: a file name."""
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return "-".join(re.findall(r"[a-z0-9]+", plain.lower()))[:limit].strip("-")


# --- Passages -------------------------------------------------------------------------------------

def one_line(text: Any) -> str:
    return " ".join(str(text or "").split())


def split_passages(text: str) -> list[str]:
    """Text as passages: its paragraphs, a long one split between sentences and a short one joined to the next."""
    passages: list[str] = []
    waiting = ""
    for paragraph in re.split(r"\n\s*\n", str(text or "").replace("\r\n", "\n")):
        rest = one_line(f"{waiting} {paragraph}")
        waiting = ""
        while len(rest) > PASSAGE_CHARS:
            ends = [match.end() for match in re.finditer(r"[.!?][\"”')\]]*\s", rest[:PASSAGE_CHARS])]
            cut = ends[-1] if ends else rest.rfind(" ", 0, PASSAGE_CHARS)
            cut = cut if cut > 0 else PASSAGE_CHARS
            passages.append(rest[:cut].strip())
            rest = rest[cut:].strip()
        if len(rest) < MIN_PASSAGE_CHARS:
            waiting = rest
        elif rest:
            passages.append(rest)
    if waiting:
        passages.append(waiting)
    return passages


def passage_record(group: int, letter: str, quote: str, source: dict[str, Any]) -> dict[str, Any]:
    """One passage, with the same keys as a part's (parts.blocks.assemble_from_picks)."""
    kept = {key: source[key] for key in ("url", "title", "page", "file_path") if source.get(key)}
    return {"group_id": str(group), "letter": letter, "quote": quote, "url": "", "title": "", "page": "", **kept}


def render_passages(passages: Iterable[dict[str, Any]]) -> str:
    """The numbered list an agent picks from: "1 — Title (p.3) <url>", then "  a) the passage"."""
    lines: list[str] = []
    last = None
    for passage in passages:
        if passage["group_id"] != last:
            last = passage["group_id"]
            head = " ".join(part for part in (
                passage.get("title") or passage.get("file_path") or "",
                f"(p.{passage['page']})" if passage.get("page") else "",
                f"<{passage['url']}>" if passage.get("url") else "") if part)
            lines += [*([""] if lines else []), f"{last} — {head}" if head else str(last)]
        lines.append(f"  {passage['letter']}) {passage['quote']}")
    return "\n".join(lines)
