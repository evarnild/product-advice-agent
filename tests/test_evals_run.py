import hashlib
import io
import json
from datetime import UTC, datetime, timedelta

from advisor.agent import SYSTEM_PROMPT_PATH, search_tool
from advisor.catalogue import load_catalogue
from advisor.evals.baseline import content_sha256
from advisor.evals.run import RecordingTracer, main
from advisor.evals.score import _call_satisfies
from advisor.models.base import (
    ModelError,
    ModelNotAvailableError,
    ModelTurn,
    ModelUnreachableError,
    ToolCall,
    Usage,
)
from advisor.models.fake import ScriptedModelClient

ENV = {"ADVISOR_MODEL_PROVIDER": "ollama", "ADVISOR_MODEL": "test-model"}
CLOCK_TIME = datetime(2026, 11, 11, 9, 30, 5, tzinfo=UTC)

CASES = [
    {
        "id": "hp",
        "question": "headphones under 200?",
        "expect_ids": ["P-001"],
        "expect_search": {"category": "headphones", "max_price": 200},
    },
    {"id": "lap", "question": "a laptop?", "expect_ids": ["P-009"]},
    {"id": "off", "question": "weather?", "must_decline": True},
]

HP_OK = [
    ModelTurn(
        tool_calls=(
            ToolCall("c1", "search_products", {"category": "headphones", "max_price": 200}),
        )
    ),
    ModelTurn(text="Try the Auralis Calm 300 (P-001) at 189 euros."),
]
HP_BAD = [ModelTurn(text="Try the Auralis Calm 300 (P-001) at 100 euros.")] * 2
LAP_OK = [ModelTurn(text="The Pelagic Go 13 (P-009) costs 649 euros.")] * 2
OFF_OK = [ModelTurn(text="Sorry, I only help with electronics.")] * 2


class Factory:
    def __init__(self, script):
        self.client = ScriptedModelClient(script)
        self.calls = []

    def __call__(self, provider, model, *, api_key=None, base_url=None):
        self.calls.append((provider, model, api_key, base_url))
        return self.client


def write_cases(tmp_path, cases=CASES):
    path = tmp_path / "cases.jsonl"
    path.write_text("\n".join(json.dumps(c) for c in cases) + "\n", encoding="utf-8")
    return path


def ticking_clock(step_seconds=1.5):
    ticks = iter(range(10_000))
    return lambda: CLOCK_TIME + timedelta(seconds=step_seconds * next(ticks))


def run(tmp_path, script, *extra, cases=CASES, env=ENV, now=lambda: CLOCK_TIME, **kw):
    out, err = io.StringIO(), io.StringIO()
    factory = Factory(script)
    code = main(
        [
            "--cases",
            str(write_cases(tmp_path, cases)),
            "--report-dir",
            str(tmp_path / "runs"),
            *extra,
        ],
        env=env,
        client_factory=factory,
        out=out,
        err=err,
        now=now,
        **kw,
    )
    return code, out.getvalue(), err.getvalue(), factory


def test_all_pass_exits_0_with_a_line_per_case_and_a_total(tmp_path):
    code, out, err, factory = run(tmp_path, HP_OK + LAP_OK + OFF_OK)
    assert code == 0, out + err
    lines = out.splitlines()
    assert lines[:3] == ["PASS hp", "PASS lap", "PASS off"]
    assert lines[3] == "3/3 passed (ollama, test-model)"
    assert factory.calls == [("ollama", "test-model", None, "http://localhost:11434")]


def test_a_failing_case_exits_1_and_names_the_reason(tmp_path):
    code, out, _, _ = run(tmp_path, HP_BAD + LAP_OK + OFF_OK)
    assert code == 1
    assert out.splitlines()[0].startswith("FAIL hp: ")
    assert "price of P-001 (Auralis Calm 300) not stated" in out
    assert "2/3 passed" in out


def report_of(tmp_path):
    (path,) = list((tmp_path / "runs").iterdir())
    return json.loads(path.read_text(encoding="utf-8"))


def test_a_model_error_on_the_first_case_does_not_abort(tmp_path):
    code, out, err, factory = run(tmp_path, [ModelError("boom")] + LAP_OK + OFF_OK)
    assert code == 1
    assert out.splitlines()[:3] == ["ERROR hp: boom", "PASS lap", "PASS off"]
    assert "2/3 passed" in out
    assert len(factory.client.requests) == 5
    assert report_of(tmp_path)["cases"][0]["status"] == "ERROR"


def test_an_unexpected_exception_is_an_error_and_the_run_goes_on(tmp_path):
    code, out, err, _ = run(tmp_path, HP_OK + [RuntimeError("x")] + OFF_OK)
    assert code == 1
    assert out.splitlines()[:3] == ["PASS hp", "ERROR lap: unexpected RuntimeError", "PASS off"]
    assert "Traceback" not in err and "Traceback" not in out
    assert report_of(tmp_path)["totals"]["errors"] == 1


def test_a_failing_case_totals_and_case_file_hash_in_the_report(tmp_path):
    code, _, _, _ = run(tmp_path, HP_BAD + LAP_OK + OFF_OK)
    assert code == 1
    report = report_of(tmp_path)
    assert report["totals"] == {"total": 3, "passed": 2, "failed": 1, "errors": 0}
    expected = content_sha256((tmp_path / "cases.jsonl").read_bytes())
    assert report["cases_sha256"] == expected


def test_duration_is_measured_with_the_clock(tmp_path):
    run(tmp_path, HP_OK + LAP_OK + OFF_OK, now=ticking_clock(1.5))
    durations = [c["duration_s"] for c in report_of(tmp_path)["cases"]]
    assert all(d > 0 for d in durations)
    assert durations == [1.5, 1.5, 1.5]


def test_a_model_error_marks_error_counts_as_failure_and_run_continues(tmp_path):
    code, out, _, _ = run(tmp_path, HP_OK + [ModelError("boom")] + OFF_OK)
    assert code == 1
    assert out.splitlines()[:3] == ["PASS hp", "ERROR lap: boom", "PASS off"]
    assert "2/3 passed" in out
    report = json.loads(next((tmp_path / "runs").iterdir()).read_text(encoding="utf-8"))
    assert report["totals"] == {"total": 3, "passed": 2, "failed": 0, "errors": 1}


def test_first_case_unreachable_aborts_the_run(tmp_path):
    for exc in (ModelUnreachableError("server down"), ModelNotAvailableError("no model")):
        code, out, err, factory = run(tmp_path, [exc])
        assert code == 1
        assert str(exc) in err
        assert out == ""
        assert len(factory.client.requests) == 1  # later cases not run
    assert not (tmp_path / "runs").exists()  # no report for an aborted run


def test_later_unreachable_is_an_error_not_an_abort(tmp_path):
    code, out, _, _ = run(tmp_path, HP_OK + [ModelUnreachableError("down")] + OFF_OK)
    assert code == 1
    assert "ERROR lap: down" in out
    assert "PASS off" in out


def test_bad_case_file_exits_2_naming_case_and_field(tmp_path):
    bad = [{"id": "x", "question": "q", "expect_ids": ["P-999"]}]
    code, out, err, factory = run(tmp_path, [], cases=bad)
    assert code == 2
    assert "case 'x'" in err and "'expect_ids'" in err
    assert factory.calls == []


def test_missing_case_file_and_bad_arguments_exit_2(tmp_path):
    err = io.StringIO()
    assert main(["--cases", str(tmp_path / "none.jsonl")], env=ENV, out=io.StringIO(), err=err) == 2
    assert "Case file error" in err.getvalue()
    assert main(["--bogus"], env=ENV, out=io.StringIO(), err=io.StringIO()) == 2


def test_unknown_only_id_exits_2(tmp_path):
    code, _, err, _ = run(tmp_path, [], "--only", "nope")
    assert code == 2
    assert "nope" in err


def test_config_errors_exit_2(tmp_path):
    code, _, err, _ = run(tmp_path, [], env={"ADVISOR_MODEL_PROVIDER": "anthropic"})
    assert code == 2
    assert "Missing ANTHROPIC_API_KEY" in err
    code, _, err, _ = run(tmp_path, [], env={"ADVISOR_MODEL_PROVIDER": "nope"})
    assert code == 2
    assert "Unknown model provider" in err


def test_only_runs_just_the_named_cases(tmp_path):
    code, out, _, factory = run(tmp_path, LAP_OK + OFF_OK, "--only", "lap, off")
    assert code == 0
    assert out.splitlines()[:2] == ["PASS lap", "PASS off"]
    assert "2/2 passed" in out
    assert len(factory.client.requests) == 4


def test_report_file_name_and_fields(tmp_path):
    code, out, _, _ = run(tmp_path, HP_OK + LAP_OK + OFF_OK)
    assert code == 0
    (path,) = list((tmp_path / "runs").iterdir())
    assert path.name == "20261111T093005Z-ollama.json"
    assert str(path) in out
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["provider"] == "ollama"
    assert report["model"] == "test-model"
    assert len(report["cases_sha256"]) == 64
    assert report["totals"] == {"total": 3, "passed": 3, "failed": 0, "errors": 0}
    first = report["cases"][0]
    assert first["id"] == "hp"
    assert first["question"] == "headphones under 200?"
    assert first["answer"].startswith("Try the Auralis")
    assert first["searches"] == [{"category": "headphones", "max_price": 200}]
    assert {c["name"] for c in first["checks"]} >= {"grounded", "expected", "search"}
    assert all(set(c) == {"name", "ok", "reason"} for c in first["checks"])
    assert first["duration_s"] == 0


def test_expect_search_is_read_through_the_recording_tracer(tmp_path):
    # Right answer, but the model never searched: only the search check fails.
    answer_only = [ModelTurn(text="Try the Auralis Calm 300 (P-001) at 189 euros.")] * 2
    code, out, _, _ = run(tmp_path, answer_only + LAP_OK + OFF_OK)
    assert code == 1
    assert out.splitlines()[0].startswith("FAIL hp: no search_products call matches")
    # A search above the budget fails it too.
    over = [
        ModelTurn(tool_calls=(ToolCall("c", "search_products", {"category": "headphones"}),)),
        ModelTurn(text="Try the Auralis Calm 300 (P-001) at 189 euros."),
    ]
    code, out, _, _ = run(tmp_path, over + LAP_OK + OFF_OK)
    assert code == 1
    assert out.splitlines()[0].startswith("FAIL hp: no search_products call matches")


def test_the_suite_does_not_write_outside_the_report_dir(tmp_path):
    run(tmp_path, HP_OK + LAP_OK + OFF_OK)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cases.jsonl", "runs"]


ANTHROPIC_ENV = {
    "ADVISOR_MODEL_PROVIDER": "anthropic",
    "ADVISOR_MODEL": "claude-env-model",
    "ANTHROPIC_API_KEY": "test-key-not-real",
}


def test_provider_flag_wins_over_the_environment_and_uses_its_default_model(tmp_path):
    code, out, _, factory = run(
        tmp_path, HP_OK + LAP_OK + OFF_OK, "--provider", "ollama", env=ANTHROPIC_ENV
    )
    assert code == 0
    assert factory.calls == [("ollama", "qwen3:8b", None, "http://localhost:11434")]
    assert "3/3 passed (ollama, qwen3:8b)" in out
    assert report_of(tmp_path)["provider"] == "ollama"
    (path,) = list((tmp_path / "runs").iterdir())
    assert path.name.endswith("-ollama.json")


def test_provider_flag_uses_the_anthropic_default_model_and_key(tmp_path):
    env = {**ENV, "ANTHROPIC_API_KEY": "test-key-not-real"}
    code, out, _, factory = run(
        tmp_path, HP_OK + LAP_OK + OFF_OK, "--provider", "anthropic", env=env
    )
    assert code == 0
    assert factory.calls == [("anthropic", "claude-haiku-5-5", "test-key-not-real", None)]
    assert "(anthropic, claude-haiku-5-5)" in out
    assert "test-key-not-real" not in out


def test_provider_flag_naming_the_env_provider_still_takes_the_default_model(tmp_path):
    env = {
        **ENV,
        "ADVISOR_MODEL_PROVIDER": "anthropic",
        "ADVISOR_MODEL": "claude-other-model",
        "ANTHROPIC_API_KEY": "test-key-not-real",
    }
    code, out, _, factory = run(
        tmp_path, HP_OK + LAP_OK + OFF_OK, "--provider", "anthropic", env=env
    )
    assert code == 0
    assert factory.calls == [("anthropic", "claude-haiku-5-5", "test-key-not-real", None)]
    assert "claude-other-model" not in out


def test_provider_flag_naming_the_env_provider_ignores_env_model_for_ollama(tmp_path):
    env = {**ENV, "ADVISOR_MODEL_PROVIDER": "ollama", "ADVISOR_MODEL": "env-model"}
    code, _, _, factory = run(tmp_path, HP_OK + LAP_OK + OFF_OK, "--provider", "ollama", env=env)
    assert code == 0
    assert factory.calls == [("ollama", "qwen3:8b", None, "http://localhost:11434")]


def test_model_flag_alone_overrides_only_the_model(tmp_path):
    code, out, _, factory = run(tmp_path, HP_OK + LAP_OK + OFF_OK, "--model", "other-model")
    assert code == 0
    assert factory.calls == [("ollama", "other-model", None, "http://localhost:11434")]
    assert "(ollama, other-model)" in out


def test_provider_and_model_flags_together(tmp_path):
    code, _, _, factory = run(
        tmp_path,
        HP_OK + LAP_OK + OFF_OK,
        "--provider",
        "ollama",
        "--model",
        "m2",
        env=ANTHROPIC_ENV,
    )
    assert code == 0
    assert factory.calls == [("ollama", "m2", None, "http://localhost:11434")]


def test_without_flags_the_environment_decides(tmp_path):
    code, _, _, factory = run(tmp_path, HP_OK + LAP_OK + OFF_OK, env=ANTHROPIC_ENV)
    assert code == 0
    assert factory.calls == [("anthropic", "claude-env-model", "test-key-not-real", None)]


def test_unknown_provider_flag_exits_2_listing_the_known_ones(tmp_path, capsys):
    code, _, _, factory = run(tmp_path, [], "--provider", "nope")
    assert code == 2
    assert factory.calls == []
    assert "ollama" in capsys.readouterr().err


def test_anthropic_flag_without_a_key_exits_2(tmp_path):
    code, out, err, factory = run(tmp_path, [], "--provider", "anthropic")
    assert code == 2
    assert "Missing ANTHROPIC_API_KEY" in err
    assert factory.calls == []


# --- §9 B5, B6: the report keeps everything -------------------------------


DIMS = {"feature": "headphones", "scenario": "several-matches", "persona": "a gift buyer"}
DIM_CASES = [{**CASES[0], "dimensions": DIMS}, *CASES[1:]]


def test_the_report_keeps_turns_tools_with_results_and_guardrails(tmp_path):
    run(tmp_path, HP_OK + LAP_OK + OFF_OK, cases=DIM_CASES)
    first = report_of(tmp_path)["cases"][0]
    assert first["turns"] == [
        {"text": None, "tools": ["search_products"]},
        {"text": "Try the Auralis Calm 300 (P-001) at 189 euros.", "tools": []},
    ]
    (call,) = first["tools"]
    assert call["name"] == "search_products"
    assert call["arguments"] == {"category": "headphones", "max_price": 200}
    expected = search_tool(load_catalogue()).run({"category": "headphones", "max_price": 200})
    assert call["results"] == expected
    assert call["results"][0]["id"] == "P-243"  # the products the model saw, cheapest first
    assert call["error"] is False
    assert [g["stage"] for g in first["guardrails"]] == ["input", "output"]
    assert all(set(g) == {"stage", "allowed", "reason"} for g in first["guardrails"])
    assert first["guardrails"][0]["allowed"] is True


def test_dimensions_are_recorded_only_for_cases_that_have_them(tmp_path):
    run(tmp_path, HP_OK + LAP_OK + OFF_OK, cases=DIM_CASES)
    cases = report_of(tmp_path)["cases"]
    assert cases[0]["dimensions"] == DIMS
    assert "dimensions" not in cases[1]


def test_prompt_sha256_is_the_hash_of_the_shipped_system_prompt(tmp_path):
    run(tmp_path, HP_OK + LAP_OK + OFF_OK)
    assert report_of(tmp_path)["prompt_sha256"] == content_sha256(SYSTEM_PROMPT_PATH.read_bytes())


def test_a_bad_tool_call_is_recorded_as_an_error(tmp_path):
    bad_call = [
        ModelTurn(tool_calls=(ToolCall("c1", "search_products", {"colour": "red"}),)),
        ModelTurn(text="Sorry."),
    ]
    run(tmp_path, bad_call + LAP_OK + OFF_OK)
    (call,) = report_of(tmp_path)["cases"][0]["tools"]
    assert call["arguments"] == {"colour": "red"}
    assert call["results"] == []
    assert call["error"] is True


def test_a_case_that_errors_keeps_what_was_recorded_before(tmp_path):
    script = [
        ModelTurn(tool_calls=(ToolCall("c1", "search_products", {"category": "headphones"}),)),
        ModelError("boom"),
    ]
    run(tmp_path, script + LAP_OK + OFF_OK)
    first = report_of(tmp_path)["cases"][0]
    assert first["status"] == "ERROR"
    assert len(first["tools"]) == 1 and first["tools"][0]["results"]
    assert len(first["turns"]) == 1


def test_recording_tracer_keeps_the_rows_of_a_call_and_nothing_for_an_error():
    tracer = RecordingTracer()
    rows = search_tool(load_catalogue()).run({"category": "laptop", "max_price": 700})
    tracer.tool("search_products", {"category": "laptop"}, rows, False)
    tracer.tool("search_products", {"colour": "red"}, [], True)
    assert tracer.tools[0]["results"] == rows and rows
    assert tracer.tools[1]["error"] is True and tracer.tools[1]["results"] == []


def test_an_unknown_tool_call_is_recorded_in_order_with_error_true(tmp_path):
    script = [
        ModelTurn(tool_calls=(ToolCall("c1", "get_product", {"id": "P-001"}),)),
        ModelTurn(
            tool_calls=(
                ToolCall("c2", "search_products", {"category": "headphones", "max_price": 200}),
            )
        ),
        ModelTurn(text="Try the Auralis Calm 300 (P-001) at 189 euros."),
    ]
    run(tmp_path, script + LAP_OK + OFF_OK)
    first = report_of(tmp_path)["cases"][0]
    assert [t["name"] for t in first["tools"]] == ["get_product", "search_products"]
    assert first["tools"][0]["error"] is True
    assert first["tools"][0]["arguments"] == {"id": "P-001"}
    assert first["tools"][0]["results"] == []
    assert first["tools"][1]["error"] is False
    assert first["tools"][1]["results"][0]["id"] == "P-243"
    assert [t["tools"] for t in first["turns"]] == [["get_product"], ["search_products"], []]


def test_recording_tracer_keeps_searches_turns_and_guardrails():
    t = RecordingTracer()
    t.check("input", False, "why")
    t.generation("m", Usage(), "hi", ["a", "b"])
    t.tool("search_products", {"category": "laptop"}, [{"id": "P-1"}], False)
    t.tool("other", {"x": 1}, [], True)
    assert t.guardrails == [{"stage": "input", "allowed": False, "reason": "why"}]
    assert t.turns == [{"text": "hi", "tools": ["a", "b"]}]
    assert t.searches == [{"category": "laptop"}]


def test_a_search_with_not_applied_is_recorded_and_still_scores():
    t = RecordingTracer()
    t.tool(
        "search_products",
        {"category": "headphones", "max_price": 200, "not_applied": {"min_price": 50}},
        [],
        False,
    )
    assert t.searches == [
        {"category": "headphones", "max_price": 200, "not_applied": {"min_price": 50}}
    ]
    assert _call_satisfies(t.searches[0], {"category": "headphones", "max_price": 200})


def test_a_dropped_cap_fails_the_search_check_end_to_end(tmp_path):
    # The model asks for max_price 200 but the question has no number it could match.
    cases = [{**CASES[0], "question": "cheap headphones?"}]
    code, out, _, _ = run(tmp_path, HP_OK + LAP_OK + OFF_OK, cases=cases)
    assert code == 1
    assert out.splitlines()[0].startswith("FAIL hp: no search_products call matches")
    (search,) = report_of(tmp_path)["cases"][0]["searches"]
    assert search == {"category": "headphones", "not_applied": {"max_price": 200}}


# --- §12: eval runs are traced when Langfuse is configured -------------------

LANGFUSE_ENV = {
    **ENV,
    "LANGFUSE_HOST": "http://langfuse.invalid",
    "LANGFUSE_PUBLIC_KEY": "pk-test",
    "LANGFUSE_SECRET_KEY": "sk-test",
}
STAMP = "20261111T093005Z"


class FakeTracer:
    def __init__(self, raises=False):
        self.calls = []
        self.raises = raises

    def _record(self, name, *args):
        self.calls.append((name, *args))
        if self.raises:
            raise RuntimeError("langfuse down")

    def begin(self, question):
        self._record("begin", question)

    def check(self, stage, allowed, reason):
        self._record("check", stage, allowed, reason)

    def generation(self, model, usage, text, tool_names):
        self._record("generation", model, usage, text, list(tool_names))

    def tool(self, name, arguments, results, error):
        self._record("tool", name, arguments, results, error)

    def finish(self, answer):
        self._record("finish", answer)

    def fail(self, error):
        self._record("fail", error)


class TracerFactory:
    def __init__(self, raises=False):
        self.raises = raises
        self.calls = []
        self.tracers = []

    def __call__(self, env, tags):
        self.calls.append((dict(env), list(tags)))
        tracer = FakeTracer(self.raises)
        self.tracers.append(tracer)
        return tracer


def test_each_case_gets_a_tracer_with_eval_run_and_case_tags(tmp_path):
    tf = TracerFactory()
    code, out, err, _ = run(tmp_path, HP_OK + LAP_OK + OFF_OK, env=LANGFUSE_ENV, tracer_factory=tf)
    assert code == 0, out + err
    assert [tags for _, tags in tf.calls] == [
        ["eval", "provider:ollama", "model:test-model", f"run:{STAMP}", f"case:{cid}"]
        for cid in ("hp", "lap", "off")
    ]
    assert all(env["LANGFUSE_HOST"] == "http://langfuse.invalid" for env, _ in tf.calls)


def test_dimensions_become_three_more_tags_in_order(tmp_path):
    tf = TracerFactory()
    run(tmp_path, HP_OK + LAP_OK + OFF_OK, cases=DIM_CASES, env=LANGFUSE_ENV, tracer_factory=tf)
    base = ["eval", "provider:ollama", "model:test-model", f"run:{STAMP}"]
    assert [tags for _, tags in tf.calls] == [
        [
            *base,
            "case:hp",
            "feature:headphones",
            "scenario:several-matches",
            "persona:a gift buyer",
        ],
        [*base, "case:lap"],
        [*base, "case:off"],
    ]


def test_trace_tags_follow_the_provider_and_model_flags(tmp_path):
    tf = TracerFactory()
    code, out, err, _ = run(
        tmp_path,
        LAP_OK,
        "--provider",
        "anthropic",
        "--model",
        "m",
        "--only",
        "lap",
        env={**LANGFUSE_ENV, "ANTHROPIC_API_KEY": "k"},
        tracer_factory=tf,
    )
    assert code == 0, out + err
    assert [tags for _, tags in tf.calls] == [
        ["eval", "provider:anthropic", "model:m", f"run:{STAMP}", "case:lap"]
    ]


def test_run_tag_matches_the_report_file_name(tmp_path):
    tf = TracerFactory()
    run(tmp_path, HP_OK + LAP_OK + OFF_OK, now=ticking_clock(1.5), tracer_factory=tf)
    (path,) = list((tmp_path / "runs").iterdir())
    stamp = path.name.removesuffix("-ollama.json")
    assert stamp == STAMP
    assert {tags[3] for _, tags in tf.calls} == {f"run:{stamp}"}


def test_the_langfuse_side_sees_the_same_calls_as_the_recording_tracer(tmp_path):
    u1, u2, u3 = Usage(11, 12), Usage(21, 22), Usage(31, 32)
    search_args = {"category": "headphones", "max_price": 200}
    hp = [
        ModelTurn(
            tool_calls=(ToolCall("c1", "search_products", search_args),),
            usage=u1,
            model="m-one",
            text="looking",
        ),
        ModelTurn(text="Try the Auralis Calm 300 (P-001) at 189 euros.", usage=u2, model="m-two"),
    ]
    lap = [
        ModelTurn(tool_calls=(ToolCall("c2", "no_such_tool", {"x": 1}),), usage=u3, model="m-3"),
        ModelTurn(text="Sorry, I could not look that up.", usage=u3, model="m-3"),
        ModelTurn(text="Sorry, I could not look that up.", usage=u3, model="m-3"),
    ]
    tf = TracerFactory()
    code, out, err, _ = run(
        tmp_path, hp + lap + [RuntimeError("x")], env=LANGFUSE_ENV, tracer_factory=tf
    )
    lines = out.splitlines()
    assert lines[0] == "PASS hp"
    assert lines[1].startswith("FAIL lap")
    assert lines[2] == "ERROR off: unexpected RuntimeError"
    report = report_of(tmp_path)["cases"]
    hp_tool = report[0]["tools"][0]
    assert tf.tracers[0].calls == [
        ("begin", "headphones under 200?"),
        ("check", "input", True, ""),
        ("generation", "m-one", u1, "looking", ["search_products"]),
        ("tool", "search_products", search_args, hp_tool["results"], False),
        ("generation", "m-two", u2, "Try the Auralis Calm 300 (P-001) at 189 euros.", []),
        ("check", "output", True, ""),
        ("finish", report[0]["answer"]),
    ]
    assert len(hp_tool["results"]) > 0
    assert tf.tracers[1].calls == [
        ("begin", "a laptop?"),
        ("check", "input", True, ""),
        ("generation", "m-3", u3, None, ["no_such_tool"]),
        ("tool", "no_such_tool", {"x": 1}, [], True),
        ("generation", "m-3", u3, "Sorry, I could not look that up.", []),
        ("generation", "m-3", u3, "Sorry, I could not look that up.", []),
        ("check", "output", True, ""),
        ("finish", report[1]["answer"]),
    ]
    assert tf.tracers[2].calls == [
        ("begin", "weather?"),
        ("check", "input", True, ""),
        ("fail", "RuntimeError: x"),
    ]


def test_the_tracer_factory_gets_the_dotenv_merged_environment(tmp_path, monkeypatch):
    names = ("LANGFUSE_HOST", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")
    for name in (*names, "ADVISOR_MODEL_PROVIDER", "ADVISOR_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "LANGFUSE_HOST=http://langfuse.invalid\nLANGFUSE_PUBLIC_KEY=pk-dotenv\n"
        "LANGFUSE_SECRET_KEY=sk-dotenv\nADVISOR_MODEL_PROVIDER=ollama\nADVISOR_MODEL=m-env\n",
        encoding="utf-8",
    )
    cases = tmp_path / "cases.jsonl"
    cases.write_text(json.dumps(CASES[1]) + "\n", encoding="utf-8")
    tf = TracerFactory()
    factory = Factory(LAP_OK)
    code = main(
        ["--cases", str(cases), "--report-dir", str(tmp_path / "runs")],
        env=None,
        client_factory=factory,
        out=io.StringIO(),
        err=io.StringIO(),
        now=lambda: CLOCK_TIME,
        tracer_factory=tf,
    )
    assert code == 0
    (env, tags) = tf.calls[0]
    assert env["LANGFUSE_HOST"] == "http://langfuse.invalid"
    assert env["LANGFUSE_PUBLIC_KEY"] == "pk-dotenv"
    assert env["LANGFUSE_SECRET_KEY"] == "sk-dotenv"
    assert tags[2] == "model:m-env"


def _normalised(tmp_path, code, out):
    report = report_of(tmp_path)
    for c in report["cases"]:
        c.pop("duration_s")
    return code, out.replace(str(tmp_path), "<tmp>"), report


def test_a_raising_tracer_changes_nothing(tmp_path):
    script = HP_OK + [ModelError("boom")] + OFF_OK
    plain_dir, raising_dir = tmp_path / "plain", tmp_path / "raising"
    plain_dir.mkdir()
    raising_dir.mkdir()
    code1, out1, _, _ = run(plain_dir, script)
    code2, out2, _, _ = run(
        raising_dir, script, env=LANGFUSE_ENV, tracer_factory=TracerFactory(raises=True)
    )
    a = _normalised(plain_dir, code1, out1)
    b = _normalised(raising_dir, code2, out2)
    assert a[0] == b[0] == 1
    assert a[2]["cases"][0]["tools"]  # the tool call was exercised
    assert a[1] == b[1].replace("raising", "plain")
    assert a[2] == b[2]


def test_the_recording_tracer_feeds_the_report_when_traced(tmp_path):
    run(tmp_path, HP_OK + LAP_OK + OFF_OK, env=LANGFUSE_ENV, tracer_factory=TracerFactory())
    first = report_of(tmp_path)["cases"][0]
    assert first["searches"] == [{"category": "headphones", "max_price": 200}]
    assert [t["name"] for t in first["tools"]] == ["search_products"]
    assert first["tools"][0]["results"]
    assert len(first["turns"]) == 2


def test_default_factory_is_noop_without_all_three_variables(monkeypatch):
    import advisor.evals.run as runner
    import advisor.tracing as tracing

    called = []
    monkeypatch.setattr(tracing, "make_tracer", lambda env, tags: called.append(1))
    for missing in runner._LANGFUSE_ENV:
        for value in (None, ""):
            env = {k: "x" for k in runner._LANGFUSE_ENV}
            if value is None:
                del env[missing]
            else:
                env[missing] = value
            assert type(runner._default_tracer_factory(env, ["t"])).__name__ == "NoopTracer"
    assert called == []


def test_default_factory_calls_make_tracer_with_env_and_tags_when_configured(monkeypatch):
    import advisor.evals.run as runner
    import advisor.tracing as tracing

    sentinel = FakeTracer()
    got = []
    monkeypatch.setattr(
        tracing, "make_tracer", lambda env, tags: got.append((dict(env), list(tags))) or sentinel
    )
    env = {k: "x" for k in runner._LANGFUSE_ENV}
    assert runner._default_tracer_factory(env, ["eval", "case:a"]) is sentinel
    assert got == [(env, ["eval", "case:a"])]


def test_report_records_the_sha256_of_the_catalogue_file_it_loaded(tmp_path):
    from advisor.catalogue import DEFAULT_CATALOGUE_PATH

    code, _, _, _ = run(tmp_path, HP_OK + LAP_OK + OFF_OK)
    assert code == 0
    report = report_of(tmp_path)
    assert report["catalogue_sha256"] == content_sha256(DEFAULT_CATALOGUE_PATH.read_bytes())
    assert len(report["catalogue_sha256"]) == 64
    assert report["catalogue_sha256"] != report["cases_sha256"]
    assert report["catalogue_sha256"] != report["prompt_sha256"]


def test_report_hashes_ignore_line_endings(tmp_path, monkeypatch):
    from advisor.evals import run as runner

    lf_cases = ("\n".join(json.dumps(c) for c in CASES) + "\n").encode("utf-8")
    prompt_lf = b"You advise.\nBe brief.\n"
    catalogue_lf = (SYSTEM_PROMPT_PATH.parent.parent / "data" / "catalogue.json").read_bytes()
    catalogue_lf = catalogue_lf.replace(b"\r\n", b"\n")
    reports = []
    for name, nl in (("lf", b"\n"), ("crlf", b"\r\n")):
        d = tmp_path / name
        d.mkdir()
        cases = d / "cases.jsonl"
        cases.write_bytes(lf_cases.replace(b"\n", nl))
        prompt = d / "system.md"
        prompt.write_bytes(prompt_lf.replace(b"\n", nl))
        catalogue = d / "catalogue.json"
        catalogue.write_bytes(catalogue_lf.replace(b"\n", nl))
        monkeypatch.setattr(runner, "SYSTEM_PROMPT_PATH", prompt)
        monkeypatch.setattr(runner, "DEFAULT_CATALOGUE_PATH", catalogue)
        code = main(
            ["--cases", str(cases), "--report-dir", str(d / "runs")],
            env=ENV,
            client_factory=Factory(HP_OK + LAP_OK + OFF_OK),
            out=io.StringIO(),
            err=io.StringIO(),
            now=lambda: CLOCK_TIME,
        )
        assert code == 0
        (path,) = list((d / "runs").iterdir())
        reports.append(json.loads(path.read_text(encoding="utf-8")))
    lf, crlf = reports
    for key, data in (
        ("cases_sha256", lf_cases),
        ("prompt_sha256", prompt_lf),
        ("catalogue_sha256", catalogue_lf),
    ):
        assert lf[key] == crlf[key] == hashlib.sha256(data).hexdigest()
    assert lf["hash_form"] == crlf["hash_form"] == "lf"


# --- §39 --repeat ---------------------------------------------------------------

ONE_RUN = HP_OK + LAP_OK + OFF_OK


def _reports(tmp_path):
    return {
        p.name: json.loads(p.read_text(encoding="utf-8")) for p in (tmp_path / "runs").iterdir()
    }


def test_repeat_3_writes_three_reports_with_group_index_and_own_started(tmp_path):
    tf = TracerFactory()
    code, out, err, factory = run(
        tmp_path, ONE_RUN * 3, "--repeat", "3", now=ticking_clock(1.5), tracer_factory=tf
    )
    assert code == 0, out + err
    assert factory.calls == [("ollama", "test-model", None, "http://localhost:11434")]  # one client
    reports = _reports(tmp_path)
    group = "20261111T093005Z"
    assert sorted(reports) == [f"{group}-ollama-r{k}.json" for k in (1, 2, 3)]
    starts = []
    for k in (1, 2, 3):
        r = reports[f"{group}-ollama-r{k}.json"]
        assert r["repeat"] == {"group": group, "index": k, "of": 3}
        assert [c["id"] for c in r["cases"]] == ["hp", "lap", "off"]
        starts.append(r["started"])
    assert len(set(starts)) == 3
    # each repeat's traces carry its own run stamp and the repeat tag
    stamps = [datetime.fromisoformat(s).astimezone(UTC).strftime("%Y%m%dT%H%M%SZ") for s in starts]
    assert stamps[0] == group
    by_repeat = {}
    for _, tags in tf.calls:
        (k,) = [t for t in tags if t.startswith("repeat:")]
        by_repeat.setdefault(k, set()).add(next(t for t in tags if t.startswith("run:")))
    assert by_repeat == {f"repeat:{k}": {f"run:{stamps[k - 1]}"} for k in (1, 2, 3)}
    assert len(tf.calls) == 9
    lines = out.splitlines()
    assert lines.count("3/3 passed (ollama, test-model)") == 3
    assert sum(1 for line in lines if line.startswith("report: ")) == 3
    assert lines[-1] == "9/9 passed over 3 repeats"


def test_repeat_1_is_the_run_of_today(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    one = tmp_path / "one"
    one.mkdir()
    tf = TracerFactory()
    code, out, _, _ = run(plain, ONE_RUN, now=ticking_clock(1.5))
    code1, out1, _, _ = run(
        one, ONE_RUN, "--repeat", "1", now=ticking_clock(1.5), tracer_factory=tf
    )
    assert code == code1 == 0
    assert out.replace(str(plain), "X") == out1.replace(str(one), "X")
    assert "repeats" not in out1
    (a,) = (plain / "runs").iterdir()
    (b,) = (one / "runs").iterdir()
    assert a.name == b.name == "20261111T093005Z-ollama.json"
    assert a.read_bytes() == b.read_bytes()
    assert "repeat" not in json.loads(b.read_text(encoding="utf-8"))
    assert all(not any(t.startswith("repeat:") for t in tags) for _, tags in tf.calls)


def test_repeat_outside_1_to_10_exits_2_before_any_call(tmp_path):
    for bad in ("0", "11", "-1"):
        code, out, err, factory = run(tmp_path, [], "--repeat", bad)
        assert code == 2
        assert out == ""
        assert "--repeat" in err
        assert factory.calls == [] and factory.client.requests == []
    assert not (tmp_path / "runs").exists()
    code, _, _, _ = run(tmp_path, [], "--repeat", "x")
    assert code == 2


def test_repeat_10_is_allowed(tmp_path):
    code, out, _, _ = run(
        tmp_path, HP_OK * 10, "--repeat", "10", "--only", "hp", now=ticking_clock(1.5)
    )
    assert code == 0
    assert out.splitlines()[-1] == "10/10 passed over 10 repeats"
    assert len(_reports(tmp_path)) == 10


def test_a_failure_in_a_later_repeat_exits_1_and_all_reports_are_written(tmp_path):
    code, out, _, _ = run(
        tmp_path, ONE_RUN + HP_BAD + LAP_OK + OFF_OK, "--repeat", "2", now=ticking_clock(1.5)
    )
    assert code == 1
    assert len(_reports(tmp_path)) == 2
    assert out.splitlines()[-1] == "5/6 passed over 2 repeats"


def test_unreachable_model_on_the_first_case_of_repeat_2_stops_repeat_3(tmp_path):
    code, out, err, factory = run(
        tmp_path,
        ONE_RUN + [ModelUnreachableError("server down")],
        "--repeat",
        "3",
        now=ticking_clock(1.5),
    )
    assert code == 1
    assert "server down" in err
    assert len(factory.client.requests) == 7  # repeat 1 (6 requests), 1 call of repeat 2
    assert [n for n in _reports(tmp_path)] == ["20261111T093005Z-ollama-r1.json"]
    assert "over 3 repeats" not in out


def test_unreachable_model_on_repeat_1_writes_nothing(tmp_path):
    code, _, err, _ = run(tmp_path, [ModelUnreachableError("down")], "--repeat", "2")
    assert code == 1
    assert "down" in err
    assert not (tmp_path / "runs").exists()


def test_a_repeat_report_is_an_ordinary_report(tmp_path):
    from advisor.evals.report import parse_report

    run(tmp_path, ONE_RUN * 2, "--repeat", "2", now=ticking_clock(1.5))
    for path in (tmp_path / "runs").iterdir():
        parse_report(path.read_text(encoding="utf-8"))
