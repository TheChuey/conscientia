"""The File Manager's routes with a folder of the caller's own, as the builder's File Manager widget uses them."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from file_manager.interface_file_manager import router

URL = "/api/file-manager"


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def names(client, folder, path=""):
    listing = client.get(f"{URL}/list", params={"folder": folder, "path": path}).json()
    assert listing["root"] == str(folder)
    return [entry["path"] for entry in listing["entries"]]


def test_files_of_the_folder_are_listed_created_renamed_and_deleted(client, tmp_path):
    folder = str(tmp_path)
    assert client.post(f"{URL}/create", json={"folder": folder, "path": "docs", "kind": "directory"}).status_code == 200
    assert client.post(f"{URL}/create", json={"folder": folder, "path": "docs/a.txt"}).status_code == 200
    assert names(client, folder) == ["docs"] and names(client, folder, "docs") == ["docs/a.txt"]
    move = {"folder": folder, "source_path": "docs/a.txt", "destination_path": "docs/b.txt"}
    assert client.post(f"{URL}/move", json=move).status_code == 200
    assert (tmp_path / "docs/b.txt").is_file()
    assert client.post(f"{URL}/delete", json={"folder": folder, "path": "docs"}).status_code == 200
    assert names(client, folder) == []


def test_nothing_outside_the_folder_can_be_reached(client, tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "secret.txt").write_text("x", encoding="utf-8")
    folder = str(tmp_path / "in")
    for path in ("../secret.txt", str(tmp_path / "secret.txt")):
        assert client.get(f"{URL}/read", params={"folder": folder, "path": path}).status_code == 400
        assert client.post(f"{URL}/delete", json={"folder": folder, "path": path}).status_code == 400
    assert (tmp_path / "secret.txt").exists()
    assert client.get(f"{URL}/list", params={"folder": str(tmp_path / "gone")}).status_code == 400


def test_another_website_can_not_name_a_folder(client, tmp_path):
    website = {"origin": "https://example.com"}
    assert client.get(f"{URL}/list", params={"folder": str(tmp_path)}, headers=website).status_code == 403
    assert client.post(f"{URL}/create", json={"folder": str(tmp_path), "path": "a"}, headers=website).status_code == 403
    assert client.get(f"{URL}/list", params={"folder": str(tmp_path)}, headers={"origin": "http://localhost:3000"}).status_code == 200
