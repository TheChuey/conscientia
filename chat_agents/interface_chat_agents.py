"""HTTP interface for chat agents: ``/api/chat-agents``.

GET    /api/chat-agents/tools               the tools a chat agent can have, and which ones ask first
POST   /api/chat-agents/turns               send an agent one message; it works in the background
GET    /api/chat-agents/turns/{id}          how far it is, the question it waits on, or its reply
POST   /api/chat-agents/turns/{id}/answer   allow or refuse the tool call it waits on
DELETE /api/chat-agents/turns/{id}          stop it
"""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request

from chat_agents.logic_chat_agents import chat_agents
from chat_agents.schemas_chat_agents import Answer, ChatTool, TurnRequest, TurnStatus

__all__ = ["router"]

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _only_from_this_computer(request: Request) -> None:
    """An agent can use tools on this computer, so a website that is open in the browser may not start one."""
    origin = request.headers.get("origin")
    if origin is not None and urlsplit(origin).hostname not in LOCAL_HOSTS:
        raise HTTPException(status_code=403, detail="Chat agents can only be used from this computer.")


router = APIRouter(prefix="/api/chat-agents", tags=["Chat agents"], dependencies=[Depends(_only_from_this_computer)])


def _invoke(func, *args):
    try:
        return func(*args)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tools")
def list_tools() -> dict[str, list[ChatTool]]:
    return {"tools": chat_agents.tools()}


@router.post("/turns", status_code=201)
def start_turn(request: TurnRequest) -> TurnStatus:
    return _invoke(chat_agents.start, request)


@router.get("/turns/{turn_id}")
def turn_status(turn_id: str) -> TurnStatus:
    return _invoke(chat_agents.status, turn_id)


@router.post("/turns/{turn_id}/answer")
def answer_question(turn_id: str, answer: Answer) -> TurnStatus:
    return _invoke(chat_agents.answer, turn_id, answer.question_id, answer.allow)


@router.delete("/turns/{turn_id}")
def stop_turn(turn_id: str) -> TurnStatus:
    return _invoke(chat_agents.stop, turn_id)
