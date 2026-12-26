"""Runs the designed app in a process of its own, from a temporary folder."""
from __future__ import annotations

import atexit
import base64
import binascii
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from app_preview.schemas_app_preview import PreviewFile, PreviewStatus

RUNNER = Path(__file__).with_name("preview_runner.py")
MAIN = "main.py"
MAX_ERROR_CHARS = 2000


class AppPreview:
    """The one preview window. A new start takes the place of the window that is open."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._process: subprocess.Popen | None = None
        self._folder: Path | None = None  # holds app/, the error output and the window's last position

    def start(self, files: list[PreviewFile]) -> PreviewStatus:
        contents = self._decoded(files)
        with self._lock:
            self._end_process()
            if self._folder is None:
                self._folder = Path(tempfile.mkdtemp(prefix="conscientia-preview-"))
            app = self._folder / "app"
            shutil.rmtree(app, ignore_errors=True)
            for relative, data in contents.items():
                target = app / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            port = os.getenv("PROJECT_MANAGER_PORT", "8000")
            env = {"CONSCIENTIA_URL": f"http://127.0.0.1:{port}", **os.environ, "PYTHONIOENCODING": "utf-8"}
            with self._error_file.open("wb") as errors:
                self._process = subprocess.Popen(
                    [sys.executable, str(RUNNER), MAIN, str(self._folder / "position.txt")],
                    cwd=app, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errors,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            return self.status()

    def status(self) -> PreviewStatus:
        with self._lock:
            if self._process is None:
                return PreviewStatus(state="off")
            code = self._process.poll()
            if code is None:
                return PreviewStatus(state="running")
            if code == 0:
                return PreviewStatus(state="closed")
            error = self._error_file.read_text(encoding="utf-8", errors="replace").strip()
            return PreviewStatus(state="failed", error=error[-MAX_ERROR_CHARS:] or f"The app stopped with code {code}.",
                                 install=self._install_command(error))

    def stop(self) -> PreviewStatus:
        with self._lock:
            self._end_process()
            return self.status()

    def close(self) -> None:
        """Conscientia is stopping: close the window and remove its files."""
        with self._lock:
            self._end_process()
            if self._folder is not None:
                shutil.rmtree(self._folder, ignore_errors=True)
                self._folder = None

    @property
    def _error_file(self) -> Path:
        return self._folder / "errors.txt"

    def _end_process(self) -> None:
        process, self._process = self._process, None
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    @staticmethod
    def _decoded(files: list[PreviewFile]) -> dict[Path, bytes]:
        """The files by their path in the app's folder; refuses a path that leaves it."""
        root = Path(tempfile.gettempdir()).resolve() / "app"
        contents: dict[Path, bytes] = {}
        for file in files:
            target = (root / file.folder / file.name).resolve()
            if not target.is_relative_to(root) or target == root:
                raise ValueError(f"'{file.folder}/{file.name}' is not a file inside the app.")
            try:
                contents[target.relative_to(root)] = base64.b64decode(file.content, validate=True)
            except binascii.Error as exc:
                raise ValueError(f"'{file.name}' did not arrive whole.") from exc
        if Path(MAIN) not in contents:
            raise ValueError(f"The app has no {MAIN}.")
        return contents

    def _install_command(self, error: str) -> str:
        """How to install what the app needs, for the Python that runs the preview; '' when nothing is missing."""
        if not re.search(r"^ModuleNotFoundError: No module named", error, re.MULTILINE):
            return ""
        try:
            wanted = (self._folder / "app" / "requirements.txt").read_text(encoding="utf-8").split()
        except OSError:
            return ""
        call = "& " if sys.platform == "win32" else ""  # PowerShell runs a quoted path only after &
        return f'{call}"{sys.executable}" -m pip install {" ".join(wanted)}'


app_preview = AppPreview()
atexit.register(app_preview.close)
