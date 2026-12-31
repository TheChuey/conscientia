"""Runs one message to a chat agent at a time in a thread of its own, and asks the user before a tool changes anything."""
from __future__ import annotations

import functools
import threading
import time
import uuid
from typing import Any, Callable

from chat_agents.schemas_chat_agents import ChatMessage, ChatTool, ToolQuestion, ToolUse, TurnRequest, TurnStatus
from core_engine.interface_core_engine import (
    ROUNDS_EXHAUSTED_REPLY,
    Agent,
    AgentProfile,
    AgentTurnStopped,
    apply_model_limits,
    context_window,
    model_catalog,
    tool_catalog,
)
from file_manager.interface_file_manager import file_backend

# Tools that only read, or that ask the user themselves. Every other tool waits for the user's yes, so that a new,
# custom or MCP tool is never run unseen.
FREE_TOOLS = frozenset({
    "agent_info", "ask_user_window", "calculator", "extract_docstrings", "factual_lookup", "find_in_page", "find_in_pdf",
    "get_knowledge_catalog", "internet_Search_URL_finder", "list_knowledge_branch_documents", "map_files", "open_pdf",
    "page_links", "project_status", "read_coding_scratchpad", "read_document", "read_file",
    "read_knowledge_branch_document", "read_pdf_pages", "scrape_urls", "search_knowledge_branch", "search_workspace",
})
# Tools that need a squad run or a chat session of Conscientia's own pages.
SQUAD_TOOLS = frozenset({
    "check_evidence_notes", "check_pdf_results", "check_topic_breakdown", "check_topic_readings", "check_web_results",
    "choose_topic_sources", "clear_squad_scratchpad", "read_artifact", "read_chat_scratchpad", "read_squad_scratchpad",
    "write_chat_scratchpad", "write_squad_scratchpad",
})

DEFAULT_INSTRUCTIONS = "You are a helpful assistant. Answer in plain words."
TURN_SECONDS = 600  # the user's time to answer questions does not count
ANSWER_SECONDS = 300
ABANDONED_SECONDS = 60  # nobody asks for the status any more: the window was closed
KEEP_SECONDS = 600
HISTORY_SHARE = 0.5  # of the model's context window


def _text(tool: dict[str, Any]) -> str:
    """What the model is told about a tool, in one text."""
    text = tool_catalog.prompt_text(tool["name"]) or tool["description"] or ""
    return text if isinstance(text, str) else " ".join(map(str, text))


def _recent(history: list[ChatMessage], room: int) -> list[dict[str, str]]:
    """The newest messages that fit in ``room`` tokens, from a message of the user on."""
    kept: list[dict[str, str]] = []
    for message in reversed(history):
        entry = {"role": message.role, "content": message.content}
        if context_window.estimate_request([entry, *kept], "") > room:
            break
        kept.insert(0, entry)
    while kept and kept[0]["role"] != "user":
        kept.pop(0)
    return kept


class Turn:
    """One message and the agent's work on it."""

    def __init__(self, request: TurnRequest) -> None:
        self.id = uuid.uuid4().hex
        self.request = request
        self.seen = time.monotonic()
        self.ended: float | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._answered = threading.Event()
        self._allowed = False
        self._question: ToolQuestion | None = None
        self._state = "running"
        self._activity = ""
        self._reply = ""
        self._error = ""
        self._left_out: list[str] = []
        self._agent: Agent | None = None

    def start(self) -> None:
        threading.Thread(target=self._run, name=f"chat-agent-{self.id[:8]}", daemon=True).start()

    def status(self) -> TurnStatus:
        with self._lock:
            self.seen = time.monotonic()
            events = list(self._agent.tool_events) if self._agent else []
            return TurnStatus(
                id=self.id, state=self._state, activity=self._activity, question=self._question,
                reply=self._reply, error=self._error, tools_left_out=self._left_out,
                tools_used=[ToolUse(tool=e["tool"], args=e["args"], error=e.get("error", "")) for e in events],
            )

    def answer(self, question_id: str, allow: bool) -> None:
        with self._lock:
            if self._question is None or self._question.id != question_id:
                raise ValueError("This question was already answered.")
            self._allowed = allow
            self._question = None
            self._state = "running"
            self._answered.set()

    def stop(self) -> None:
        """End the turn at once. A model call that runs can't be broken off: it ends unseen, and no tool runs after it."""
        self._stop.set()
        self._end("stopped")

    def _end(self, state: str, reply: str = "", error: str = "") -> None:
        with self._lock:
            if self.ended is None:
                self._state, self._reply, self._error, self._question = state, reply, error, None
                self.ended = time.monotonic()

    def _should_stop(self) -> bool:
        return self._stop.is_set() or time.monotonic() - self.seen > ABANDONED_SECONDS

    def _ask(self, name: str, args: dict[str, Any]) -> bool:
        """Wait for the user's yes. No answer in time is a no."""
        with self._lock:
            if self.ended is not None:
                return False
            self._answered.clear()
            self._allowed = False
            self._question = ToolQuestion(id=uuid.uuid4().hex, tool=name, args=args)
            self._state = "asking"
        asked = time.monotonic()
        while not self._answered.wait(0.2):
            if self._should_stop() or time.monotonic() - asked > ANSWER_SECONDS:
                break
        with self._lock:
            allowed = self._allowed
            if self.ended is None:
                self._question = None
                self._state = "running"
        self._agent.deadline += time.monotonic() - asked
        return allowed

    def _guard(self, name: str, function: Callable) -> Callable:
        @functools.wraps(function)
        def guarded(*args: Any, **kwargs: Any) -> Any:
            if self._should_stop():
                raise PermissionError("The user stopped the agent.")
            if name not in FREE_TOOLS and not self._ask(name, kwargs):
                raise PermissionError("The user did not allow this call. Do not try it again; answer without it.")
            self._activity = name
            try:
                return function(*args, **kwargs)
            finally:
                self._activity = ""

        return guarded

    def _run(self) -> None:
        state, reply, error = "done", "", ""
        try:
            with file_backend.using_folder(self.request.folder.strip()):
                reply = self._think()
            if reply == ROUNDS_EXHAUSTED_REPLY:
                state, reply, error = "failed", "", "The agent kept calling tools without giving an answer."
            elif not reply.strip():
                state, error = "failed", "The model gave an empty answer. Try again, or use another model."
        except AgentTurnStopped as exc:
            state, error = ("stopped", "") if exc.reason == "cancelled" else ("failed", str(exc))
        except Exception as exc:  # shown to the user: Ollama is off, the model is missing, the folder is gone
            state, error = "failed", str(exc) or type(exc).__name__
        self._end(state, reply, error)

    def _think(self) -> str:
        request = self.request
        model = request.model.strip() or model_catalog.list_models()["default"]
        profile = AgentProfile(
            id="chat-agent", name="Chat agent", mode="agent" if request.tools else "chat", tools=request.tools,
            system_prompt=request.instructions.strip() or DEFAULT_INSTRUCTIONS,
        )
        agent = Agent(model=model, tools=[], profile=profile)
        apply_model_limits(agent, profile, model)
        agent.correct_fake_calls = True
        agent.should_stop = self._should_stop
        agent.deadline = time.monotonic() + TURN_SECONDS
        agent.tools = {name: self._guard(name, function) for name, function in agent.tools.items()}
        agent.messages = [{"role": "system", "content": profile.system_prompt},
                          *_recent(request.history, int(agent.num_ctx * HISTORY_SHARE))]
        with self._lock:
            self._agent = agent
            self._left_out = [*agent.tools_dropped, *agent.tools_missing]
        return agent.think(request.message)


class ChatAgents:
    """The turns that run or ended a short while ago."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._turns: dict[str, Turn] = {}

    def tools(self) -> list[ChatTool]:
        return [
            ChatTool(name=tool["name"], description=_text(tool),
                     asks=tool["name"] not in FREE_TOOLS)
            for tool in tool_catalog.list_tools() if tool["name"] not in SQUAD_TOOLS
        ]

    def start(self, request: TurnRequest) -> TurnStatus:
        squad_only = SQUAD_TOOLS.intersection(request.tools)
        if squad_only:
            raise ValueError(f"These tools only work in a squad: {', '.join(sorted(squad_only))}")
        turn = Turn(request)
        with self._lock:
            now = time.monotonic()
            self._turns = {id: old for id, old in self._turns.items()
                           if old.ended is None or now - old.ended < KEEP_SECONDS}
            self._turns[turn.id] = turn
        turn.start()
        return turn.status()

    def _get(self, turn_id: str) -> Turn:
        with self._lock:
            if turn_id not in self._turns:
                raise FileNotFoundError("This message is no longer known. Conscientia may have been restarted.")
            return self._turns[turn_id]

    def status(self, turn_id: str) -> TurnStatus:
        return self._get(turn_id).status()

    def answer(self, turn_id: str, question_id: str, allow: bool) -> TurnStatus:
        turn = self._get(turn_id)
        turn.answer(question_id, allow)
        return turn.status()

    def stop(self, turn_id: str) -> TurnStatus:
        turn = self._get(turn_id)
        turn.stop()
        return turn.status()


chat_agents = ChatAgents()
