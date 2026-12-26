"""The builder's Preview: runs the designed app from a temporary folder, one window at a time."""
import base64
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app_preview import interface_app_preview as interface
from app_preview import logic_app_preview as logic

URL = "/api/app-preview"


@pytest.fixture
def client(monkeypatch, tmp_path):
    preview = logic.AppPreview()
    monkeypatch.setattr(interface, "app_preview", preview)
    # the runner without tkinter, so the tests need no screen
    runner = tmp_path / "runner.py"
    runner.write_text("import runpy, sys\nrunpy.run_path(sys.argv[1], run_name='__main__')\n", encoding="utf-8")
    monkeypatch.setattr(logic, "RUNNER", runner)
    app = FastAPI()
    app.include_router(interface.router)
    yield TestClient(app)
    preview.close()


def _file(name, text, folder=""):
    return {"name": name, "folder": folder, "content": base64.b64encode(text.encode()).decode()}


def _ended(client):
    for _ in range(100):
        status = client.get(URL).json()
        if status["state"] != "running":
            return status
        time.sleep(0.1)
    raise AssertionError("The app did not end.")


def test_runs_until_it_is_stopped(client):
    assert client.get(URL).json()["state"] == "off"
    assert client.post(URL, json={"files": [_file("main.py", "import time; time.sleep(60)")]}).json()["state"] == "running"
    assert client.get(URL).json()["state"] == "running"
    assert client.delete(URL).json()["state"] == "off"


def test_a_new_start_replaces_the_app_and_its_files(client):
    client.post(URL, json={"files": [_file("main.py", "import time; time.sleep(60)"), _file("old.txt", "x")]})
    first = interface.app_preview._process
    client.post(URL, json={"files": [_file("main.py", "import os; assert not os.path.exists('old.txt')")]})
    assert first.poll() is not None
    assert _ended(client)["state"] == "closed"


def test_the_app_finds_its_assets(client):
    code = "assert open('assets/images/a.txt').read() == 'hi'"
    client.post(URL, json={"files": [_file("main.py", code), _file("a.txt", "hi", "assets/images")]})
    assert _ended(client)["state"] == "closed"


def test_an_error_is_reported(client):
    client.post(URL, json={"files": [_file("main.py", "raise RuntimeError('bad color')")]})
    status = _ended(client)
    assert status["state"] == "failed" and "bad color" in status["error"] and status["install"] == ""


def test_a_missing_library_comes_with_its_install_command(client):
    client.post(URL, json={"files": [_file("main.py", "import no_such_library_xyz"), _file("requirements.txt", "one\ntwo")]})
    assert _ended(client)["install"].endswith("-m pip install one two")


@pytest.mark.parametrize("name, folder", [("../out.py", ""), ("out.py", "../.."), ("/tmp/out.py", ""), (".", "")])
def test_a_file_outside_the_app_is_refused(client, name, folder):
    response = client.post(URL, json={"files": [_file("main.py", ""), _file(name, "", folder)]})
    assert response.status_code == 400
    assert client.get(URL).json()["state"] == "off"


def test_an_app_without_main_is_refused(client):
    assert client.post(URL, json={"files": [_file("other.py", "")]}).status_code == 400


def test_websites_are_refused(client):
    body = {"files": [_file("main.py", "")]}
    assert client.post(URL, json=body, headers={"Origin": "https://example.com"}).status_code == 403
    assert client.post(URL, json=body, headers={"Origin": "null"}).status_code == 403
    assert client.post(URL, json=body, headers={"Origin": "http://localhost:3000"}).status_code == 200
