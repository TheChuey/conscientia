"""Saving, opening and deleting the windows designed in the builder."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from window_designs import interface_window_designs as interface
from window_designs.logic_window_designs import WindowDesigns

URL = "/api/window-designs"
WIDGETS = [{"type": "main_window", "data": {"pos": {"x": 1.5, "y": 2}}, "children": [{"type": "button", "data": {}, "children": []}]}]


@pytest.fixture
def designs(monkeypatch, tmp_path):
    store = WindowDesigns()
    store.ROOT, store.TRASH_ROOT = tmp_path / "windows", tmp_path / "trash"
    monkeypatch.setattr(interface, "window_designs", store)
    return store


@pytest.fixture
def client(designs):
    app = FastAPI()
    app.include_router(interface.router)
    return TestClient(app)


def _save(client, name="My App", **changes):
    return client.post(URL, json={"name": name, "framework": "customTk", "widgets": WIDGETS, **changes})


def test_a_saved_design_opens_as_it_was(client):
    asset = {"name": "logo.png", "type": "image/png", "fileType": "image", "content": "aGk="}
    assert _save(client, "Café  App 2", assets=[asset]).json()["id"] == "caf-app-2"
    design = client.get(f"{URL}/caf-app-2").json()
    assert design["name"] == "Café App 2"
    assert design["widgets"] == WIDGETS and design["assets"] == [asset]
    assert [found["id"] for found in client.get(URL).json()["designs"]] == ["caf-app-2"]


def test_the_open_design_is_saved_again(client, designs):
    _save(client)
    assert _save(client, replaces="my-app", widgets=[]).status_code == 200
    assert client.get(f"{URL}/my-app").json()["widgets"] == []
    assert not designs.TRASH_ROOT.exists()


def test_another_design_is_replaced_only_when_confirmed(client, designs):
    _save(client)
    assert _save(client, "my app").status_code == 409
    assert _save(client, "my app", overwrite=True).status_code == 200
    assert len(list(designs.TRASH_ROOT.iterdir())) == 1


def test_delete_moves_to_the_trash(client, designs):
    _save(client)
    assert client.delete(f"{URL}/my-app").status_code == 200
    assert client.get(f"{URL}/my-app").status_code == 404
    assert len(list(designs.TRASH_ROOT.iterdir())) == 1


@pytest.mark.parametrize("name", ["!!!", "CON", "   "])
def test_a_name_that_makes_no_file_is_refused(client, name):
    assert _save(client, name).status_code == 400


def test_only_files_of_designs_are_read(client, designs):
    designs.ROOT.mkdir()
    (designs.ROOT.parent / "secret.json").write_text("{}")
    (designs.ROOT / "broken.json").write_text("{")
    assert client.get(f"{URL}/..%2Fsecret").status_code == 404
    assert client.get(f"{URL}/..%5Csecret").status_code == 404
    assert client.get(f"{URL}/broken").status_code == 400
    assert client.get(URL).json() == {"designs": []}
