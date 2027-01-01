"""Widgets that work with the conversations of conscientia_client.py in the same window.

``FilePickerPanel`` hands a file to a conversation and ``SearchPanel`` sends it what was typed. ``ProgressPanel`` shows
that it is working and ``StepsPanel`` sends it a list of messages, one after the other. ``target`` names the
conversation; "auto" is the first one of the window. ``GalleryPanel`` and ``AudioPanel`` show the images and play the
sounds of a folder.
"""

import os
import time
import urllib.parse
from tkinter import filedialog

import customtkinter as ctk

from conscientia_client import BOX_COLORS, POLL_MS, _ChatPanel, _Panel, call

SOFT = "#9FB3C8"
WARNING = "#FFB4A9"
IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
SOUNDS = (".mp3", ".wav", ".ogg", ".flac")


class _TargetPanel(_Panel):
    """A panel that works with one conversation of the window."""

    needs_files = False  # the conversation has to take files

    def __init__(self, master, target="auto", **kwargs):
        super().__init__(master, **kwargs)
        self.target = target
        self._after = None

    def conversation(self):
        return next((panel for panel in self.panels() if isinstance(panel, _ChatPanel) and
                     (panel.takes_files or not self.needs_files) and self.target in ("auto", panel.name)), None)

    def _later(self, job):
        self._after = self.after(POLL_MS, job)

    def destroy(self):
        if self._after:
            self.after_cancel(self._after)
        super().destroy()


def _heading(master, text):
    return ctk.CTkLabel(master, text=text, text_color="#FFFFFF", anchor="w", font=ctk.CTkFont(weight="bold"))


class FilePickerPanel(_TargetPanel):
    """Choose one file of the computer for a conversation, which then works in the folder of that file."""

    needs_files = True

    def __init__(self, master, title, target="auto", **kwargs):
        super().__init__(master, target, **kwargs)
        self.path = ""
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", expand=True, padx=12, pady=6)
        ctk.CTkButton(row, text="Choose file", width=90, command=self.choose).pack(side="right", padx=(8, 0))
        self.clear_button = ctk.CTkButton(row, text="x", width=24, fg_color="transparent", text_color="#DCE4EE",
                                          command=lambda: self.use(""))
        self.title = title
        self.label = ctk.CTkLabel(row, text=title, text_color=SOFT, anchor="w")
        self.label.pack(side="left", fill="x", expand=True)

    def choose(self):
        path = filedialog.askopenfilename(parent=self.winfo_toplevel(), initialdir=os.path.dirname(self.path) or None)
        if path:
            self.use(path)

    def use(self, path):
        conversation = self.conversation()
        if not conversation:
            self.label.configure(text="The window has no agent or part that takes files.", text_color=WARNING)
            return
        self.path = path
        folder, name = os.path.split(path)
        if path:
            conversation.use_folder(folder)
            self.clear_button.pack(side="right")
        else:
            self.clear_button.pack_forget()
        conversation.use_file(name)
        self.label.configure(text=name or self.title, text_color="#DCE4EE" if name else SOFT)


class SearchPanel(_TargetPanel):
    """A box whose text is sent to a conversation, with ``before`` in front of it."""

    def __init__(self, master, placeholder, before="", target="auto", **kwargs):
        super().__init__(master, target, **kwargs)
        self.before = before
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", expand=True, padx=12, pady=6)
        ctk.CTkButton(row, text="Search", width=70, command=self.search).pack(side="right", padx=(8, 0))
        self.entry = ctk.CTkEntry(row, placeholder_text=placeholder, **BOX_COLORS)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda _event: self.search())
        self.message = ctk.CTkLabel(self.entry, text="", text_color=WARNING, fg_color=BOX_COLORS["fg_color"], anchor="w")

    def search(self):
        text, conversation = self.entry.get().strip(), self.conversation()
        problem = ""
        if not conversation:
            problem = "The window has no agent or part to ask."
        elif conversation.busy:
            problem = "Wait for the answer first."
        elif text:
            conversation.ask(f"{self.before.strip()} {text}".strip())
        if problem:  # over what was typed, for a moment
            self.message.configure(text=problem)
            self.message.place(x=8, rely=0.1, relwidth=0.95, relheight=0.8)
            if self._after:
                self.after_cancel(self._after)
            self._after = self.after(2500, self.message.place_forget)


class ProgressPanel(_TargetPanel):
    """Shows if a conversation is working and for how long. How far it is, is only known for the steps of a StepsPanel."""

    def __init__(self, master, target="auto", **kwargs):
        super().__init__(master, target, **kwargs)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", expand=True, padx=12, pady=6)
        self.label = ctk.CTkLabel(row, text="Ready", text_color="#DCE4EE", anchor="w", width=130)
        self.label.pack(side="left", padx=(0, 8))
        self.bar = ctk.CTkProgressBar(row)
        self.bar.pack(side="left", fill="x", expand=True)
        self.bar.set(0)
        self._started = None
        self._moving = False
        self._later(self._watch)

    def _watch(self):
        conversation = self.conversation()
        progress = conversation.progress if conversation else None
        working = bool(conversation and (conversation.busy or progress))
        if working:
            self._started = self._started or time.monotonic()
            seconds = int(time.monotonic() - self._started)
            self.label.configure(text=f"Step {progress[0] + 1} of {progress[1]}, {seconds} s" if progress else f"Working, {seconds} s")
            self._move(not progress)
            if progress:
                self.bar.set(progress[0] / progress[1])
        elif self._started:
            seconds = round(time.monotonic() - self._started)
            self._started = None
            self._move(False)
            failed = not conversation or conversation.failed
            self.bar.set(0 if failed else 1)
            self.label.configure(text="Failed or stopped" if failed else f"Done in {seconds} s")
        self._later(self._watch)

    def _move(self, moving):
        if moving == self._moving:
            return
        self._moving = moving
        self.bar.configure(mode="indeterminate" if moving else "determinate")
        self.bar.start() if moving else self.bar.stop()


class StepsPanel(_TargetPanel):
    """A checklist. Each step is a message to a conversation, sent when the one before it is answered."""

    MARKS = {"open": ("\u25cb", SOFT), "now": ("\u25cf", "#4DA3E0"), "done": ("\u2713", "#6CC08B"), "failed": ("\u2715", WARNING)}

    def __init__(self, master, title, steps, target="auto", **kwargs):
        super().__init__(master, target, **kwargs)
        self.steps = list(steps)
        self._index = None  # the step that runs
        self._stopped = False
        self._used = None  # the conversation that answers

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(8, 0))
        self.button = ctk.CTkButton(header, text="Run", width=60, height=26, command=self._pressed)
        self.button.pack(side="right")
        _heading(header, title).pack(side="left", fill="x", expand=True)
        self.message = ctk.CTkLabel(self, text="", text_color=WARNING, anchor="w", height=0)
        self.message.pack(side="bottom", fill="x", padx=12)
        self.list = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=4, pady=4)
        self._rows = []
        for step in self.steps:
            row = ctk.CTkFrame(self.list, fg_color="transparent")
            row.pack(fill="x", pady=1)
            mark = ctk.CTkLabel(row, text="", width=20)
            mark.pack(side="left", anchor="n")
            text = ctk.CTkLabel(row, text=step, text_color="#DCE4EE", anchor="w", justify="left")
            text.pack(side="left", fill="x", expand=True)
            self._rows.append((mark, text))
        self.list.bind("<Configure>", lambda _event: self._wrap(), add="+")
        self._mark_all("open")

    def _wrap(self):
        width = int(self.list.winfo_width() / ctk.ScalingTracker.get_widget_scaling(self)) - 40
        for _mark, text in self._rows:
            text.configure(wraplength=max(60, width))

    def _mark(self, index, state):
        mark, color = self.MARKS[state]
        self._rows[index][0].configure(text=mark, text_color=color)

    def _mark_all(self, state):
        for index in range(len(self._rows)):
            self._mark(index, state)

    def _pressed(self):
        if self._index is not None:
            self._stopped = True
            self._used.stop()
            return
        conversation = self.conversation()
        if not conversation or conversation.busy or not self.steps:
            self.message.configure(text="Wait for the answer first." if conversation and self.steps else
                                   "The window has no agent or part to ask." if self.steps else "There are no steps.")
            return
        self.message.configure(text="")
        self._mark_all("open")
        self._used, self._index, self._stopped = conversation, 0, False
        self.button.configure(text="Stop")
        self._send()

    def _send(self):
        self._used.progress = (self._index, len(self.steps))
        self._mark(self._index, "now")
        if self._used.ask(self.steps[self._index]):
            self._later(self._wait)
        else:  # the conversation said what is missing
            self._end("failed")

    def _wait(self):
        if self._used.closed:
            return
        if self._used.busy:
            self._later(self._wait)
        elif self._used.failed or self._stopped:
            # a part can't be stopped while it works, so its step may be done
            self._end("failed" if self._used.failed else "done")
        else:
            self._mark(self._index, "done")
            self._index += 1
            if self._index < len(self.steps):
                self._send()
            else:
                self._end()

    def _end(self, state=""):
        if state:
            self._mark(self._index, state)
        if state == "failed":
            self._used.failed = True
        self._index = None
        self._used.progress = None
        self.button.configure(text="Run")


class _FolderPanel(_Panel):
    """The files of one kind in a folder, which is the one set in Conscientia's File Manager when ``folder`` is empty."""

    KINDS = ()

    def __init__(self, master, title, folder="", **kwargs):
        super().__init__(master, **kwargs)
        self.folder = folder
        self._shown = None  # the names and sizes on screen
        self.header = ctk.CTkFrame(self, fg_color="transparent")
        self.header.pack(fill="x", padx=12, pady=(8, 0))
        _heading(self.header, title).pack(side="left", fill="x", expand=True)
        self.message = ctk.CTkLabel(self, text="", text_color=SOFT, anchor="w", height=0)
        self.message.pack(side="bottom", fill="x", padx=12)
        self.list = ctk.CTkScrollableFrame(self, fg_color="#23262B")
        self.list.pack(fill="both", expand=True, padx=8, pady=8)
        self.after(50, self.refresh)

    def refresh(self):
        query = urllib.parse.urlencode({"folder": self.folder})
        self.load(lambda: call(f"/api/file-manager/list?{query}", timeout=30), self._listed)

    files_changed = refresh

    def _listed(self, listing):
        if listing is None:
            self.message.configure(text="Could not read the folder. Is Conscientia running?")
            return
        files = [entry for entry in listing["entries"] if entry["type"] == "file" and entry["name"].lower().endswith(self.KINDS)]
        shown = (listing["root"], [(entry["name"], entry.get("size"), entry.get("modified")) for entry in files])
        if shown == self._shown:
            return
        self._shown = shown
        self.message.configure(text="" if files else "The folder has none yet.")
        for child in self.list.winfo_children():
            child.destroy()
        self.fill([os.path.join(listing["root"], entry["name"]) for entry in files])

    def fill(self, paths):
        """Show the files."""
        raise NotImplementedError


class GalleryPanel(_FolderPanel):
    """The images of a folder. Clicking one shows it large."""

    KINDS = IMAGES
    SMALL = 96
    SHOWN = 60  # more make the window slow

    def __init__(self, master, title, folder="", **kwargs):
        super().__init__(master, title, folder, **kwargs)
        self.paths = []
        self._cells = []
        self._columns = 0
        self._large = None
        self._at = 0
        self.list.bind("<Configure>", lambda _event: self._arrange(), add="+")

    def _open(self, path, size):
        from PIL import Image, ImageOps  # only windows with a gallery need Pillow
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            image.thumbnail(size)
            return image.convert("RGBA")

    def _picture(self, image):
        scale = ctk.ScalingTracker.get_widget_scaling(self)
        return ctk.CTkImage(image, size=(max(1, int(image.width / scale)), max(1, int(image.height / scale))))

    def fill(self, paths):
        self.close_large()
        self.paths, self._cells = paths[:self.SHOWN], []
        for index, path in enumerate(self.paths):
            name = os.path.basename(path)
            cell = ctk.CTkButton(self.list, text=name if len(name) <= 14 else name[:12] + "...", compound="top", width=self.SMALL + 12,
                                 height=self.SMALL + 30, fg_color="transparent", hover_color="#3A3D42", text_color="#DCE4EE",
                                 font=ctk.CTkFont(size=11), command=lambda index=index: self.show_large(index))
            self._cells.append(cell)
        self._columns = 0
        self._arrange()
        if len(paths) > self.SHOWN:
            self.message.configure(text=f"The first {self.SHOWN} of {len(paths)} images")
        self._load_small(0, self._cells)

    def _load_small(self, index, cells):
        """One after the other, so a big folder doesn't fill the memory."""
        if index >= len(cells):
            return

        def done(image):
            if cells is not self._cells:
                return  # other images are shown now
            if image:
                cells[index].configure(image=self._picture(image))
            else:
                cells[index].configure(text="Can't show\n" + cells[index].cget("text"))
            self._load_small(index + 1, cells)

        self.load(lambda: self._open(self.paths[index], (self.SMALL, self.SMALL)), done)

    def _arrange(self):
        width = self.list.winfo_width() / ctk.ScalingTracker.get_widget_scaling(self)
        columns = max(1, int(width // (self.SMALL + 20)))
        if columns != self._columns:
            self._columns = columns
            for index, cell in enumerate(self._cells):
                cell.grid(row=index // columns, column=index % columns, padx=2, pady=2, sticky="n")

    def show_large(self, index):
        self.close_large()
        self._at = index % len(self.paths)
        self._large = ctk.CTkFrame(self, fg_color="#23262B")
        self._large.place(relx=0, rely=0, relwidth=1, relheight=1)
        bar = ctk.CTkFrame(self._large, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=8, pady=8)
        ctk.CTkButton(bar, text="Back", width=60, command=self.close_large).pack(side="left")
        ctk.CTkButton(bar, text=">", width=32, command=lambda: self.show_large(self._at + 1)).pack(side="right")
        ctk.CTkButton(bar, text="<", width=32, command=lambda: self.show_large(self._at - 1)).pack(side="right", padx=4)
        path = self.paths[self._at]
        ctk.CTkLabel(bar, text=os.path.basename(path), text_color="#DCE4EE").pack(side="left", fill="x", expand=True, padx=8)
        picture = ctk.CTkLabel(self._large, text="")
        picture.pack(fill="both", expand=True)
        frame, size = self._large, (max(50, self.winfo_width() - 20), max(50, self.winfo_height() - 70))

        def done(image):
            if frame is self._large:
                picture.configure(**({"image": self._picture(image)} if image else {"text": "This image can't be shown."}))

        self.load(lambda: self._open(path, size), done)

    def close_large(self):
        if self._large:
            self._large.destroy()
            self._large = None


class AudioPanel(_FolderPanel):
    """Plays the sounds of a folder. It needs the library pygame-ce."""

    KINDS = SOUNDS
    _playing = None  # the panel whose sound is loaded, because there is one player for the whole app

    def __init__(self, master, title, folder="", **kwargs):
        super().__init__(master, title, folder, **kwargs)
        self.path = ""
        self.length = 0
        self._from = 0  # where in the sound the playing started
        self._state = "stopped"
        self._dragging = False
        self._rows = {}
        self._after = None

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=8, pady=(0, 8), before=self.message)
        self.button = ctk.CTkButton(bar, text="Play", width=60, state="disabled", command=self.play_or_pause)
        self.button.pack(side="left")
        self.time = ctk.CTkLabel(bar, text="0:00", text_color="#DCE4EE", width=80)
        self.time.pack(side="right")
        self.slider = ctk.CTkSlider(bar, from_=0, to=1, state="disabled")
        self.slider.set(0)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        self.slider.bind("<ButtonPress-1>", lambda _event: setattr(self, "_dragging", True), add="+")
        self.slider.bind("<ButtonRelease-1>", lambda _event: self._jump(), add="+")

    def fill(self, paths):
        self._rows = {}
        for path in paths:
            row = ctk.CTkButton(self.list, text=os.path.basename(path), anchor="w", height=26, text_color="#DCE4EE",
                                hover_color="#3A3D42", command=lambda path=path: self.play(path))
            row.pack(fill="x")
            self._rows[path] = row
        if self.path and self.path not in self._rows:
            self.stop()
        self._mark()

    def _mark(self):
        for path, row in self._rows.items():
            row.configure(fg_color="#1F6AA5" if path == self.path else "transparent")

    def _music(self):
        """The player, or None after saying why there is none."""
        try:
            import pygame  # only windows with a player need it
        except ImportError:
            self.message.configure(text="Playing needs pygame-ce: python -m pip install pygame-ce", text_color=WARNING)
            return None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error as exc:
            self.message.configure(text=f"This computer can't play sound: {exc}", text_color=WARNING)
            return None
        return pygame.mixer

    def play(self, path):
        mixer = self._music()
        if not mixer:
            return
        other = AudioPanel._playing
        if other and other is not self and not other.closed:
            other.stop()
        try:
            mixer.music.load(path)
            mixer.music.play()
        except Exception as exc:  # pygame.error, which can't be named before pygame is there
            self.stop()
            self.message.configure(text=f"Can't play {os.path.basename(path)}: {exc}", text_color=WARNING)
            return
        AudioPanel._playing = self
        self.message.configure(text="")
        self.path, self.length, self._from, self._state = path, 0, 0, "playing"
        self._mark()
        self.button.configure(text="Pause", state="normal")
        self.slider.configure(state="disabled")

        def measured(length):
            if self.path == path and length:
                self.length = length
                self.slider.configure(state="normal")

        self.load(lambda: mixer.Sound(path).get_length(), measured)
        self._watch()

    def play_or_pause(self):
        mixer = self._music()
        if not mixer or not self.path:
            return
        if self._state == "playing":
            mixer.music.pause()
            self._state = "paused"
        elif self._state == "paused":
            mixer.music.unpause()
            self._state = "playing"
        else:
            self.play(self.path)
            return
        self.button.configure(text="Pause" if self._state == "playing" else "Play")

    def stop(self):
        if AudioPanel._playing is self:
            self._music().music.stop()
            self._music().music.unload()  # or Windows keeps the file locked
            AudioPanel._playing = None
        self._state = "stopped"
        if self.path not in self._rows:
            self.path = ""
        self.button.configure(text="Play", state="normal" if self.path else "disabled")
        self.slider.set(0)
        self.slider.configure(state="disabled")
        self._mark()

    def _position(self, mixer):
        return self._from + max(0, mixer.music.get_pos()) / 1000

    def _jump(self):
        self._dragging = False
        if self._state == "stopped" or not self.length:
            return
        mixer = self._music()
        self._from = self.slider.get() * self.length
        mixer.music.play(start=self._from)
        if self._state == "paused":
            mixer.music.pause()

    def _watch(self):
        if self._after:
            self.after_cancel(self._after)
            self._after = None
        if self._state == "stopped":
            return
        mixer = self._music()
        if self._state == "playing" and not mixer.music.get_busy():
            self.stop()
            return
        position = self._position(mixer)
        if self.length and not self._dragging:
            self.slider.set(min(1, position / self.length))
        self.time.configure(text=f"{_clock(position)} / {_clock(self.length)}" if self.length else _clock(position))
        self._after = self.after(200, self._watch)

    def destroy(self):
        if self._after:
            self.after_cancel(self._after)
        if AudioPanel._playing is self:
            self._music().music.stop()
            AudioPanel._playing = None
        super().destroy()


def _clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"
