"""The chat page (§37): a local FastHTML app and the `advisor-chat` command.

The second module that imports FastHTML, Starlette or uvicorn. It binds to
127.0.0.1 only, has no script and no external asset, keeps conversations in
memory only, and traces each turn on its own. I/O and wiring; the logic worth
testing lives in `conversation` and `agent`.
"""

from __future__ import annotations

import secrets
import sys
import traceback
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeVar, cast

import uvicorn
from fasthtml.common import (
    H1,
    Beforeware,
    Body,
    Button,
    Div,
    FastHTML,
    Form,
    Head,
    Html,
    Meta,
    P,
    Style,
    Textarea,
    Title,
    to_xml,
)
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse, Response

from advisor.agent import Tool, answer_question, search_tool
from advisor.catalogue import CatalogueError, load_catalogue
from advisor.cli import UNAVAILABLE, ClientFactory, _configure_logging, _fail
from advisor.config import ConfigError, load_env, load_settings
from advisor.conversation import Conversation, ConversationStore, Turn, add_turn
from advisor.guardrails import REFUSAL_TEXT
from advisor.models import KNOWN_PROVIDERS, make_client
from advisor.models.base import ModelNotAvailableError, ModelUnreachableError
from advisor.tracer import Tracer
from advisor.tracing import make_tracer

_F = TypeVar("_F", bound=Callable[..., Any])
LOCAL_HOST = "127.0.0.1"
DEFAULT_PORT = 5300
MAX_QUESTION_CHARS = 1000
USAGE = "usage: advisor-chat [--port N] [--debug]"
TracerFactory = Callable[[list[str]], Tracer]

_CSS = """
body { font-family: system-ui, sans-serif; max-width: 42rem; margin: 1rem auto; padding: 0 1rem; }
.turn { margin: 0 0 1rem; }
.q, .a { white-space: pre-wrap; margin: 0.25rem 0; padding: 0.5rem 0.75rem; border-radius: 6px; }
.q { background: #e8f0fe; }
.a { background: #f1f3f4; }
.note { color: #5f6368; font-style: italic; }
.error { color: #b3261e; font-weight: bold; }
textarea { width: 100%; height: 5rem; box-sizing: border-box; }
form { margin: 0.5rem 0; }
"""


def request_allowed(host: str, origin: str | None, method: str, port: int) -> bool:
    """Host must be this page's own address; a POST's Origin, if present, too."""
    own = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if host not in own:
        return False
    if method.upper() == "POST" and origin is not None:
        return origin in {f"http://{h}" for h in own}
    return True


def take_turn(
    conversation: Conversation,
    question: str,
    client: Any,
    tools: Sequence[Tool],
    tracer_factory: TracerFactory,
    base_tags: Sequence[str],
) -> str:
    """One turn: wait for the conversation's lock, answer, record it unless refused."""
    with conversation.lock:
        conversation.turns_taken += 1
        tags = [
            *base_tags,
            "chat",
            f"conversation:{conversation.id}",
            f"turn:{conversation.turns_taken}",
        ]
        tracer = tracer_factory(tags)
        answer = answer_question(question, client, tools, tracer, history=conversation.history)
        if answer != REFUSAL_TEXT:
            turn = Turn(question, answer)
            conversation.history = add_turn(conversation.history, turn)
            conversation.transcript.append(turn)
        return answer


def _route(app: FastHTML, method: str, path: str) -> Callable[[_F], _F]:
    """`app.get(path)` / `app.post(path)` with the handler's type kept (FastHTML is untyped)."""
    return cast("Callable[[_F], _F]", getattr(app, method)(path))


def _page(conversation: Conversation, *, error: str = "", draft: str = "") -> str:
    shown: list[Any] = [
        Div(Div(t.question, cls="q"), Div(t.answer, cls="a"), cls="turn")
        for t in conversation.transcript
    ]
    if conversation.dropped:
        shown.append(
            P(
                f"The advisor no longer sees your first {conversation.dropped} messages.",
                cls="note",
            )
        )
    if error:
        shown.append(P(error, cls="error"))
    return cast(
        str,
        to_xml(
            Html(
                Head(Meta(charset="utf-8"), Title("Product advisor"), Style(_CSS)),
                Body(
                    H1("Product advisor"),
                    *shown,
                    Form(
                        Textarea(draft, name="question", required=True),
                        Button("Send", type="submit"),
                        method="post",
                        action="/ask",
                    ),
                    Form(Button("New conversation", type="submit"), method="post", action="/new"),
                ),
            )
        ),
    )


def make_app(
    client: Any,
    tools: Sequence[Tool],
    tracer_factory: TracerFactory,
    *,
    base_tags: Sequence[str] = (),
    port: int = DEFAULT_PORT,
    secret_key: str | None = None,
    store: ConversationStore | None = None,
) -> FastHTML:
    """The chat app. Everything it touches is injected."""
    conversations = store if store is not None else ConversationStore()

    def guard(req: Request) -> Response | None:
        if request_allowed(
            req.headers.get("host", ""), req.headers.get("origin"), req.method, port
        ):
            return None
        return Response("Forbidden", status_code=403)

    app = FastHTML(
        default_hdrs=False,
        pico=False,
        live=False,
        htmx=False,
        surreal=False,
        secret_key=secret_key or secrets.token_hex(32),
        before=Beforeware(guard),
    )

    def mine(request: Request) -> str:
        session = request.session
        if not session.get("sid"):
            session["sid"] = secrets.token_hex(16)
        return cast(str, session["sid"])

    @_route(app, "get", "/")
    def index(request: Request) -> Response:
        return HTMLResponse(_page(conversations.get_or_create(mine(request))))

    @_route(app, "post", "/ask")
    def ask(request: Request, question: str = "") -> Response:
        conversation = conversations.get_or_create(mine(request))
        text = question.strip()
        if not text:
            return RedirectResponse("/", status_code=303)
        if len(text) > MAX_QUESTION_CHARS:
            error = f"Please keep your question under {MAX_QUESTION_CHARS} characters."
            return HTMLResponse(_page(conversation, error=error, draft=text), status_code=422)
        try:
            answer = take_turn(conversation, text, client, tools, tracer_factory, base_tags)
        except (ModelUnreachableError, ModelNotAvailableError) as e:
            return HTMLResponse(_page(conversation, error=str(e), draft=text), status_code=503)
        except Exception:
            return HTMLResponse(_page(conversation, error=UNAVAILABLE, draft=text), status_code=503)
        if answer == REFUSAL_TEXT:
            # Not a turn: shown once, in the message line, and kept out of the history.
            return HTMLResponse(_page(conversation, error=REFUSAL_TEXT))
        return RedirectResponse("/", status_code=303)

    @_route(app, "post", "/new")
    def new(request: Request) -> Response:
        conversations.reset(mine(request))
        return RedirectResponse("/", status_code=303)

    return app


def serve(app: FastHTML, host: str, port: int) -> None:
    """Run the app; refuses anything but the loopback address."""
    if host != LOCAL_HOST:
        raise ValueError(f"the chat binds to {LOCAL_HOST} only, not {host}")
    uvicorn.run(app, host=host, port=port, log_level="warning")


def _parse_args(args: list[str]) -> tuple[int, bool] | None:
    """`[--port N] [--debug]`; None for anything else."""
    port = DEFAULT_PORT
    debug = False
    i = 0
    while i < len(args):
        if args[i] == "--debug":
            debug = True
        elif args[i] == "--port" and i + 1 < len(args):
            i += 1
            try:
                port = int(args[i])
            except ValueError:
                return None
            if not 1 <= port <= 65535:
                return None
        else:
            return None
        i += 1
    return port, debug


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    client_factory: ClientFactory = make_client,
    serve: Callable[[FastHTML, str, int], None] = serve,
) -> int:
    parsed = _parse_args(list(sys.argv[1:] if argv is None else argv))
    if parsed is None:
        return _fail(USAGE, 2)
    port, debug = parsed
    _configure_logging(debug)
    full_env = load_env(env)
    settings = load_settings(full_env)
    if settings.provider not in KNOWN_PROVIDERS:
        return _fail(
            f"Unknown model provider '{settings.provider}'. "
            f"Known providers: {', '.join(KNOWN_PROVIDERS)}."
        )
    api_key: str | None = None
    if settings.api_key_variable is not None:
        api_key = settings.api_key()
        if not api_key:
            return _fail(
                f"Missing {settings.api_key_variable}: set it in the environment or in .env."
            )
    base_url: str | None = None
    if settings.provider == "ollama":
        try:
            base_url = settings.ollama_url()
        except ConfigError as e:
            return _fail(str(e))
    try:
        catalogue = load_catalogue()
    except CatalogueError as e:
        return _fail(f"Catalogue error: {e}")
    try:
        client = client_factory(
            settings.provider, settings.model, api_key=api_key, base_url=base_url
        )
    except Exception:
        if debug:
            traceback.print_exc()
        return _fail(UNAVAILABLE)
    app = make_app(
        client,
        [search_tool(catalogue)],
        lambda tags: make_tracer(full_env, tags),
        base_tags=[f"provider:{settings.provider}", f"model:{settings.model}"],
        port=port,
    )
    print(f"serving http://{LOCAL_HOST}:{port}; Ctrl+C stops it")
    try:
        serve(app, LOCAL_HOST, port)
    except KeyboardInterrupt:
        pass
    return 0
