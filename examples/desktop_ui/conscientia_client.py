"""Connects a CustomTkinter window to a running Conscientia server. 

``ChatAgentPanel`` is a conversation with an agent that has its own instructions and tools. ``PartPanel`` is a
conversation with one part, which answers each question by itself. ``FileManagerPanel`` shows the files of a folder and
hands the clicked one to such a conversation. A button of your own can work on these panels with ``press(...)``. To use
your own widgets instead, have a button call
``run_part(...)`` with the widgets to read and the widget to write. Requests run on a background thread, so the
window stays responsive while the model works.
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from tkinter import filedialog, messagebox, simpledialog

import customtkinter as ctk

CONSCIENTIA_URL = os.getenv("CONSCIENTIA_URL", "http://127.0.0.1:8000")
POLL_MS = 100
SHOWN_ARGS = ("path", "url", "urls", "query", "search_term", "question")  # what best tells a tool call apart
BOX_COLORS = {"fg_color": "#343638", "text_color": "#DCE4EE"}  # the same in light and dark mode

# The field each input contract is sent as. Contracts missing here are sent under their own name.
# File parts read "path"; some of them also have a second name of their own ("file_path" or "folder").
INPUT_FIELDS = {"file_path": "path"}

# Conscientia is on this computer, so a system proxy must not be used to reach it.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class ConscientiaError(Exception):
    """Conscientia could not be reached, or it refused the request."""


def call(path, body=None, timeout=330, method=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(CONSCIENTIA_URL + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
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


def try_part(part_id, question, inputs, folder=""):
    """Run one part with its input fields and return the result. File paths are relative to ``folder``."""
    return call(f"/api/agent-diagnostics/parts/{urllib.parse.quote(part_id)}/try",
                {"question": question, "input": inputs, "folder": folder})


def ask_part(part_id, question, value):
    """Run one part. ``value`` goes in the field that the part's input contract names."""
    parts = {part["id"]: part for part in call("/api/agent-diagnostics/parts")["parts"]}
    if part_id not in parts:
        raise ConscientiaError(f"Conscientia has no part named '{part_id}'.")
    kind = parts[part_id]["input_contract"]["kind"]
    return try_part(part_id, question, {INPUT_FIELDS.get(kind, kind): value})


def read_result(result):
    """Turn a part's result into what a window shows: ``(kind, heading, items)``.

    ``kind`` is "found", "good", "bad", "nothing" or "failed". An item has any of ``title``, ``text``, ``url``, ``file``
    and ``source``, the page or document its text is from. An empty ``items`` with "found" is a result of another shape.
    """
    if result["status"] == "nothing_found":
        return "nothing", "Nothing found.", []
    if result["status"] != "success":
        return "failed", "The part failed: " + "; ".join(result.get("problems") or ["no reason given"]), []
    deliverable = result["deliverable"]
    if isinstance(deliverable, dict) and "verdict" in deliverable:
        issues = [{"text": str(issue)} for issue in deliverable.get("issues") or []]
        if issues:
            return "bad", f"{len(issues)} problem{'' if len(issues) == 1 else 's'} found", issues
        if deliverable["verdict"] == "CLEAN":
            return "good", "No problems found", []
        return "bad", "The part sees a problem, but the checks found none.", []
    if isinstance(deliverable, list) and all(isinstance(item, dict) for item in deliverable):
        items = [_read_item(item) for item in deliverable]
        if all(items):
            return "found", "", items
    return "found", "", []


def _read_item(item):
    """One found thing; empty when it has nothing that can be shown."""
    text, url = item.get("quote") or item.get("snippet") or "", item.get("url") or ""
    if item.get("file_path"):
        shown = {"title": item["file_path"], "file": item["file_path"]}
    elif item.get("document_id"):
        shown = {"title": item["document_id"], "text": text}
    elif text:
        page = f"page {item['page']}" if item.get("page") else ""
        shown = {"text": text, "url": url, "source": ", ".join(filter(None, [item.get("title") or url, page]))}
    elif url:
        shown = {"title": item.get("title") or url, "text": url if item.get("title") else "", "url": url}
    else:
        shown = {"text": item.get("text")}
    return {name: value for name, value in shown.items() if value and isinstance(value, str)}


def format_result(result):
    """Turn a part's result into text for an output box."""
    _kind, heading, items = read_result(result)
    if heading or items:
        return "\n\n".join(filter(None, [heading, *("\n".join(filter(None, [item.get("title"), item.get("text")]))
                                                  for item in items)]))
    return json.dumps(result["deliverable"], indent=2, ensure_ascii=False)


def open_file(root, path):
    """Open a file of the folder ``root`` in the computer's usual app for it."""
    path = os.path.join(root, *path.split("/"))
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])


def open_page(url):
    """Open a web page. Other kinds of address are ignored, because a part found this one on the web."""
    if url.lower().startswith(("http://", "https://")):
        webbrowser.open(url)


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


def describe_call(use):
    """One line about a tool call, such as "read_file on report.txt"."""
    args = use.get("args") if isinstance(use.get("args"), dict) else {}
    named = [args[name] for name in SHOWN_ARGS if args.get(name)]
    first = next((str(value) for value in [*named, *args.values()] if value), "")
    first = " ".join(first.split())
    text = f"{use['tool']} on {first[:60]}{'...' if len(first) > 60 else ''}" if first else use["tool"]
    return f"{text} (failed)" if use.get("error") else text


def _panels_in(widget):
    found = []
    for child in widget.winfo_children():
        found += [child] if isinstance(child, _Panel) else _panels_in(child)
    return found


def press(button, action, target="auto", text=""):
    """Button handler: do ``action`` on the panel named ``target``, or on the first one that knows it for "auto".

    Conversations know "send" (``text`` is the message), "new_chat", "stop", "save_answer" and "save_chat". A FileManagerPanel knows "open", "rename",
    "delete", "new_file", "new_folder" and "refresh". Without a panel there are "web_page" (``text`` is the address)
    and "close".
    """
    window = button.winfo_toplevel()
    if action == "web_page":
        open_page(text)
    elif action == "close":
        window.destroy()
    else:
        # the button's own window first, then the others of the app
        panels = [*_panels_in(window), *_panels_in(button._root())]
        panel = next((panel for panel in panels if action in panel.ACTIONS and target in ("auto", panel.name)), None)
        if panel:
            panel.do(action, text)
        else:
            missing = "one it can work on" if target == "auto" else f"one named {target}"
            messagebox.showinfo("Nothing to do", f"The window has no panel for this button: it needs {missing}.", parent=window)


class _Panel(ctk.CTkFrame):
    """A frame that talks to Conscientia on background threads."""

    ACTIONS = ()  # what ``do`` can do, for the buttons around the panel

    def __init__(self, master, name="", **kwargs):
        super().__init__(master, **kwargs)
        self.pack_propagate(False)
        self.name = name  # what other panels of the window know it by
        self._jobs = queue.Queue()  # work for the window's own thread, the only one that may touch Tk widgets
        self._timer = None
        self.closed = False
        self.busy = False
        self._loading = 0  # small requests besides the main work

    def in_background(self, work):
        threading.Thread(target=work, daemon=True).start()

    def on_screen(self, job):
        """Run ``job`` in the window's own thread."""
        self._jobs.put(job)

    def load(self, work, done):
        """Call ``work`` in the background, then ``done`` with its result, or with None when it failed."""
        def run():
            try:
                result = work()
            except Exception:  # the caller says what it means that there is no result
                result = None

            def end():
                self._loading -= 1
                done(result)

            self.on_screen(end)

        self._loading += 1
        self.in_background(run)
        self._poll()

    def _poll(self):
        if self._timer:
            self.after_cancel(self._timer)
        self._timer = None
        while not self._jobs.empty() and not self.closed:
            self._jobs.get()()
        if (self.busy or self._loading) and not self.closed and self._timer is None:  # a job may have started the next one
            self._timer = self.after(POLL_MS, self._poll)

    def files_changed(self):
        """Something in the window may have changed files."""

    def panels(self):
        """All panels of this window, in the order they were made."""
        return _panels_in(self.winfo_toplevel())

    def destroy(self):
        self.closed = True
        if self._timer:
            self.after_cancel(self._timer)
        super().destroy()


class _ChatPanel(_Panel):
    """The conversation, the box to type in and the Send button. Subclasses answer in ``send``."""

    ACTIONS = ("send", "new_chat", "stop", "save_answer", "save_chat")
    takes_files = False  # a FileManagerPanel can hand it a file

    def __init__(self, master, title, greeting="", **kwargs):
        super().__init__(master, **kwargs)
        self._bubbles = []
        self.transcript = []  # (who, text) of each message and answer, for saving
        self.failed = False  # the last answer is an error, or it was stopped
        self.progress = None  # (done, all) while a StepsPanel sends its steps

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(8, 0))
        self.clear_button = ctk.CTkButton(header, text="New chat", width=70, height=24, fg_color="transparent",
                                          border_width=1, text_color="#DCE4EE", command=self.clear)
        self.clear_button.pack(side="right")
        ctk.CTkLabel(header, text=title, text_color="#FFFFFF", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(side="left", fill="x", expand=True)
        self.fields = ctk.CTkFrame(self, fg_color="transparent", height=0)
        self.fields.pack(fill="x", padx=12)

        # packed before the conversation, so a small panel keeps the box to type in
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=12, pady=(4, 12))
        self.button = ctk.CTkButton(footer, text="Send", width=64, command=self._pressed)
        self.button.pack(side="right", padx=(8, 0))
        self.entry = ctk.CTkEntry(footer, placeholder_text="Type a message", **BOX_COLORS)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda _event: self._pressed() if not self.busy else None)

        self.log = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.log.pack(fill="both", expand=True, padx=4, pady=4)
        self.log.bind("<Configure>", lambda _event: self._wrap(), add="+")
        self.greeting = greeting
        if greeting:
            self.say(greeting, copy=False)

    # what is on the screen

    def say(self, text, mine=False, note="", copy=True):
        """Add a message. ``mine`` puts it on the right, ``note`` is a small line above it."""
        row = ctk.CTkFrame(self.log, fg_color="transparent")
        row.pack(fill="x", pady=4)
        bubble = ctk.CTkFrame(row, fg_color="#1F6AA5" if mine else "#3A3D42", corner_radius=10)
        bubble.pack(anchor="e" if mine else "w", padx=4)
        if note:
            self._label(bubble, note, text_color="#9FB3C8", font=ctk.CTkFont(size=11)).pack(anchor="w", padx=10, pady=(6, 0))
        self._label(bubble, text, text_color="#FFFFFF" if mine else "#DCE4EE").pack(anchor="w", padx=10, pady=6)
        if copy and not mine:
            self._small_button(row, "Copy", lambda: self._copy(text)).pack(anchor="w", padx=4)
        self._to_end()
        return row

    def _small_button(self, master, text, command):
        return ctk.CTkButton(master, text=text, width=40, height=18, fg_color="transparent", text_color="#9FB3C8",
                             hover_color="#4A4F55", font=ctk.CTkFont(size=11), command=command)

    def _label(self, master, text, **options):
        label = ctk.CTkLabel(master, text=text, justify="left", anchor="w", wraplength=self._text_width(), **options)
        self._bubbles.append(label)
        return label

    def _text_width(self):
        # wraplength is in unscaled pixels, winfo_width in real ones
        width = self.log.winfo_width() / ctk.ScalingTracker.get_widget_scaling(self)
        return max(120, int(width * 0.8) - 20)

    def _wrap(self):
        self._bubbles = [label for label in self._bubbles if label.winfo_exists()]
        for label in self._bubbles:
            label.configure(wraplength=self._text_width())

    def _to_end(self):
        def scroll():
            if not self.closed:
                self.log.update_idletasks()
                self.log._parent_canvas.yview_moveto(1.0)
        self.after(20, scroll)

    def _copy(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    def clear(self):
        for child in self.log.winfo_children():
            child.destroy()
        self.transcript = []
        if self.greeting:
            self.say(self.greeting, copy=False)

    # sending

    def do(self, action, text=""):
        """Do one of ``ACTIONS``. While it answers, a conversation can only be stopped or saved."""
        if action in ("save_answer", "save_chat"):
            self.save(whole=action == "save_chat")
        elif self.busy and action == "stop":
            self.stop()
        elif not self.busy and action == "new_chat":
            self.clear()
        elif not self.busy and action == "send":
            self.ask(text)

    def _pressed(self):
        if self.busy:
            self.stop()
            return
        message = self.entry.get().strip()
        if message and self.ask(message):
            self.entry.delete(0, "end")

    def missing(self):
        """What the user has to do before a message can be sent, "" when nothing."""
        return ""

    def ask(self, message):
        """Send ``message``. Returns False when something is missing."""
        missing = self.missing()
        if missing:
            self.say(missing, copy=False)
            return False
        self.say(message, mine=True)
        self.transcript.append(("You", message))
        self._set_busy(True)
        self._status = self.say("Working...", copy=False)
        self.send(message)
        self._poll()
        return True

    def _set_busy(self, busy):
        self.busy = busy
        self.clear_button.configure(state="disabled" if busy else "normal")
        self._show_button()

    def _show_button(self):
        self.button.configure(state="disabled" if self.busy else "normal")

    def finish(self, text, note="", failed=False):
        self._status.destroy()
        self.say(text, note=note)
        self._done(text, failed)

    def _done(self, text, failed=False):
        self.failed = failed
        self.transcript.append(("Error" if failed else "Answer", text))
        self._set_busy(False)
        for panel in self.panels():
            panel.files_changed()

    def save(self, whole=False):
        """Ask for a file name, then save the last answer, or the ``whole`` conversation."""
        answers = [text for who, text in self.transcript if who == "Answer"]
        if not answers:
            messagebox.showinfo("Save", "There is no answer to save yet.", parent=self.winfo_toplevel())
            return
        path = filedialog.asksaveasfilename(parent=self.winfo_toplevel(), defaultextension=".txt",
                                            initialfile="conversation.txt" if whole else "answer.txt",
                                            filetypes=[("Text", "*.txt"), ("Markdown", "*.md"), ("All files", "*.*")])
        if not path:
            return
        text = "\n\n".join(f"{who}:\n{text}" for who, text in self.transcript) if whole else answers[-1]
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write(text + "\n")
        except OSError as exc:
            messagebox.showerror("Save", f"The file could not be saved: {exc}", parent=self.winfo_toplevel())
            return
        for panel in self.panels():
            panel.files_changed()

    def send(self, message):
        raise NotImplementedError

    def stop(self):
        """Only panels whose button stays on while they work can be stopped."""

    def use_folder(self, folder):
        """Work in ``folder``, the one that a FileManagerPanel shows."""

    def use_file(self, path):
        """Take a file of that folder, or none when ``path`` is empty."""


class _Field(ctk.CTkFrame):
    """A box to type in, with a button that lets the user choose instead."""

    def __init__(self, master, label, browse=None):
        super().__init__(master, fg_color="transparent")
        if browse:
            ctk.CTkButton(self, text="Browse", width=64, command=browse).pack(side="right", padx=(8, 0))
        self.entry = ctk.CTkEntry(self, placeholder_text=label, **BOX_COLORS)
        self.entry.pack(side="left", fill="x", expand=True)

    def get(self):
        return self.entry.get().strip()

    def set(self, value):
        self.entry.delete(0, "end")
        if value:
            self.entry.insert(0, value)
            self.entry.xview_moveto(1)  # the end of a long path tells the most


class _Choices(ctk.CTkFrame):
    """A list to choose from, which can also be typed in. Each choice is ``(value, label)``."""

    SHOWN = 40  # a longer menu doesn't fit on the screen

    def __init__(self, master, label, changed):
        super().__init__(master, fg_color="transparent")
        self.label = label
        self.caption = ctk.CTkLabel(self, text=label, text_color="#9FB3C8", anchor="w", height=18, font=ctk.CTkFont(size=11))
        self.caption.pack(fill="x")
        self.box = ctk.CTkComboBox(self, values=[], command=lambda _label: changed(), **BOX_COLORS)
        self.box.set("")
        self.box.pack(fill="x")
        self._values = {}

    def fill(self, choices):
        """Offer ``choices``, or only the typing when they are None."""
        self._values = {label: value for value, label in choices or []}
        self.box.configure(values=list(self._values)[:self.SHOWN])
        note = ""
        if choices is None:
            note = " (no list, type it)"
        elif len(self._values) > self.SHOWN:
            note = f" (the first {self.SHOWN} of {len(self._values)}, or type it)"
        self.caption.configure(text=self.label + note)

    def get(self):
        shown = self.box.get().strip()
        return self._values.get(shown, shown)

    def set(self, value):
        self.box.set(next((label for label, known in self._values.items() if known == value), value))


class PartPanel(_ChatPanel):
    """A conversation with one part. The part answers each message by itself, without the earlier ones.

    ``inputs`` maps each field the part reads to the label shown for it, such as ``{"url": "Web page"}``. The field decides
    how it is filled in: "path" has a Browse button, "branch" and "document_id" have a list, the others are typed.
    """

    RESULT_COLORS = {"good": "#2E7D4F", "bad": "#A65A00", "failed": "#8C3A3A"}

    def __init__(self, master, part_id, title, inputs, **kwargs):
        super().__init__(master, title, **kwargs)
        self.part_id = part_id
        self.folder = ""
        self.labels = inputs
        self.takes_files = inputs.get("path") == "File"
        self.inputs = {}
        for field, label in inputs.items():
            if field == "branch":
                self.inputs[field] = _Choices(self.fields, label, self._load_documents)
            elif field == "document_id":
                self.inputs[field] = _Choices(self.fields, label, lambda: None)
            else:
                self.inputs[field] = _Field(self.fields, label, self._browse if field == "path" else None)
        # the branch decides which documents there are, so it comes first
        for field in sorted(self.inputs, key=lambda field: field != "branch"):
            self.inputs[field].pack(fill="x", pady=(6, 0))
        self.entry.configure(placeholder_text="Your question" if set(inputs) - {"branch"} else "What to search for")
        if "branch" in inputs:
            self.after(50, self._load_branches)

    # filling in

    def _load_branches(self):
        def done(bases):
            self.inputs["branch"].fill(None if bases is None else [(str(base["id"]), base.get("name") or str(base["id"])) for base in bases])
            self._load_documents()

        self.load(lambda: call("/api/rag/bases", timeout=30)["bases"], done)

    def _load_documents(self):
        if "document_id" not in self.inputs:
            return
        branch = self.inputs["branch"].get() if "branch" in self.inputs else ""

        def done(documents):
            if "branch" in self.inputs and self.inputs["branch"].get() != branch:
                return  # another branch was chosen meanwhile
            self.inputs["document_id"].fill(None if documents is None else [(doc["path"], doc["path"]) for doc in documents])

        query = urllib.parse.urlencode({"base_id": branch} if branch else {})
        self.load(lambda: call(f"/api/rag/documents/list?{query}", timeout=30)["documents"], done)

    def _browse(self):
        ask = filedialog.askopenfilename if self.takes_files else filedialog.askdirectory
        path = ask(parent=self.winfo_toplevel(), initialdir=self.folder or None)
        if path:
            self.inputs["path"].set(path)

    def missing(self):
        for field, box in self.inputs.items():
            if not box.get() and field != "branch" and (field != "path" or self.takes_files):
                return f"Fill in \"{self.labels[field]}\" first."
        return ""

    def use_folder(self, folder):
        self.folder = folder

    def use_file(self, path):
        self.inputs["path"].set(path)

    def _read_inputs(self):
        """The fields for the part and the folder it works in."""
        inputs, folder = {field: box.get() for field, box in self.inputs.items()}, self.folder
        path = inputs.get("path", "")
        if os.path.isabs(path):  # a part reads inside one folder, so work in the one that was chosen
            folder, inputs["path"] = os.path.split(path) if self.takes_files else (path, "")
        for field in ("url", "pdf_url"):
            if inputs.get(field) and "://" not in inputs[field]:
                inputs[field] = "https://" + inputs[field]
        return inputs, folder

    # the answer

    def send(self, message):
        inputs, folder = self._read_inputs()

        def work():
            try:
                result = try_part(self.part_id, message, inputs, folder)
            except Exception as exc:  # always answer, or the button would stay disabled
                text = str(exc)
                self.on_screen(lambda: self.finish(text, failed=True))
                return
            self.on_screen(lambda: self._show_result(result, folder))

        self.in_background(work)

    def _show_result(self, result, folder):
        self._status.destroy()
        kind, heading, items = read_result(result)
        if not heading and not items:
            self.finish(format_result(result), failed=kind == "failed")
            return
        row = ctk.CTkFrame(self.log, fg_color="transparent")
        row.pack(fill="x", pady=4)
        if heading:
            bubble = ctk.CTkFrame(row, fg_color=self.RESULT_COLORS.get(kind, "#3A3D42"), corner_radius=10)
            bubble.pack(anchor="w", padx=4, pady=(0, 4))
            self._label(bubble, heading, text_color="#FFFFFF").pack(anchor="w", padx=10, pady=6)
        for item in items:
            self._show_item(row, item, folder)
        text = format_result(result)
        self._small_button(row, "Copy all" if len(items) > 1 else "Copy", lambda: self._copy(text)).pack(anchor="w", padx=4)
        self._to_end()
        self._done(text, kind == "failed")

    def _show_item(self, master, item, folder):
        card = ctk.CTkFrame(master, fg_color="#3A3D42", corner_radius=8)
        card.pack(fill="x", padx=4, pady=(0, 4))
        if item.get("title"):
            self._label(card, item["title"], text_color="#FFFFFF",
                        font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=10, pady=(6, 0 if item.get("text") else 6))
        if item.get("text"):
            self._label(card, item["text"], text_color="#DCE4EE").pack(anchor="w", padx=10, pady=(2 if item.get("title") else 6, 6))
        if item.get("source"):
            self._label(card, item["source"], text_color="#9FB3C8", font=ctk.CTkFont(size=11)).pack(anchor="w", padx=10, pady=(0, 4))
        if item.get("url"):
            self._small_button(card, "Open page", lambda: open_page(item["url"])).pack(anchor="w", padx=3, pady=(0, 6))
        if item.get("file"):
            self._small_button(card, "Open file", lambda: self._open_file(folder, item["file"])).pack(anchor="w", padx=3, pady=(0, 6))

    def _open_file(self, folder, path):
        def done(listing):
            try:
                if listing is None:
                    raise OSError("Conscientia did not say where it is.")
                open_file(listing["root"], path)
            except OSError as exc:
                self.say(f"The file could not be opened: {exc}", copy=False)

        query = urllib.parse.urlencode({"folder": folder})
        self.load(lambda: call(f"/api/file-manager/list?{query}", timeout=30), done)


class ChatAgentPanel(_ChatPanel):
    """A conversation with an agent that follows ``instructions`` and may use ``tools``.

    Conscientia runs the agent. Before a tool changes something, the panel asks the user.
    """

    takes_files = True
    KEPT_MESSAGES = 60  # sent along with each new one; Conscientia uses the newest that fit the model

    def __init__(self, master, title, instructions="", tools=(), model="", folder="", greeting="", **kwargs):
        super().__init__(master, title, greeting, **kwargs)
        self.agent = {"instructions": instructions, "tools": list(tools), "model": model, "folder": folder}
        self.history = []
        self.file = ""  # handed over by a FileManagerPanel
        self._file_row = None
        self._turn = None
        self._stopping = False
        self._question = None

    def clear(self):
        super().clear()
        self.history = []

    def use_folder(self, folder):
        self.agent["folder"] = folder

    def use_file(self, path):
        self.file = path
        if self._file_row:
            self._file_row.destroy()
            self._file_row = None
        if not path:
            self.fields.configure(height=1)  # an empty frame keeps the height of what was in it
            return
        self._file_row = ctk.CTkFrame(self.fields, fg_color="#343638")
        self._file_row.pack(fill="x", pady=(6, 0))
        ctk.CTkButton(self._file_row, text="x", width=24, height=20, fg_color="transparent", text_color="#DCE4EE",
                      command=lambda: self.use_file("")).pack(side="right", padx=4, pady=2)
        ctk.CTkLabel(self._file_row, text=f"File: {path}", text_color="#DCE4EE", anchor="w").pack(side="left", padx=8)

    def _show_button(self):
        self.button.configure(text="Stop" if self.busy else "Send", state="normal")

    def send(self, message):
        self._turn, self._stopping = None, False
        if self.file:
            message = f"{message}\n\n[Selected file: {self.file}]"
        body = {**self.agent, "message": message, "history": self.history[-self.KEPT_MESSAGES:]}

        def work():
            try:
                status = call("/api/chat-agents/turns", body)
                self._turn = status["id"]
                stop_sent = False
                while status["state"] in ("running", "asking") and not self.closed:
                    if self._stopping and not stop_sent:
                        call(self._url(), method="DELETE")
                        stop_sent = True
                    self.on_screen(lambda status=status: self._show(status))
                    time.sleep(0.4)
                    status = call(self._url())
            except Exception as exc:  # always answer, or the panel would stay busy
                status = {"state": "failed", "error": str(exc)}
            self.on_screen(lambda: self._end(message, status))

        self.in_background(work)

    def _url(self):
        return f"/api/chat-agents/turns/{self._turn}"

    def stop(self):
        self._stopping = True
        self.button.configure(state="disabled")

    def _show(self, status):
        question = status.get("question")
        if question and question["id"] != self._question:
            self._question = question["id"]
            self._ask(question)
        elif not question:
            activity = status.get("activity")
            self._set_status(f"Using {activity}..." if activity else "Working...")

    def _set_status(self, text):
        if getattr(self, "_status_text", None) != text or not self._status.winfo_exists():
            self._status.destroy()
            self._status = self.say(text, copy=False)
        self._status_text = text

    def _ask(self, question):
        details = "\n".join(f"{name}: {value}" for name, value in question["args"].items())
        if len(details) > 1500:
            details = f"{details[:1500]}\n... and {len(details) - 1500} more characters"
        self._status.destroy()
        self._status_text = None
        self._status = self.say(details or "It has no details.", note=f"Allow the agent to use {question['tool']}?", copy=False)
        buttons = ctk.CTkFrame(self._status, fg_color="transparent")
        buttons.pack(anchor="w", padx=4, pady=(4, 0))

        def answer(allow):
            self._set_status("Working...")
            body = {"question_id": question["id"], "allow": allow}

            def work():
                try:
                    call(f"{self._url()}/answer", body)
                except ConscientiaError:
                    pass  # it was stopped or timed out; the next status says so

            self.in_background(work)

        ctk.CTkButton(buttons, text="Allow", width=70, command=lambda: answer(True)).pack(side="left", padx=(0, 6))
        ctk.CTkButton(buttons, text="Don't allow", width=90, fg_color="#565B5E", command=lambda: answer(False)).pack(side="left")
        self._to_end()

    def _end(self, message, status):
        self._status_text = None
        used = [describe_call(use) for use in status.get("tools_used", [])]
        note = "Used " + ", ".join(used) if used else ""
        if status["state"] == "done":
            self.history += [{"role": "user", "content": message}, {"role": "assistant", "content": status["reply"]}]
            self.finish(status["reply"], note)
        elif status["state"] == "stopped":
            self.finish("Stopped.", note, failed=True)
        else:
            self.finish("The agent failed: " + (status.get("error") or "no reason given"), note, failed=True)


class FileManagerPanel(_Panel):
    """The files of one folder: open, create, rename and delete them.

    ``folder`` is empty for the folder set in Conscientia's File Manager. ``feeds`` names the conversation that gets the
    clicked file and works in the same folder: "auto" is the first one of the window that takes files, "" is none.
    """

    ACTIONS = ("open", "rename", "delete", "new_file", "new_folder", "refresh")
    ON_SELECTED = ("open", "rename", "delete")
    SHOWN = 300  # more rows make the window slow

    def __init__(self, master, title, folder="", feeds="auto", **kwargs):
        super().__init__(master, **kwargs)
        self.folder = folder
        self.feeds = feeds
        self.path = ""  # the folder on screen, inside self.folder
        self.root = ""  # the full path of self.folder, for opening files
        self.selected = None
        self._rows = {}
        self._target = None

        ctk.CTkLabel(self, text=title, text_color="#FFFFFF", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=12, pady=(8, 0))
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=8, pady=(4, 0))
        self.up_button = ctk.CTkButton(top, text="Up", width=36, height=24, command=self.go_up)
        self.up_button.pack(side="left")
        self.place_label = ctk.CTkLabel(top, text="", text_color="#9FB3C8", anchor="w")
        self.place_label.pack(side="left", fill="x", expand=True, padx=6)

        # packed before the list, so a small panel keeps the buttons
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=8, pady=(4, 10))
        self.message = ctk.CTkLabel(self, text="", text_color="#FFB4A9", anchor="w", justify="left", height=0)
        self.message.pack(side="bottom", fill="x", padx=12)
        self.message.bind("<Configure>", lambda _event: self._wrap(), add="+")
        self._selection_buttons = []
        for index, action in enumerate(self.ACTIONS):
            button = ctk.CTkButton(buttons, text=action.replace("_", " ").capitalize(), width=50, height=26,
                                   command=lambda action=action: self.do(action))
            button.grid(row=index // 3, column=index % 3, padx=2, pady=2, sticky="ew")
            buttons.grid_columnconfigure(index % 3, weight=1)
            if action in self.ON_SELECTED:
                self._selection_buttons.append(button)

        self.list = ctk.CTkScrollableFrame(self, fg_color="#23262B")
        self.list.pack(fill="both", expand=True, padx=8, pady=4)
        self.after(50, self._start)  # once the whole window is made

    def _start(self):
        self.target()
        self.refresh()

    def _wrap(self):
        width = int(self.message.winfo_width() / ctk.ScalingTracker.get_widget_scaling(self))
        if width > 60:
            self.message.configure(wraplength=width)

    def target(self):
        """The conversation that gets the files, which then works in this folder."""
        if self._target is None and self.feeds:
            self._target = next((panel for panel in self.panels() if isinstance(panel, _ChatPanel) and panel.takes_files
                                 and self.feeds in ("auto", panel.name)), None)
            if self._target:
                self._target.use_folder(self.folder)
        return self._target

    # what is on the screen

    def refresh(self):
        self.show(self.path)

    files_changed = refresh

    def show(self, path):
        query = urllib.parse.urlencode({"path": path, "folder": self.folder})
        self._ask(lambda: call(f"/api/file-manager/list?{query}"), lambda listing: self._fill(path, listing))

    def _ask(self, work, done):
        """Call Conscientia in the background, then show the outcome. One call at a time."""
        if self.busy:
            return
        self.busy = True

        def run():
            try:
                result, error = work(), ""
            except Exception as exc:  # always answer, or the panel would stay busy
                result, error = None, str(exc)

            def end():
                self.busy = False
                self.message.configure(text=error)
                if not error:
                    done(result)

            self.on_screen(end)

        self.in_background(run)
        self._poll()

    def _fill(self, path, listing):
        kept = self.selected["path"] if self.selected else None
        self.path, self.root = path, listing["root"]
        for child in self.list.winfo_children():
            child.destroy()
        self._rows = {}
        entries = listing["entries"]
        for entry in entries[:self.SHOWN]:
            folder = entry["type"] == "directory"
            row = ctk.CTkButton(self.list, text=("\u25b8 " if folder else "   ") + entry["name"], anchor="w", height=24,
                                fg_color="transparent", text_color="#DCE4EE" if folder else "#B8C4D0",
                                hover_color="#3A3D42", command=lambda entry=entry: self.select(entry))
            row.pack(fill="x")
            row.bind("<Double-Button-1>", lambda _event, entry=entry: self.open(entry), add="+")
            self._rows[entry["path"]] = row
        left = len(entries) - self.SHOWN
        if left > 0 or not entries:
            text = f"... and {left} more" if entries else "This folder is empty."
            ctk.CTkLabel(self.list, text=text, text_color="#9FB3C8").pack(anchor="w", padx=8)
        name = os.path.basename(self.root.rstrip("/\\")) or self.root
        self.place_label.configure(text=f"{name}/{path}" if path else name)
        self.up_button.configure(state="normal" if path else "disabled")
        self._mark(next((entry for entry in entries if entry["path"] == kept), None))

    def _mark(self, entry):
        self.selected = entry
        for path, row in self._rows.items():
            row.configure(fg_color="#1F6AA5" if entry and entry["path"] == path else "transparent")
        for button in self._selection_buttons:
            button.configure(state="normal" if entry else "disabled")

    # what the user does

    def select(self, entry):
        self._mark(entry)
        self.message.configure(text="")
        if entry["type"] == "file" and self.target():
            self.target().use_folder(self.folder)  # another widget may have handed over a file of its own folder
            self.target().use_file(entry["path"])

    def go_up(self):
        self.show(self.path.rpartition("/")[0])

    def do(self, action, _text=""):
        """Do one of ``ACTIONS``."""
        if action in self.ON_SELECTED and not self.selected:
            self.message.configure(text="Click a file first.")
        elif action == "open":
            self.open(self.selected)
        elif action == "rename":
            self.rename()
        elif action == "delete":
            self.delete()
        elif action == "refresh":
            self.refresh()
        else:
            self.create("file" if action == "new_file" else "directory")

    def open(self, entry):
        if entry["type"] == "directory":
            self.show(entry["path"])
            return
        try:
            open_file(self.root, entry["path"])
        except OSError as exc:
            self.message.configure(text=f"The file could not be opened: {exc}")

    def _inside(self, name):
        return f"{self.path}/{name}" if self.path else name

    def _ask_name(self, title, value=""):
        """Ask for the name of a file or folder; None when the user gives none."""
        name = (simpledialog.askstring(title, "Name:", initialvalue=value, parent=self.winfo_toplevel()) or "").strip()
        if "/" in name or "\\" in name:
            self.message.configure(text="A name can't have a slash.")
            return None
        return name or None

    def _change(self, action, body, done=lambda _result: None):
        def finish(result):
            done(result)
            self.refresh()
        self._ask(lambda: call(f"/api/file-manager/{action}", {**body, "folder": self.folder}), finish)

    def create(self, kind):
        name = self._ask_name("New folder" if kind == "directory" else "New file")
        if name:
            self._change("create", {"path": self._inside(name), "kind": kind})

    def rename(self):
        entry = self.selected
        name = self._ask_name("Rename", entry["name"])
        if name and name != entry["name"]:
            self._change("move", {"source_path": entry["path"], "destination_path": self._inside(name)},
                         lambda _result: self._let_go(entry))

    def delete(self):
        entry = self.selected
        what = f"the folder {entry['name']} and everything in it" if entry["type"] == "directory" else entry["name"]
        if messagebox.askyesno("Delete", f"Delete {what}? You can't undo this.", icon="warning", default="no",
                               parent=self.winfo_toplevel()):
            self._change("delete", {"path": entry["path"]}, lambda _result: self._let_go(entry))

    def _let_go(self, entry):
        """The entry has gone, so the conversation can't use it any more."""
        self.selected = None
        target = self.target()
        used = getattr(target, "file", "") or (target.inputs["path"].get() if isinstance(target, PartPanel) else "")
        if used and (used == entry["path"] or used.startswith(entry["path"] + "/")):
            target.use_file("")
