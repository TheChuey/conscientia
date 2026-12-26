# app_preview

Runs the window that is designed in the builder, without exporting it first. The builder's **Preview** button uses it.

| File | Holds |
| --- | --- |
| `interface_app_preview.py` | The routes: `POST`, `GET` and `DELETE /api/app-preview`. Also `app_preview`, which `server.py` closes when it stops. |
| `schemas_app_preview.py` | The files the builder sends and the status it gets back. |
| `logic_app_preview.py` | `AppPreview`: writes the files to a temporary folder and runs `main.py` with Conscientia's own Python. |
| `preview_runner.py` | Runs as a separate process. It reopens the window where the last one was. |

- There is one preview at a time. A new start closes the window that is open.
- The app needs the libraries in its `requirements.txt`, such as `customtkinter`, in the Python that runs Conscientia. If
  one is missing, the status has the command that installs them.
- The routes run the code they are sent, so they refuse requests that come from a website.
- The window and its temporary folder go away when Conscientia stops.
