"""`advisor-chat`: configuration checks, arguments, wiring (no server, no model)."""

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from advisor import chat
from advisor.catalogue import CatalogueError
from advisor.chat import main
from advisor.models.base import ModelTurn
from advisor.models.fake import ScriptedModelClient

ANTHROPIC_ENV = {"ADVISOR_MODEL_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "placeholder-key"}


class Factory:
    def __init__(self):
        self.calls = []
        self.client = ScriptedModelClient([ModelTurn(text="x")])

    def __call__(self, provider, model, *, api_key=None, base_url=None):
        self.calls.append((provider, model, api_key, base_url))
        return self.client


class Serve:
    def __init__(self, raises=None):
        self.calls = []
        self.raises = raises

    def __call__(self, app, host, port):
        self.calls.append((host, port))
        if self.raises:
            raise self.raises


def run(args, env, factory=None, serve=None):
    factory = factory or Factory()
    serve = serve or Serve()
    code = main(args, env=env, client_factory=factory, serve=serve)
    return code, factory, serve


def test_anthropic_without_a_key_exits_1_with_the_cli_message(capsys):
    code, factory, serve = run([], {"ADVISOR_MODEL_PROVIDER": "anthropic"})
    assert code == 1
    assert "Missing ANTHROPIC_API_KEY: set it in the environment or in .env." in (
        capsys.readouterr().err
    )
    assert factory.calls == [] and serve.calls == []


def test_unknown_provider_bad_ollama_url_and_catalogue_error_exit_1(capsys, monkeypatch):
    assert run([], {"ADVISOR_MODEL_PROVIDER": "mystery"})[0] == 1
    assert "mystery" in capsys.readouterr().err
    assert run([], {"ADVISOR_OLLAMA_URL": "ftp://x"})[0] == 1
    assert "ADVISOR_OLLAMA_URL" in capsys.readouterr().err

    def boom():
        raise CatalogueError("bad file")

    monkeypatch.setattr(chat, "load_catalogue", boom)
    code, factory, serve = run([], {})
    assert code == 1 and "Catalogue error: bad file" in capsys.readouterr().err
    assert factory.calls == [] and serve.calls == []


@pytest.mark.parametrize(
    "args",
    [["--port", "abc"], ["--port", "0"], ["--port", "70000"], ["--port"], ["--bogus"], ["x"]],
)
def test_a_bad_port_or_argument_exits_2(args, capsys):
    code, factory, serve = run(args, {})
    assert code == 2
    assert chat.USAGE in capsys.readouterr().err
    assert serve.calls == [] and factory.calls == []


def test_it_serves_on_loopback_and_prints_the_address(capsys):
    code, _, serve = run([], {})
    assert code == 0 and serve.calls == [("127.0.0.1", 5300)]
    assert capsys.readouterr().out == "serving http://127.0.0.1:5300; Ctrl+C stops it\n"
    code, _, serve = run(["--port", "5400"], {})
    assert serve.calls == [("127.0.0.1", 5400)]
    assert "5400" in capsys.readouterr().out
    assert run([], {}, serve=Serve(KeyboardInterrupt()))[0] == 0


def test_a_failing_client_factory_exits_1_with_unavailable_and_serves_nothing(capsys):
    def boom(provider, model, *, api_key=None, base_url=None):
        raise RuntimeError("secret detail")

    serve = Serve()
    code, _, _ = run([], {}, factory=boom, serve=serve)
    err = capsys.readouterr().err
    assert code == 1
    assert chat.UNAVAILABLE in err
    assert "Traceback" not in err
    assert serve.calls == []
    code, _, _ = run(["--debug"], {}, factory=boom, serve=serve)
    err = capsys.readouterr().err
    assert code == 1 and "Traceback" in err and "secret detail" in err
    assert serve.calls == []


def test_the_ollama_provider_needs_no_key_and_gets_none():
    env = {"ANTHROPIC_API_KEY": "placeholder-key", "ADVISOR_OLLAMA_URL": "http://box:9"}
    _, factory, _ = run([], env)
    ((provider, _, key, base_url),) = factory.calls
    assert provider == "ollama" and key is None and base_url == "http://box:9"


def test_the_anthropic_key_reaches_the_factory():
    _, factory, _ = run([], ANTHROPIC_ENV)
    assert factory.calls[0][0] == "anthropic" and factory.calls[0][2] == "placeholder-key"


def test_the_tracer_factory_uses_make_tracer_with_the_tags(monkeypatch):
    seen = []
    monkeypatch.setattr(chat, "make_tracer", lambda env, tags=(): seen.append((env, list(tags))))
    captured = {}
    real = chat.make_app

    def spy(client, tools, tracer_factory, **kw):
        captured["factory"] = tracer_factory
        captured["kw"] = kw
        return real(client, tools, tracer_factory, **kw)

    monkeypatch.setattr(chat, "make_app", spy)
    run(["--port", "5401"], {"ADVISOR_MODEL_PROVIDER": "ollama", "ADVISOR_MODEL": "m1"})
    captured["factory"](["a", "b"])
    assert seen[0][1] == ["a", "b"]
    assert captured["kw"]["base_tags"] == ["provider:ollama", "model:m1"]
    assert captured["kw"]["port"] == 5401


PROBE = """
import logging
import sys

from advisor import chat

def serve(app, host, port):
    logging.getLogger("langfuse").warning("Langfuse host unreachable.")

sys.exit(chat.main(sys.argv[1:], env={}, serve=serve,
                   client_factory=lambda p, m, *, api_key=None, base_url=None: None))
"""


def _probe(*args):
    return subprocess.run(
        [sys.executable, "-c", PROBE, *args], capture_output=True, text=True, timeout=60
    )


def test_library_log_lines_stay_off_stderr_without_debug():
    quiet = _probe()
    assert quiet.returncode == 0
    assert "Langfuse host unreachable" not in quiet.stderr
    assert "Langfuse host unreachable" in _probe("--debug").stderr


def test_the_script_is_declared():
    root = Path(__file__).resolve().parent.parent
    scripts = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "scripts"
    ]
    assert scripts["advisor-chat"] == "advisor.chat:main"
