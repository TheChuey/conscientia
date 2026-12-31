# Desktop window that runs a Conscientia part

`main.py` is a CustomTkinter window. Its button runs the `file-reader` part and shows the passages it picks.
`conscientia_client.py` is the connection, and it works with any CustomTkinter window.
`PartPanel` in the same file is a ready-made chat with one part, and `ChatAgentPanel` is a chat with an agent of your own.
`FileManagerPanel` shows the files of a folder and hands the clicked one to such a chat.
`press` lets a button of your own work on these panels.

1. Start Ollama and Conscientia (`python server.py`). The part uses Conscientia's default model unless its
   `agent.yaml` names another.
2. Put a text file in the Conscientia workspace (by default `file_manager/workspace/`).
3. Run the window:

   ```powershell
   python -m pip install customtkinter
   python examples/desktop_ui/main.py
   ```

Set `CONSCIENTIA_URL` if the server is not at `http://127.0.0.1:8000`.

Limits: `command-runner` needs a list of commands, so it cannot run from a window yet. Parts answer in one reply, so there is no live progress. It does not run squads yet.
