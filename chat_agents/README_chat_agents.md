# chat_agents

Runs the **Chat agent** widget: in the builder's **Try it**, in its Preview and in the exported window.

| File | Holds |
| --- | --- |
| `interface_chat_agents.py` | The routes under `/api/chat-agents`. No other component uses this one. |
| `schemas_chat_agents.py` | A message to an agent, its status, a tool question. |
| `logic_chat_agents.py` | `ChatAgents`: each message runs in a thread; `Turn` is one of them. |

- The server keeps no agents and no conversations. Each message brings the instructions, tools, model, folder and earlier messages.
- Earlier messages fill at most half of the model's context window. The oldest are left out first.
- Tools in `FREE_TOOLS` only read, or ask the user themselves. Every other tool, also a new or MCP one, waits for the user's yes
  on each call. No answer within 5 minutes is a no.
- Tools in `SQUAD_TOOLS` need a squad run, so a chat agent can't have them.
- File tools reach only the agent's folder, or the File Manager's folder when it has none.
- Stopping a turn ends it at once and no tool runs after it. The model call that was running ends in the background, and the
  next message waits for it.
- A turn ends by itself when nobody has asked for its status for a minute, because its window was closed.
