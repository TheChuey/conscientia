# builder_launcher

`python server.py` starts the builder (`../builder/`) with Conscientia, and stops it when Conscientia stops.

| File | Holds |
| --- | --- |
| `interface_builder_launcher.py` | `builder`, with `start()` and `stop()`. There are no routes. |
| `logic_builder_launcher.py` | `BuilderLauncher`: installs the builder's libraries when needed and runs Node. |

- It does the same as `npm install` and `npm run start:conscientia`, in the background. Conscientia doesn't wait for it.
- `npm install` runs only when `builder/node_modules` is missing, incomplete or older than `builder/package-lock.json`.
- The builder is not started when Node.js is missing or port 3000 is in use. The terminal says so, and Conscientia runs without it.
- Node's own output stays hidden, except the last lines when something goes wrong.
- `server.py` starts it in its main process, so the restart after a change to a Python file leaves the builder running.
- If Conscientia is killed instead of closed, the builder notices that and ends itself.
