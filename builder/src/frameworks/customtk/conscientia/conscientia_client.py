"""Connects a CustomTkinter window to a running Conscientia server. 

``PartPanel`` is a ready-made panel for one part. To use your own widgets instead, have a button call
``run_part(...)`` with the widgets to read and the widget to write. Requests run on a background thread, so the
window stays responsive while the model works.
"""

import json
import os
import queue
import threading
import urllib.error
import urllib.parse
import urllib.request

import customtkinter as ctk

CONSCIENTIA_URL = os.getenv("CONSCIENTIA_URL", "http://127.0.0.1:8000")
POLL_MS = 100
BOX_COLORS = {"fg_color": "#343638", "text_color": "#DCE4EE"}  # the same in light and dark mode

# The field each input contract is sent as. Contracts missing here are sent under their own name.
# File parts read "path"; some of them also have a second name of their own ("file_path" or "folder").
INPUT_FIELDS = {"file_path": "path"}

# Conscientia is on this computer, so a system proxy must not be used to reach it.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class ConscientiaError(Exception):
    """Conscientia could not be reached, or it refused the request."""


def call(path, body=None, timeout=330):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(CONSCIENTIA_URL + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with _opener.open(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            detail = json.load(exc).get("detail", exc.reason)
        except (ValueError, AttributeError):
            detail = exc.reason
        raise ConscientiaError(f"Conscientia refused the request: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise ConscientiaError(f"Could not reach Conscientia at {CONSCIENTIA_URL}. Is server.py running?") from exc


def try_part(part_id, question, inputs):
    """Run one part with its input fields and return the result."""
    return call(f"/api/agent-diagnostics/parts/{urllib.parse.quote(part_id)}/try",
                {"question": question, "input": inputs})


def ask_part(part_id, question, value):
    """Run one part. ``value`` goes in the field that the part's input contract names."""
    parts = {part["id"]: part for part in call("/api/agent-diagnostics/parts")["parts"]}
    if part_id not in parts:
        raise ConscientiaError(f"Conscientia has no part named '{part_id}'.")
    kind = parts[part_id]["input_contract"]["kind"]
    return try_part(part_id, question, {INPUT_FIELDS.get(kind, kind): value})


def format_result(result):
    """Turn a part's result into text for an output box."""
    if result["status"] == "nothing_found":
        return "Nothing found."
    if result["status"] != "success":
        return "The part failed: " + "; ".join(result.get("problems") or ["no reason given"])
    deliverable = result["deliverable"]
    if isinstance(deliverable, list) and all(isinstance(item, dict) for item in deliverable):
        texts = [item.get("quote") or item.get("text") for item in deliverable]
        if all(isinstance(text, str) and text for text in texts):
            return "\n\n".join(texts)
    return json.dumps(deliverable, indent=2, ensure_ascii=False)


def _show(output, text):
    output.delete("1.0", "end")
    output.insert("1.0", text)


def _run(ask, output, button):
    """Call ``ask`` on a background thread, then show its result in ``output``."""
    done = queue.Queue()

    def work():
        try:
            done.put(format_result(ask()))
        except Exception as exc:  # always answer, or the button would stay disabled
            done.put(str(exc))

    def poll():  # Tk widgets may only be touched from the window's own thread
        try:
            text = done.get_nowait()
        except queue.Empty:
            button.after(POLL_MS, poll)
            return
        _show(output, text)
        button.configure(state="normal")

    button.configure(state="disabled")
    _show(output, "Running...")
    threading.Thread(target=work, daemon=True).start()
    poll()


def run_part(part_id, question, value, output, button):
    """Button handler: read the ``question`` and ``value`` entries, run the part, fill the ``output`` box."""
    question_text, value_text = question.get(), value.get()
    _run(lambda: ask_part(part_id, question_text, value_text), output, button)


class PartPanel(ctk.CTkFrame):
    """A question box, one box per input field, a Run button and the result, for one part.

    ``inputs`` maps each field the part reads to the label shown for it, such as ``{"url": "Web page"}``.
    """

    def __init__(self, master, part_id, title, inputs, **kwargs):
        super().__init__(master, **kwargs)
        self.pack_propagate(False)
        self.part_id = part_id
        ctk.CTkLabel(self, text=title, text_color="#FFFFFF", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=12, pady=(8, 0))
        self.question = ctk.CTkEntry(self, placeholder_text="Question", **BOX_COLORS)
        self.question.pack(fill="x", padx=12, pady=4)
        self.inputs = {}
        for field, label in inputs.items():
            self.inputs[field] = ctk.CTkEntry(self, placeholder_text=label, **BOX_COLORS)
            self.inputs[field].pack(fill="x", padx=12, pady=4)
        self.button = ctk.CTkButton(self, text="Run", command=self.run)
        self.button.pack(fill="x", padx=12, pady=4)
        self.output = ctk.CTkTextbox(self, wrap="word", **BOX_COLORS)
        self.output.pack(fill="both", expand=True, padx=12, pady=(4, 12))

    def run(self):
        question = self.question.get()
        inputs = {field: entry.get() for field, entry in self.inputs.items()}
        _run(lambda: try_part(self.part_id, question, inputs), self.output, self.button)
