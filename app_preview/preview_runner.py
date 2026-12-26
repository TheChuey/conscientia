"""Runs the designed app and reopens its window where the last one was.

    python preview_runner.py main.py position.txt

The builder restarts the preview after each change to the design, so without this the window would jump around.
"""
import runpy
import sys
import tkinter
from pathlib import Path

main, position_file = sys.argv[1], Path(sys.argv[2])
original_mainloop = tkinter.Misc.mainloop


def mainloop(self, n=0):
    window = self.winfo_toplevel()
    try:
        x, y = map(int, position_file.read_text().split())
        tkinter.Wm.wm_geometry(window, f"+{x}+{y}")
    except (OSError, ValueError):
        pass  # the first time there is no position yet

    def remember(event):
        if event.widget is window and window.state() == "normal":
            position_file.write_text(f"{window.winfo_x()} {window.winfo_y()}")

    window.bind("<Configure>", remember, add="+")
    original_mainloop(self, n)


tkinter.Misc.mainloop = mainloop
sys.argv = [main]
sys.path[0] = str(Path(main).resolve().parent)
runpy.run_path(main, run_name="__main__")
