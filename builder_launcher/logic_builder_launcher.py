"""Runs the builder's development server (Node) next to Conscientia.

It does what ``npm run start:conscientia`` does, but starts Node directly. On Windows npm is a batch file: ending it
leaves Node running, and Ctrl+C makes it ask "Terminate batch job (Y/N)?".
"""
from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
from collections import deque
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "builder"
PORT = 3000  # devServer.port in builder/webpack.config.js
URL = f"http://localhost:{PORT}"
OUTPUT_LINES = 25  # how much of Node's output is shown when something goes wrong


class BuilderLauncher:
    """The builder's process. Nothing that goes wrong here keeps Conscientia itself from running."""

    def __init__(self, folder: Path = FOLDER, port: int = PORT) -> None:
        self._folder = folder
        self._port = port
        self._lock = threading.Lock()
        self._process: subprocess.Popen | None = None  # npm during the install, then the builder
        self._stopping = False

    def start(self, conscientia_url: str) -> None:
        """Start the builder in the background; the terminal shows when it is ready."""
        threading.Thread(target=self._run, args=(conscientia_url,), daemon=True).start()

    def stop(self) -> None:
        with self._lock:
            self._stopping = True
            if self._process is not None and self._process.poll() is None:
                _end_tree(self._process)

    def _run(self, conscientia_url: str) -> None:
        try:
            node, npm = shutil.which("node"), shutil.which("npm")
            if self._port_in_use():
                _say(f"not started, because port {self._port} is already in use. If the builder runs in another window, "
                     f"use it at {URL} or close it and start server.py again.")
            elif node is None or npm is None:
                _say("not started, because Node.js was not found. Install it from https://nodejs.org/, open a new "
                     "terminal and start server.py again.")
            elif self._installed() or self._install(npm):
                self._serve(node, conscientia_url)
        except OSError as exc:
            _say(f"could not start: {exc}")

    def _port_in_use(self) -> bool:
        try:
            socket.create_connection(("localhost", self._port), timeout=1).close()
            return True
        except OSError:
            return False

    @property
    def _install_marker(self) -> Path:
        return self._folder / "node_modules" / ".package-lock.json"  # npm writes it when an install is complete

    def _installed(self) -> bool:
        """Whether the libraries are there and no update has changed the list of them since."""
        wanted = self._folder / "package-lock.json"
        return self._install_marker.is_file() and self._install_marker.stat().st_mtime >= wanted.stat().st_mtime

    def _install(self, npm: str) -> bool:
        _say("installing its libraries. This can take a few minutes, and only happens the first time and after some updates.")
        process = self._launch([npm, "install", "--no-audit", "--no-fund"], stdin=subprocess.DEVNULL)
        if process is None:
            return False
        output = deque(process.stdout, OUTPUT_LINES)
        if process.wait() == 0:
            self._install_marker.touch()  # npm leaves it alone when nothing was missing
            return True
        self._report("could not install its libraries", output)
        return False

    def _serve(self, node: str, conscientia_url: str) -> None:
        _say("starting...")
        # With --watch-options-stdin the builder ends when this pipe closes, so it can't outlive a killed server.
        process = self._launch(
            [node, str(Path("node_modules", "webpack", "bin", "webpack.js")), "serve", "--watch-options-stdin"],
            stdin=subprocess.PIPE, env={"CONSCIENTIA_URL": conscientia_url, **os.environ, "NO_COLOR": "1"},
        )
        if process is None:
            return
        output: deque[str] = deque(maxlen=OUTPUT_LINES)
        ready = broken = False
        for line in process.stdout:
            output.append(line)
            if not (line.startswith("webpack ") and " compiled " in line):
                continue
            if " error" in line:
                broken = True
                self._report("has an error in its code", output)
            elif broken or not ready:
                ready, broken = True, False
                _say(f"ready at {URL}")
        process.wait()
        self._report("stopped", output)

    def _launch(self, command: list[str], **options) -> subprocess.Popen | None:
        """Start a process in the builder's folder; None when Conscientia is already stopping."""
        if sys.platform == "win32":  # a group of its own, so Ctrl+C reaches it through stop() only
            options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            options["start_new_session"] = True
        with self._lock:
            if self._stopping:
                return None
            self._process = subprocess.Popen(command, cwd=self._folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             encoding="utf-8", errors="replace", **options)
            return self._process

    def _report(self, problem: str, output: deque[str]) -> None:
        if not self._stopping:
            _say(f"{problem}. Conscientia itself keeps running. The last lines from Node:\n{''.join(output).rstrip()}")


def _end_tree(process: subprocess.Popen) -> None:
    """End the process and the ones it started."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
    else:
        os.killpg(process.pid, signal.SIGKILL)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def _say(text: str) -> None:
    print(f"Builder: {text}", flush=True)


builder = BuilderLauncher()
