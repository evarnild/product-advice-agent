import json
import threading
import time
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from advisor import agent, chat
from advisor.agent import FALLBACK_ANSWER, search_tool
from advisor.catalogue import Product
from advisor.chat import MAX_QUESTION_CHARS, make_app, request_allowed, serve, take_turn
from advisor.conversation import Conversation
from advisor.guardrails import REFUSAL_TEXT, Verdict
from advisor.models.base import (
    Message,
    ModelNotAvailableError,
    ModelTurn,
    ModelUnreachableError,
    ToolCall,
)
from advisor.models.fake import ScriptedModelClient
from tests.helpers import RecordingTracer

CAT = [Product("P-002", "Beta Phone", "Acme", "phone", 50.0, True, {}, "d")]
BASE = "http://127.0.0.1:5300"


def starts(client):
    """The requests that open a run (not the ones that follow a tool result)."""
    return [r for r in client.requests if not r.messages[-1].tool_results]


def text(t):
    return ModelTurn(text=t)


def search(args, cid="c"):
    return ModelTurn(tool_calls=(ToolCall(cid, "search_products", args),))


class Answerer:
    """Per run: one search call, then the next queued answer (or raise it).

    The agent nudges a text-only first reply, so a plain scripted text would
    cost two requests; searching first keeps one answer per turn.
    """

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    def complete(self, system, messages, tools, *, schema=None):
        self.requests.append(SimpleNamespace(messages=tuple(messages)))
        if messages[-1].tool_results:
            return self._next()
        if isinstance(self.replies[0], Exception):
            return self._next()
        return search({"category": "phone"})

    def _next(self):
        step = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(step, Exception):
            raise step
        return step


def build(script, *, client=None, **kwargs):
    client = client or Answerer(script)
    made = []

    def factory(tags):
        tracer = RecordingTracer()
        made.append((list(tags), tracer))
        return tracer

    kwargs.setdefault("base_tags", ["provider:fake", "model:m"])
    app = make_app(client, [search_tool(CAT)], factory, **kwargs)
    return app, TestClient(app, base_url=BASE), client, made


def page(web):
    return web.get("/").text


def ask(web, q, **kw):
    return web.post("/ask", data={"question": q}, follow_redirects=False, **kw)


def test_a_new_session_shows_no_turns_and_the_form():
    _, web, _, _ = build([text("x")])
    r = web.get("/")
    assert r.status_code == 200
    assert 'name="question"' in r.text
    assert "Send" in r.text and "New conversation" in r.text
    assert 'class="turn"' not in r.text


def test_two_turns_show_in_order_and_the_second_request_holds_the_first_turn():
    _, web, client, _ = build([text("a1"), text("a2")])
    ask(web, "q1")
    ask(web, "q2")
    html = page(web)
    positions = [html.index(s) for s in ("q1", "a1", "q2", "a2")]
    assert positions == sorted(positions)
    assert starts(client)[1].messages[:2] == (Message("user", "q1"), Message("assistant", "a1"))


def test_html_in_a_question_or_an_answer_is_escaped():
    _, web, _, _ = build([text("<b>hi</b>")])
    ask(web, "<script>x</script>")
    html = page(web)
    assert "&lt;script&gt;" in html and "&lt;b&gt;" in html
    assert "<script>x" not in html and "<b>hi" not in html


def test_the_page_has_no_script_and_no_external_url():
    _, web, _, _ = build([text("a")])
    ask(web, "q")
    html = page(web)
    assert "<script" not in html
    assert "http://" not in html and "https://" not in html
    assert "src=" not in html and "<link" not in html


def test_post_ask_redirects_303_and_reloading_does_not_resubmit():
    _, web, client, _ = build([text("a")])
    r = ask(web, "q")
    assert r.status_code == 303 and r.headers["location"] == "/"
    page(web)
    page(web)
    assert len(starts(client)) == 1


def test_a_note_says_how_many_messages_the_advisor_no_longer_sees():
    _, web, _, _ = build([text("a")])
    for i in range(6):
        ask(web, f"question {i}")
    assert "no longer sees" not in page(web)
    ask(web, "question 6")
    html = page(web)
    assert "no longer sees your first 1 messages" in html
    assert all(f"question {i}" in html for i in range(7))


def test_empty_question_changes_nothing():
    _, web, client, made = build([text("a")])
    r = ask(web, "   ")
    assert r.status_code == 303
    assert client.requests == [] and made == []


def test_a_question_over_1000_characters_is_refused_before_the_model():
    assert MAX_QUESTION_CHARS == 1000
    _, web, client, made = build([text("a")])
    r = ask(web, "x" * 1001)
    assert r.status_code == 422
    assert "1000" in r.text and "x" * 1001 in r.text
    assert client.requests == [] and made == []
    assert ask(web, "x" * 1000).status_code == 303


def test_the_fallback_answer_is_shown_and_kept():
    _, web, client, _ = build([search({"category": "phone"})])
    ask(web, "q1")
    assert FALLBACK_ANSWER in page(web)
    ask(web, "q2")
    assert Message("assistant", FALLBACK_ANSWER) in client.requests[-1].messages


def test_a_blocked_input_gives_the_refusal_and_stays_out_of_the_history(monkeypatch):
    _, web, client, _ = build([text("a1"), text("a3")])
    ask(web, "q1")
    monkeypatch.setattr(agent, "check_input", lambda q: Verdict(False, "off"))
    r = ask(web, "q2")
    assert REFUSAL_TEXT in r.text
    monkeypatch.undo()
    assert len(starts(client)) == 1
    ask(web, "q3")
    assert [m.text for m in starts(client)[1].messages] == ["q1", "a1", "q3"]


def test_a_blocked_output_gives_the_refusal_and_stays_out_of_the_history(monkeypatch):
    _, web, client, _ = build([text("a1"), text("bad"), text("a3")])
    ask(web, "q1")
    monkeypatch.setattr(agent, "check_output", lambda a: Verdict(False, "bad"))
    r = ask(web, "q2")
    assert REFUSAL_TEXT in r.text
    monkeypatch.undo()
    ask(web, "q3")
    assert [m.text for m in starts(client)[2].messages] == ["q1", "a1", "q3"]


def test_a_refusal_is_not_shown_as_a_turn_in_the_history_but_the_user_sees_it_once(monkeypatch):
    _, web, _, _ = build([text("a1")])
    monkeypatch.setattr(agent, "check_input", lambda q: Verdict(False, "off"))
    r = ask(web, "q2")
    assert r.status_code == 200
    assert r.text.count(REFUSAL_TEXT) == 1
    assert "q2" not in r.text and "q2" not in page(web)
    assert REFUSAL_TEXT not in page(web)


def test_new_conversation_clears_the_page_and_the_next_request_has_no_history_and_a_new_tag():
    _, web, client, made = build([text("a")])
    ask(web, "q1")
    r = web.post("/new", follow_redirects=False)
    assert r.status_code == 303
    assert "q1" not in page(web)
    ask(web, "q2")
    assert len(starts(client)[-1].messages) == 1
    first, second = made[0][0], made[1][0]
    assert first[-2] != second[-2] and first[-2].startswith("conversation:")
    assert second[-1] == "turn:1"


def test_two_sessions_do_not_see_each_other():
    app, web, client, _ = build([text("a")])
    other = TestClient(app, base_url=BASE)
    ask(web, "mine")
    assert "mine" not in page(other)
    ask(other, "theirs")
    assert len(starts(client)[-1].messages) == 1


def test_the_21st_conversation_drops_the_least_recently_used():
    app, first, _, _ = build([text("a")])
    ask(first, "remember me")
    others = [TestClient(app, base_url=BASE) for _ in range(20)]
    for o in others:
        o.get("/")
    assert "remember me" not in page(first)


def test_a_recently_used_conversation_survives():
    app, first, _, _ = build([text("a")])
    ask(first, "remember me")
    others = [TestClient(app, base_url=BASE) for _ in range(19)]
    for o in others:
        o.get("/")
    page(first)  # touch
    TestClient(app, base_url=BASE).get("/")
    assert "remember me" in page(first)


def test_a_restart_forgets_every_conversation():
    _, web, _, _ = build([text("a")], secret_key="k" * 64)
    ask(web, "q1")
    _, fresh, _, _ = build([text("a")], secret_key="k" * 64)
    fresh.cookies.update(web.cookies)
    assert "q1" not in page(fresh)


def test_the_session_secret_is_generated_per_app(monkeypatch):
    seen = []
    real = chat.secrets.token_hex

    def spy(n):
        seen.append(n)
        return real(n)

    monkeypatch.setattr(chat.secrets, "token_hex", spy)
    captured = {}
    real_app = chat.FastHTML

    def fake_app(*a, **kw):
        captured.update(kw)
        return real_app(*a, **kw)

    monkeypatch.setattr(chat, "FastHTML", fake_app)
    build([text("a")])
    assert 32 in seen
    assert len(captured["secret_key"]) == 64
    seen.clear()
    build([text("a")], secret_key="given")
    assert 32 not in seen


def test_nothing_is_written_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _, web, _, _ = build([text("a")])
    ask(web, "q")
    assert list(tmp_path.iterdir()) == []


def test_each_turn_makes_one_tracer_with_the_tags(monkeypatch):
    _, web, _, made = build([text("a")])
    ask(web, "q1")
    ask(web, "q2")
    monkeypatch.setattr(agent, "check_input", lambda q: Verdict(False, "off"))
    ask(web, "blocked")
    (t1, tr1), (t2, _), (t3, tr3) = made
    assert t1[:3] == ["provider:fake", "model:m", "chat"]
    assert t1[3].startswith("conversation:") and t1[4] == "turn:1"
    assert t2[3] == t1[3] and t2[4] == "turn:2"
    assert t3[4] == "turn:3"
    assert tr1.events[0] == ("begin", "q1")
    assert tr3.events[0] == ("begin", "blocked")


def test_a_failed_turn_still_takes_a_number():
    _, web, _, made = build([ModelUnreachableError("cannot reach Ollama"), text("a")])
    ask(web, "q1")
    ask(web, "q2")
    assert made[0][0][-1] == "turn:1" and made[1][0][-1] == "turn:2"


def test_a_model_failure_shows_its_message_and_keeps_the_question():
    _, web, client, _ = build([ModelUnreachableError("cannot reach Ollama"), text("fine")])
    r = ask(web, "my draft")
    assert r.status_code == 503
    assert "cannot reach Ollama" in r.text
    assert ">my draft</textarea>" in r.text
    assert 'class="turn"' not in page(web)
    assert ask(web, "again").status_code == 303
    assert len(starts(client)[-1].messages) == 1


def test_an_unexpected_exception_shows_unavailable_without_a_traceback():
    _, web, _, _ = build([RuntimeError("secret detail")])
    r = ask(web, "q")
    assert r.status_code == 503
    assert chat.UNAVAILABLE in r.text
    assert "secret detail" not in r.text and "Traceback" not in r.text
    assert ">q</textarea>" in r.text
    _, web2, _, _ = build([ModelNotAvailableError("model gone")])
    assert "model gone" in ask(web2, "q").text


@pytest.mark.parametrize(
    ("host", "origin", "method", "ok"),
    [
        ("127.0.0.1:5300", None, "GET", True),
        ("localhost:5300", None, "POST", True),
        ("evil.example", None, "GET", False),
        ("127.0.0.1:9999", None, "GET", False),
        ("127.0.0.1.evil.example:5300", None, "GET", False),
        ("", None, "GET", False),
        ("0.0.0.0:5300", None, "GET", False),
        ("127.0.0.1", None, "GET", False),
        ("127.0.0.1:5300", "http://127.0.0.1:5300", "POST", True),
        ("127.0.0.1:5300", "http://localhost:5300", "POST", True),
        ("127.0.0.1:5300", "http://evil.example", "POST", False),
        ("127.0.0.1:5300", "null", "POST", False),
        ("127.0.0.1:5300", "http://127.0.0.1:5301", "POST", False),
        ("127.0.0.1:5300", "http://evil.example", "GET", True),
        ("127.0.0.1:5300", "http://127.0.0.1:53001", "POST", False),
        ("127.0.0.1:53001", None, "GET", False),
    ],
)
def test_request_allowed_table(host, origin, method, ok):
    assert request_allowed(host, origin, method, 5300) is ok


def test_a_foreign_host_gets_403_on_every_route():
    _, web, client, made = build([text("a")])
    h = {"host": "evil.example"}
    assert web.get("/", headers=h).status_code == 403
    assert web.post("/ask", data={"question": "q"}, headers=h).status_code == 403
    assert web.post("/new", headers=h).status_code == 403
    assert client.requests == [] and made == []


def test_a_foreign_origin_post_gets_403_and_calls_no_model():
    _, web, client, made = build([text("a")])
    r = ask(web, "q", headers={"origin": "http://evil.example"})
    assert r.status_code == 403
    assert web.post("/new", headers={"origin": "null"}).status_code == 403
    assert client.requests == [] and made == []
    assert 'class="turn"' not in page(web)


def test_serve_binds_to_loopback_only(monkeypatch):
    calls = []
    monkeypatch.setattr(chat.uvicorn, "run", lambda *a, **kw: calls.append((a, kw)))
    app, _, _, _ = build([text("a")])
    serve(app, "127.0.0.1", 5300)
    assert calls == [((app,), {"host": "127.0.0.1", "port": 5300, "log_level": "warning"})]
    for bad in ("0.0.0.0", "localhost", ""):
        with pytest.raises(ValueError):
            serve(app, bad, 5300)
    assert len(calls) == 1


def test_two_turns_of_one_conversation_never_overlap():
    release = threading.Event()
    state = {"now": 0, "max": 0}
    guard = threading.Lock()

    class Slow(ScriptedModelClient):
        def complete(self, system, messages, tools, *, schema=None):
            with guard:
                state["now"] += 1
                state["max"] = max(state["max"], state["now"])
            release.wait(2)
            try:
                return super().complete(system, messages, tools, schema=schema)
            finally:
                with guard:
                    state["now"] -= 1

    client = Slow([text("a")], repeat_last=True)
    conversation = Conversation()
    tools = [search_tool(CAT)]
    factory = lambda tags: RecordingTracer()  # noqa: E731
    threads = [
        threading.Thread(target=take_turn, args=(conversation, q, client, tools, factory, []))
        for q in ("first", "second")
    ]
    for t in threads:
        t.start()
    time.sleep(0.2)
    release.set()
    for t in threads:
        t.join(5)
    assert state["max"] == 1
    assert len(conversation.history) == 2
    second_first_message = client.requests[1].messages[0]
    assert second_first_message.role == "user"
    assert len(client.requests[1].messages) == 3


def test_a_limit_from_a_turn_that_left_the_window_is_dropped_through_the_page():
    plain = [search({"category": "phone"}), text("a")]
    limited = [search({"category": "phone", "max_price": 150}), text("a")]
    script = [*plain, *limited, *plain * 5, *limited]
    client = ScriptedModelClient(script)
    _, web, _, _ = build([], client=client)
    ask(web, "phones under 150 euros")
    ask(web, "and in stock?")
    for i in range(5):
        ask(web, f"tell me more {i}")
    ask(web, "and cheaper?")

    def tool_result(run):
        results = starts(client)[run]
        # the run's second request holds the tool result
        after = client.requests[client.requests.index(results) + 1]
        return json.loads(after.messages[-1].tool_results[0].content)

    assert isinstance(tool_result(1), list)  # turn 1 still in the window
    assert tool_result(7)["ignored_filters"] == {"max_price": 150}
