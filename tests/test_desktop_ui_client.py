"""The desktop window's connection to Conscientia (examples/desktop_ui/conscientia_client.py)."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("customtkinter")

PATH = Path(__file__).resolve().parents[1] / "examples" / "desktop_ui" / "conscientia_client.py"
spec = importlib.util.spec_from_file_location("conscientia_client", PATH)
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)


def test_value_is_sent_in_the_field_the_contract_names(monkeypatch):
    sent = []

    def call(path, body=None):
        if body is None:
            return {"parts": [{"id": "file-reader", "input_contract": {"kind": "file_path"}}]}
        sent.append((path, body))
        return {"status": "success"}

    monkeypatch.setattr(client, "call", call)
    client.ask_part("file-reader", "why?", "notes.txt")
    assert sent == [("/api/agent-diagnostics/parts/file-reader/try",
                     {"question": "why?", "input": {"path": "notes.txt"}, "folder": ""})]
    with pytest.raises(client.ConscientiaError, match="no part named"):
        client.ask_part("missing", "why?", "notes.txt")


def test_results_become_text():
    assert client.format_result({"status": "nothing_found"}) == "Nothing found."
    assert client.format_result({"status": "error", "problems": ["bad line"]}) == "The part failed: bad line"
    assert client.format_result({"status": "success", "deliverable": [{"quote": "a"}, {"quote": "b"}]}) == "a\n\nb"
    found = [{"file_path": "docs/a.txt", "text": "docs/a.txt"}]
    assert client.format_result({"status": "success", "deliverable": found}) == "docs/a.txt"


def test_both_copies_of_the_client_are_the_same():
    copy = PATH.parents[2] / "builder/src/frameworks/customtk/conscientia/conscientia_client.py"
    assert copy.read_text(encoding="utf-8") == PATH.read_text(encoding="utf-8")


def test_a_tool_call_is_described_in_one_line():
    call = {"tool": "write_file", "args": {"content": "a\nb", "path": "notes.txt"}, "error": ""}
    assert client.describe_call(call) == "write_file on notes.txt"
    assert client.describe_call({"tool": "calculator", "args": {"expression": "1+1"}, "error": "x"}) == "calculator on 1+1 (failed)"
    assert client.describe_call({"tool": "map_files", "args": None}) == "map_files"


def test_a_button_works_on_the_panel_it_names(monkeypatch):
    class Panel:
        def __init__(self, name, actions):
            self.name, self.ACTIONS, self.done = name, actions, []

        def do(self, action, text):
            self.done.append((action, text))

    class Button:
        def winfo_toplevel(self):
            return self

        _root = winfo_toplevel

    files, first, second = Panel("Files", ("open",)), Panel("Helper", ("send",)), Panel("Critic", ("send",))
    shown = []
    monkeypatch.setattr(client, "_panels_in", lambda _window: [files, first, second])
    monkeypatch.setattr(client.messagebox, "showinfo", lambda _title, text, **_options: shown.append(text))

    client.press(Button(), "send", text="hello")
    client.press(Button(), "send", target="Critic", text="check")
    client.press(Button(), "open")
    assert (files.done, first.done, second.done) == ([("open", "")], [("send", "hello")], [("send", "check")])
    client.press(Button(), "send", target="Gone", text="hello")
    assert len(shown) == 1 and "named Gone" in shown[0]


def test_each_kind_of_result_is_read_for_the_window():
    def read(deliverable, status="success"):
        return client.read_result({"status": status, "deliverable": deliverable})

    page = {"quote": "Ten days.", "url": "https://a.org", "title": "Measles", "page": 2}
    assert read([page]) == ("found", "", [{"text": "Ten days.", "url": "https://a.org", "source": "Measles, page 2"}])
    assert read([{"url": "https://a.org", "title": "A"}])[2] == [{"title": "A", "text": "https://a.org", "url": "https://a.org"}]
    assert read([{"file_path": "docs/a.txt", "text": "docs/a.txt"}])[2] == [{"title": "docs/a.txt", "file": "docs/a.txt"}]
    assert read([{"document_id": "a.md", "snippet": "Leave."}])[2] == [{"title": "a.md", "text": "Leave."}]
    assert read({"verdict": "CLEAN", "issues": []}) == ("good", "No problems found", [])
    assert read({"verdict": "CLEAN", "issues": ["Bare except"]}) == ("bad", "1 problem found", [{"text": "Bare except"}])
    assert read({"command": "pytest"}) == ("found", "", [])  # another shape is shown as it is
    assert "pytest" in client.format_result({"status": "success", "deliverable": {"command": "pytest"}})


def test_only_web_pages_are_opened(monkeypatch):
    opened = []
    monkeypatch.setattr(client.webbrowser, "open", opened.append)
    client.open_page("file:///etc/passwd")
    client.open_page("https://a.org")
    assert opened == ["https://a.org"]
