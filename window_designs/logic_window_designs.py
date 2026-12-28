"""Stores each window design as one JSON file in ``library/windows/``."""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from window_designs.schemas_window_designs import Design, DesignSave, DesignSummary

REPO_ROOT = Path(__file__).resolve().parents[1]
ID_PATTERN = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# Windows can't have files with these names, whatever their extension
RESERVED_NAMES = {"con", "prn", "aux", "nul", *(f"{port}{number}" for port in ("com", "lpt") for number in range(10))}


class WindowDesigns:
    ROOT = REPO_ROOT / "library" / "windows"
    TRASH_ROOT = REPO_ROOT / "library" / ".trash"

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def list_designs(self) -> list[DesignSummary]:
        """The saved designs, the latest first. A file that can't be read is left out."""
        found = []
        for path in self.ROOT.glob("*.json"):
            try:
                found.append(DesignSummary.model_validate_json(path.read_bytes()))
            except (OSError, ValueError):
                continue
        return sorted(found, key=lambda design: design.saved_at, reverse=True)

    def get(self, design_id: str) -> Design:
        try:
            return Design.model_validate_json(self._existing(design_id).read_bytes())
        except ValueError as exc:
            raise ValueError(f"The file of the design '{design_id}' is damaged.") from exc

    def save(self, request: DesignSave) -> DesignSummary:
        name = " ".join(request.name.split())
        design_id = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if not design_id:
            raise ValueError("The name needs at least one letter from a to z or a number.")
        if design_id in RESERVED_NAMES:
            raise ValueError(f"Windows doesn't allow a file with the name '{name}'. Choose another name.")
        with self._lock:
            path = self.ROOT / f"{design_id}.json"
            if path.exists() and design_id != request.replaces:
                if not request.overwrite:
                    raise FileExistsError(f"There is already a design with the name '{name}'.")
                self._to_trash(path)
            design = Design(id=design_id, name=name, framework=request.framework, widgets=request.widgets, assets=request.assets,
                            saved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            self._write(path, design)
        return DesignSummary(**design.model_dump(include=set(DesignSummary.model_fields)))

    def delete(self, design_id: str) -> str:
        """Move a design to ``library/.trash/`` and return where it went."""
        with self._lock:
            return self._to_trash(self._existing(design_id))

    def _existing(self, design_id: str) -> Path:
        path = self.ROOT / f"{design_id}.json"
        if not ID_PATTERN.fullmatch(design_id) or not path.is_file():
            raise FileNotFoundError(f"There is no design '{design_id}'.")
        return path

    def _to_trash(self, path: Path) -> str:
        self.TRASH_ROOT.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        target = self.TRASH_ROOT / f"window-{path.stem}-{stamp}.json"
        shutil.move(str(path), str(target))
        return f"library/.trash/{target.name}"

    def _write(self, path: Path, design: Design) -> None:
        """Write to a temporary file first, so a failed save leaves the last one whole."""
        self.ROOT.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.ROOT, prefix=".saving-", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                json.dump(design.model_dump(), file, ensure_ascii=False, indent=1)
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise


window_designs = WindowDesigns()
