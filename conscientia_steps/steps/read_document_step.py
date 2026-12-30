"""Read a document in full: text, PDF or Office files, as formatted text with each file's metadata.

What it reads, in order: the files a step before it chose (file paths), or files the Lead names in the task
(``path: <file>``), or — when neither is given — every readable document in its own folder (the box's "Reads
documents from" folder). So setting that folder in the builder is enough: it reads what is in it. Unlike
"Read a file" (text only) and "Read a PDF" (passages), it reads whole documents of any supported kind and
hands the next agent their full text, each file a labeled section with a metadata header. No model is
involved, so it works whether or not an agent uses a tool. The extraction (Docling for PDF/DOCX/PPTX/XLSX, plus
the metadata header) is the host's ``services.read_document``; this step gathers the files and joins blocks.
"""
from __future__ import annotations

from pathlib import Path

from ..schemas_conscientia_steps import StepInput, StepOutput, StepProblem
from ..step_support import plural, setting, settings, with_problems

STEP_ID = "read-document"
NAME = "Read a document"
KIND = "input"
INPUT_CONTRACT, OUTPUT_CONTRACT = "file_path", "text"
READS_TASK = "It reads the documents in its folder; the task may also name specific files with 'path: <file>'."
FOLDER_USE = "Reads documents from"
ROLE = ("Conscientia step: reads in full the documents in its own folder (the 'Reads documents from' folder), or the "
        "files a step before it chose, and hands the next agent their text — each file a section with its name, type "
        "and metadata. Reads text, PDF, Word, PowerPoint and Excel files; images, video and other non-text files are skipped.")
SUMMARY = ("Conscientia step: reads every readable document in its folder (or the files a step before it gave) in full "
           "and passes them on as formatted text, each file a labeled section with its metadata.")
DEFAULT_MAX_FILES = 5
CONTEXT_CHARS = 20_000  # the next agent is given this much of the text, unless its box says otherwise
CAP_RANGE = (1, 25)  # how many files one box may read: its "Max files to read" field (node max_files), else the default

# Extensions ``read_document`` cannot turn into text: skipped when reading a whole folder, so a mixed folder
# (images, video, shortcuts, archives) does not fail the step.
SKIP_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico", ".tif", ".tiff",
    ".mp4", ".mov", ".avi", ".mkv", ".webm", ".mp3", ".wav", ".m4a", ".flac", ".ogg",
    ".zip", ".rar", ".7z", ".tar", ".gz", ".exe", ".dll", ".bin", ".lnk", ".db", ".sqlite",
}
SYSTEM_FILES = {"desktop.ini", "thumbs.db"}


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def _files_setting(step: StepInput) -> int:
    """A 'files: N' line in the task manually overrides how many files to read; 0 when absent or not a count."""
    raw = setting(step, "files").strip()
    return int(raw) if raw.isdigit() else 0


def file_cap(step: StepInput) -> int:
    """How many files this box reads: its node 'max_files' field, else a 'files: N' task line, else the default;
    always within ``CAP_RANGE``."""
    return _clamp(getattr(step, "max_files", 0) or _files_setting(step) or DEFAULT_MAX_FILES, *CAP_RANGE)


def _is_system_file(name: str) -> bool:
    """Files the computer or an Office program made, such as desktop.ini, .DS_Store and Word's ~$ lock files."""
    return name.startswith((".", "~$")) or name.lower() in SYSTEM_FILES


def readable_document_names(folder: Path) -> list[str]:
    """The readable files directly in a folder, by name, so a box with a folder set reads what is in it without
    being handed a path. Known binary types (images, video, archives, shortcuts) and system files are left out. Used both by the
    step at run time and by the builder's design-time over-cap warning, so the two count the same files."""
    try:
        entries = sorted(item for item in folder.iterdir() if item.is_file())
    except OSError:
        return []
    return [item.name for item in entries if item.suffix.lower() not in SKIP_SUFFIXES and not _is_system_file(item.name)]


def _folder_files(step: StepInput) -> list[str]:
    """The readable files in the box's own folder (the box's "Reads documents from" folder)."""
    root = str(getattr(step.services, "workspace", "") or "")
    return readable_document_names(Path(root)) if root else []


def run(step: StepInput) -> StepOutput:
    if step.services.read_document is None:
        raise StepProblem("Reading documents is not available here.")
    named = [{"file_path": path} for path in settings(step, "path")]
    upstream = ([record for record in step.data if record.get("file_path")]
                if step.input_contract == "file_path" else [])
    wanted = named or upstream or [{"file_path": name} for name in _folder_files(step)]
    if not wanted:
        raise StepProblem("There are no readable documents in the folder, and none were named in the task.")
    cap = file_cap(step)
    problems = ([f"{len(wanted)} files were found; only the first {cap} were read — raise this box's file "
                 f"limit (up to {CAP_RANGE[1]}) to read more."] if len(wanted) > cap else [])
    blocks, records = [], []
    for source in wanted[:cap]:
        path = source["file_path"]
        try:
            block = step.services.read_document(path)
        except Exception as exc:
            problems.append(f"{path}: {exc}")
            continue
        blocks.append(block)
        records.append({"text": block, "file_path": path, "title": source.get("title") or path})
    if not records:
        return StepOutput(False, with_problems("No file could be read.", problems), output_contract=OUTPUT_CONTRACT)
    return StepOutput(True, with_problems(f"Read {plural(len(records), 'file')} in full.", problems),
                      "\n\n".join(blocks), output_contract=OUTPUT_CONTRACT, data=tuple(records))
