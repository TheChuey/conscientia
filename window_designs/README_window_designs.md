# window_designs

Keeps the Python windows that are designed in the builder, so they can be opened again.

| File | Holds |
| --- | --- |
| `interface_window_designs.py` | The routes under `/api/window-designs`. No other component uses this one. |
| `schemas_window_designs.py` | A design: its name, framework, widgets and uploaded files. |
| `logic_window_designs.py` | `WindowDesigns`: one JSON file for each design in `library/windows/`. |

- The file name comes from the design's name. Saving over another design has to be confirmed, and moves that one to `library/.trash`.
- Deleting moves the file to `library/.trash`.
- The widgets are the builder's own data (`builder/src/canvas/canvas.js`). The server stores them without reading them.
