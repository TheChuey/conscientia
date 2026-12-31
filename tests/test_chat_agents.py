"""Chat agents: the builder's Chat agent widget, with a scripted model in place of Ollama."""
import threading
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from chat_agents import interface_chat_agents as interface
from chat_agents import logic_chat_agents as logic
from core_engine import logic_core_engine as engine

URL = "/api/chat-agents"


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(interface.router)
    return TestClient(app)


@pytest.fixture
def model(monkeypatch):
    """Scripted replies; returns the requests the model got."""
    script, requests = [], []

    def chat(**kwargs):
        requests.append({**kwargs, "messages": [dict(m) for m in kwargs["messages"]]})
        reply = script.pop(0)
        return {"message": reply(kwargs) if callable(reply) else reply}

    monkeypatch.setattr(engine, "serialized_ollama_chat", chat)
    chat.script, chat.requests = script, requests
    return chat


def says(text):
    return {"role": "assistant", "content": text}


def calls(tool, **args):
    return {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": tool, "arguments": args}}]}


def wait(client, turn_id, *states):
    for _ in range(100):
        status = client.get(f"{URL}/turns/{turn_id}").json()
        if status["state"] in states:
            return status
        time.sleep(0.05)
    raise AssertionError(status)


def send(client, **body):
    response = client.post(f"{URL}/turns", json={"message": "Hi", **body})
    assert response.status_code == 201, response.text
    return response.json()["id"]


ENDED = ("done", "failed", "stopped")


def test_the_agent_gets_its_instructions_and_the_earlier_messages(client, model):
    model.script.append(says("Hello."))
    history = [{"role": "user", "content": "One"}, {"role": "assistant", "content": "Two"}]
    status = wait(client, send(client, instructions="Be brief.", history=history), *ENDED)
    assert (status["state"], status["reply"], status["tools_used"]) == ("done", "Hello.", [])
    assert [(m["role"], m["content"]) for m in model.requests[0]["messages"]] == [
        ("system", "Be brief."), ("user", "One"), ("assistant", "Two"), ("user", "Hi")]


def test_a_reading_tool_runs_in_the_agents_folder_without_asking(client, model, tmp_path):
    (tmp_path / "a.txt").write_text("The timeout is thirty seconds.", encoding="utf-8")
    model.script += [calls("read_file", path="a.txt"), says("Thirty seconds.")]
    status = wait(client, send(client, tools=["read_file"], folder=str(tmp_path)), *ENDED, "asking")
    assert status["state"] == "done", status
    assert status["tools_used"] == [{"tool": "read_file", "args": {"path": "a.txt"}, "error": ""}]
    assert "thirty seconds" in model.requests[1]["messages"][-1]["content"]


@pytest.mark.parametrize("allow", [True, False])
def test_a_writing_tool_waits_for_the_user(client, model, tmp_path, allow):
    model.script += [calls("write_file", path="new.txt", content="hello"), says("Ready.")]
    turn = send(client, tools=["write_file"], folder=str(tmp_path))
    question = wait(client, turn, "asking", *ENDED)["question"]
    assert question["tool"] == "write_file" and question["args"]["path"] == "new.txt"
    assert not (tmp_path / "new.txt").exists()
    answer = {"question_id": question["id"], "allow": allow}
    assert client.post(f"{URL}/turns/{turn}/answer", json=answer).status_code == 200
    status = wait(client, turn, *ENDED)
    assert status["state"] == "done"
    assert (tmp_path / "new.txt").exists() is allow
    assert bool(status["tools_used"][0]["error"]) is not allow
    assert client.post(f"{URL}/turns/{turn}/answer", json=answer).status_code == 400


def test_stop_ends_a_turn_that_waits_and_does_not_run_the_tool(client, model, tmp_path):
    model.script += [calls("write_file", path="new.txt", content="hello"), says("Ready.")]
    turn = send(client, tools=["write_file"], folder=str(tmp_path))
    wait(client, turn, "asking")
    client.delete(f"{URL}/turns/{turn}")
    assert wait(client, turn, *ENDED)["state"] == "stopped"
    assert not (tmp_path / "new.txt").exists()


def test_stop_does_not_wait_for_the_model(client, model, tmp_path):
    release = threading.Event()

    def slow(_):
        release.wait(5)
        return calls("write_file", path="new.txt", content="hello")
    model.script += [slow, says("Ready.")]
    turn = send(client, tools=["write_file"], folder=str(tmp_path))
    assert client.delete(f"{URL}/turns/{turn}").json()["state"] == "stopped"
    release.set()
    time.sleep(0.3)
    status = client.get(f"{URL}/turns/{turn}").json()
    assert (status["state"], status["question"]) == ("stopped", None)
    assert not (tmp_path / "new.txt").exists()


def test_a_closed_window_ends_its_turn(client, model, monkeypatch, tmp_path):
    monkeypatch.setattr(logic, "ABANDONED_SECONDS", 0.3)
    model.script += [calls("write_file", path="new.txt", content="hello"), says("Ready.")]
    turn = send(client, tools=["write_file"], folder=str(tmp_path))
    time.sleep(1)
    assert client.get(f"{URL}/turns/{turn}").json()["state"] == "stopped"
    assert not (tmp_path / "new.txt").exists()


def test_a_model_error_is_reported(client, model):
    def broken(_):
        raise ConnectionError("Failed to connect to Ollama.")
    model.script.append(broken)
    status = wait(client, send(client), *ENDED)
    assert (status["state"], status["error"]) == ("failed", "Failed to connect to Ollama.")


def test_a_missing_folder_and_a_missing_tool_are_reported(client, model, tmp_path):
    status = wait(client, send(client, folder=str(tmp_path / "gone")), *ENDED)
    assert status["state"] == "failed" and "Folder not found" in status["error"]
    model.script.append(says("Hello."))
    assert wait(client, send(client, tools=["no_such_tool"]), *ENDED)["tools_left_out"] == ["no_such_tool"]


def test_old_messages_are_left_out_first():
    history = [logic.ChatMessage(role=role, content=f"{role} {n} " + "x" * 400) for n in range(10) for role in ("user", "assistant")]
    kept = logic._recent(history, 500)
    assert 0 < len(kept) < 20 and kept[0]["role"] == "user" and kept[-1]["content"].startswith("assistant 9")


def test_tools_that_change_things_ask_and_squad_tools_are_not_offered(client):
    asks = {tool["name"]: tool["asks"] for tool in client.get(f"{URL}/tools").json()["tools"]}
    assert not asks["read_file"] and all(asks[name] for name in ("write_file", "delete_file", "editor", "run_python_code"))
    assert logic.FREE_TOOLS <= asks.keys() and not logic.SQUAD_TOOLS & asks.keys()
    assert client.post(f"{URL}/turns", json={"message": "Hi", "tools": ["check_web_results"]}).status_code == 400


def test_another_website_is_refused(client):
    assert client.get(f"{URL}/tools", headers={"origin": "https://example.com"}).status_code == 403
    assert client.get(f"{URL}/tools", headers={"origin": "http://localhost:3000"}).status_code == 200
