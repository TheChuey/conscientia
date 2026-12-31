"""Data definitions of the chat agents component."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=100_000)


class TurnRequest(BaseModel):
    """One message to an agent. The window or the builder holds the agent and the conversation, not the server."""

    message: str = Field(min_length=1, max_length=100_000)
    instructions: str = Field(default="", max_length=50_000)
    tools: list[str] = Field(default_factory=list, max_length=30)
    model: str = Field(default="", max_length=200)  # empty: Conscientia's default model
    folder: str = Field(default="", max_length=1000)  # empty: the folder set in the File Manager
    history: list[ChatMessage] = Field(default_factory=list, max_length=200)  # oldest first


class ToolUse(BaseModel):
    tool: str
    args: Any = None
    error: str = ""


class ToolQuestion(BaseModel):
    """A tool call that waits for the user's yes or no."""

    id: str
    tool: str
    args: dict[str, Any]


class TurnStatus(BaseModel):
    id: str
    state: Literal["running", "asking", "done", "failed", "stopped"]
    activity: str = ""  # the tool that runs now
    question: ToolQuestion | None = None
    reply: str = ""
    error: str = ""
    tools_used: list[ToolUse] = Field(default_factory=list)
    tools_left_out: list[str] = Field(default_factory=list)  # more than the model's profile allows, or not registered


class Answer(BaseModel):
    question_id: str
    allow: bool


class ChatTool(BaseModel):
    name: str
    description: str
    asks: bool  # every call waits for the user's yes
