"""The widgets around a conversation in an exported window (conscientia_widgets.py). They need a screen."""

import sys
import time
import tkinter
from pathlib import Path

import pytest

pytest.importorskip("customtkinter")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "builder/src/frameworks/customtk/conscientia"))

import conscientia_client as client  # noqa: E402
import conscientia_widgets as widgets  # noqa: E402


class Chat(client._ChatPanel):
    """Answers at once; a message with "bad" in it fails."""

    takes_files = True

    def __init__(self, master, **kwargs):
        super().__init__(master, "Chat", name="Chat", **kwargs)
        self.given = []

    def send(self, message):
        self.on_screen(lambda: self.finish(f"Answer to {message}", failed="bad" in message))

    def use_folder(self, folder):
        self.given.append(folder)

    def use_file(self, path):
        self.given.append(path)


@pytest.fixture
def window():
    try:
        root = client.ctk.CTk()
    except tkinter.TclError:
        pytest.skip("no screen")
    yield root
    root.destroy()


def wait(window, ready):
    end = time.time() + 5
    while not ready() and time.time() < end:
        window.update()
        time.sleep(0.01)
    assert ready()


def marks(panel):
    return [mark.cget("text") for mark, _text in panel._rows]


def test_steps_are_sent_in_order_and_stop_at_a_failure(window):
    chat = Chat(window)
    steps = widgets.StepsPanel(window, "Steps", ["one", "bad two", "three"])
    steps._pressed()
    assert chat.progress == (0, 3)
    wait(window, lambda: steps._index is None)
    assert [text for who, text in chat.transcript if who == "You"] == ["one", "bad two"]
    done, failed, waiting = (widgets.StepsPanel.MARKS[name][0] for name in ("done", "failed", "open"))
    assert marks(steps) == [done, failed, waiting]
    assert chat.progress is None and chat.failed


def test_a_picked_file_and_a_search_go_to_the_conversation(window):
    chat = Chat(window)
    widgets.FilePickerPanel(window, "No file").use("/data/docs/a.txt")
    assert chat.given == ["/data/docs", "a.txt"]
    search = widgets.SearchPanel(window, "Search", before="Find:")
    search.entry.insert(0, "leave")
    search.search()
    wait(window, lambda: not chat.busy)
    assert chat.transcript == [("You", "Find: leave"), ("Answer", "Answer to Find: leave")]


def test_the_last_answer_or_the_conversation_is_saved(window, monkeypatch, tmp_path):
    chat = Chat(window)
    target = tmp_path / "answer.txt"
    shown = []
    monkeypatch.setattr(client.messagebox, "showinfo", lambda _title, text, **_options: shown.append(text))
    monkeypatch.setattr(client.filedialog, "asksaveasfilename", lambda **_options: str(target))
    chat.do("save_answer")
    assert shown == ["There is no answer to save yet."] and not target.exists()
    for message in ("one", "bad two"):
        chat.ask(message)
        wait(window, lambda: not chat.busy)
    chat.do("save_answer")
    assert target.read_text(encoding="utf-8") == "Answer to one\n"
    chat.do("save_chat")
    assert target.read_text(encoding="utf-8").startswith("You:\none\n\nAnswer:\nAnswer to one\n\nYou:\nbad two\n\nError:")
