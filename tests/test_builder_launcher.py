"""server.py starts the builder and stops it. A Python file stands in for webpack, so the tests need no Node."""
import os
import socket
import sys
import time

import pytest

from builder_launcher import logic_builder_launcher as logic

SERVES = """
import os, sys
print("webpack 5 compiled successfully in 1 ms", os.environ["CONSCIENTIA_URL"], flush=True)
sys.stdin.read()
"""


@pytest.fixture
def launcher(monkeypatch, tmp_path):
    monkeypatch.delenv("CONSCIENTIA_URL", raising=False)
    monkeypatch.setattr(logic.shutil, "which", lambda name: sys.executable)
    (tmp_path / "package-lock.json").write_text("{}")
    webpack = tmp_path / "node_modules" / "webpack" / "bin" / "webpack.js"
    webpack.parent.mkdir(parents=True)
    webpack.write_text(SERVES)
    (tmp_path / "node_modules" / ".package-lock.json").write_text("{}")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    launcher = logic.BuilderLauncher(tmp_path, port)
    yield launcher
    launcher.stop()


def _wait_for(capsys, text):
    seen = ""
    for _ in range(100):
        seen += capsys.readouterr().out
        if text in seen:
            return seen
        time.sleep(0.1)
    raise AssertionError(f"'{text}' is not in: {seen}")


def test_starts_and_stops_the_builder(launcher, capsys):
    launcher.start("http://127.0.0.1:8000")
    _wait_for(capsys, "ready at")
    process = launcher._process
    assert process.poll() is None
    launcher.stop()
    assert process.poll() is not None
    time.sleep(0.3)
    assert "Builder: stopped" not in capsys.readouterr().out  # only an unexpected end is reported


def test_the_builder_ends_when_the_server_is_gone(launcher, capsys):
    launcher.start("http://127.0.0.1:8000")
    _wait_for(capsys, "ready at")
    launcher._process.stdin.close()
    assert launcher._process.wait(timeout=5) == 0


def test_shows_the_output_when_the_builder_fails(launcher, capsys):
    (launcher._folder / "node_modules" / "webpack" / "bin" / "webpack.js").write_text("raise SystemExit('no such module')")
    launcher.start("http://127.0.0.1:8000")
    assert "no such module" in _wait_for(capsys, "Builder: stopped")


def test_reports_an_error_in_the_code_and_the_repair(launcher, capsys):
    (launcher._folder / "node_modules" / "webpack" / "bin" / "webpack.js").write_text(
        "print('webpack 5 compiled successfully in 1 ms')\nprint('ERROR in ./src/App.js')\n"
        "print('webpack 5.98.0 compiled with 1 error in 1 ms')\nprint('webpack 5 compiled successfully in 1 ms')\n")
    launcher.start("http://127.0.0.1:8000")
    seen = _wait_for(capsys, "Builder: stopped")
    assert "ERROR in ./src/App.js" in seen
    assert seen.count("ready at") == 2


def test_without_node_nothing_starts(launcher, monkeypatch, capsys):
    monkeypatch.setattr(logic.shutil, "which", lambda name: None)
    launcher.start("http://127.0.0.1:8000")
    _wait_for(capsys, "Node.js was not found")
    assert launcher._process is None


def test_a_builder_in_another_window_is_left_alone(launcher, capsys):
    with socket.create_server(("127.0.0.1", launcher._port)):
        launcher.start("http://127.0.0.1:8000")
        _wait_for(capsys, "already in use")
    assert launcher._process is None


def test_libraries_are_installed_when_missing_or_older_than_the_list(launcher):
    marker = launcher._install_marker
    assert launcher._installed()
    os.utime(marker, (1, 1))
    assert not launcher._installed()
    marker.unlink()
    assert not launcher._installed()


def test_nothing_starts_after_stop(launcher):
    launcher.stop()
    launcher._run("http://127.0.0.1:8000")
    assert launcher._process is None
