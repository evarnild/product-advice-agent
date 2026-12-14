"""§39: `advisor-analysis judge-pair` over a fake model (B8-B10, AC5)."""

import io
import json
from datetime import UTC, datetime

import pytest

from advisor.evals import pairwise as pw
from advisor.evals.analysis import main
from advisor.models.base import ModelError, ModelTurn
from tests.paired_world import World

ENV = {"ANTHROPIC_API_KEY": "sk-ant-test-key", "ADVISOR_MODEL_PROVIDER": "ollama"}
NOW = datetime(2026, 12, 13, 10, 0, 0, tzinfo=UTC)


def reply(better, reason="because"):
    return json.dumps({"reason": reason, "better": better})


class Judge:
    """A fake model: `rule(case_id, first_answer, second_answer)` gives the reply or raises."""

    def __init__(self, rule):
        self.rule = rule
        self.prompts = []
        self.schemas = []

    def complete(self, system, messages, tools, *, schema=None):
        prompt = messages[0].text
        self.prompts.append(prompt)
        self.schemas.append(schema)
        question = prompt.split("Customer question: ")[1].split("\n")[0]
        one = prompt.split("### Answer 1")[1].split("### Answer 2")[0]
        two = prompt.split("### Answer 2")[1].split("Reply with one JSON")[0]
        result = self.rule(question.removeprefix("question "), one, two)
        if isinstance(result, Exception):
            raise result
        return ModelTurn(text=result)


class Factory:
    def __init__(self, client):
        self.client = client
        self.calls = []

    def __call__(self, provider, model, *, api_key, base_url):
        self.calls.append((provider, model, api_key, base_url))
        return self.client


def prefers_a(case_id, one, two):
    return reply("1") if "A-" in one else reply("2")


def prefers_b(case_id, one, two):
    return reply("1") if "B-" in one else reply("2")


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def judge_pair(w, a, b, rule=prefers_a, *extra, env=ENV, command_args=None):
    client = Judge(rule)
    factory = Factory(client)
    out, err = io.StringIO(), io.StringIO()
    argv = ["judge-pair", *(command_args or [])]
    if command_args is None:
        argv += [str(w.runs / f"{a[0]}.json"), str(w.runs / f"{b[0]}.json")]
    argv += ["--pairwise-dir", str(w.pairwise), *extra]
    code = main(argv, env=env, client_factory=factory, out=out, err=err, now=lambda: NOW)
    return code, out.getvalue(), err.getvalue(), factory, client


def two_reports(w, **statuses):
    ids = {"x": "PASS", "y": "FAIL", "z": "PASS", **statuses}
    w.add_report("ra", ids, answers={i: f"A-{i}" for i in ids})
    w.add_report("rb", ids, answers={i: f"B-{i}" for i in ids})


def test_two_calls_per_case_with_the_sides_swapped(w):
    two_reports(w)
    code, out, err, factory, client = judge_pair(w, ["ra"], ["rb"])
    assert code == 0, err
    assert len(client.prompts) == 6
    assert factory.calls == [("anthropic", "claude-haiku-5-5", "sk-ant-test-key", None)]
    by_case = {}
    for prompt in client.prompts:
        case = prompt.split("Customer question: question ")[1].split("\n")[0]
        one = prompt.split("### Answer 1")[1].split("### Answer 2")[0]
        by_case.setdefault(case, []).append("a" if "A-" in one else "b")
    assert by_case == {c: ["a", "b"] for c in "xyz"}
    assert all(s == pw.PAIR_SCHEMA for s in client.schemas)


def test_stdout_lines_and_the_call_count_first(w):
    two_reports(w)
    code, out, _, _, _ = judge_pair(w, ["ra"], ["rb"])
    lines = out.splitlines()
    assert lines[0] == "6 model call(s) to make"
    assert lines[1:4] == ["A x: because", "A y: because", "A z: because"]
    assert lines[4] == "judged 3: 3 A, 0 B, 0 tie (0 order-inconsistent), 0 error"
    assert lines[5].startswith("wrote 3 line(s) to ")


def test_the_jsonl_file_has_the_b10_fields(w):
    two_reports(w)
    judge_pair(w, ["ra"], ["rb"], prefers_b)
    target = w.pairwise / "ra__rb.jsonl"
    rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    assert [r["case_id"] for r in rows] == ["x", "y", "z"]
    row = rows[0]
    assert set(row) == {
        "case_id",
        "a",
        "b",
        "outcome",
        "consistent",
        "orders",
        "model",
        "prompt_sha256",
        "judged_at",
    }
    assert (row["a"], row["b"], row["outcome"], row["consistent"]) == ("ra", "rb", "b", True)
    assert row["orders"] == [
        {"first": "a", "better": "b", "reason": "because"},
        {"first": "b", "better": "b", "reason": "because"},
    ]
    assert row["model"] == "claude-haiku-5-5"
    assert row["prompt_sha256"] == pw.template_sha256()
    assert row["judged_at"] == "2026-12-13T10:00:00Z"


def test_identical_answers_and_error_cases_make_no_call(w):
    w.add_report("ra", {"x": "PASS", "same": "PASS", "bad": "ERROR"}, answers={"x": "A-x"})
    w.add_report("rb", {"x": "PASS", "same": "PASS", "bad": "PASS"}, answers={"x": "B-x"})
    code, out, _, _, client = judge_pair(w, ["ra"], ["rb"])
    assert code == 0
    assert len(client.prompts) == 2  # only x
    lines = out.splitlines()
    assert lines[0] == "2 model call(s) to make"
    assert "TIE same: identical answers" in lines
    assert "bad: not judged: error in a" in lines
    rows = [json.loads(x) for x in (w.pairwise / "ra__rb.jsonl").read_text("utf-8").splitlines()]
    assert [r["case_id"] for r in rows] == ["x", "same"]  # not-judged cases are not written
    assert rows[1]["outcome"] == "tie" and rows[1]["consistent"] is True


def test_only_narrows_the_set_and_an_unknown_id_exits_2(w):
    two_reports(w)
    code, out, _, _, client = judge_pair(w, ["ra"], ["rb"], prefers_a, "--only", "y,z")
    assert code == 0 and len(client.prompts) == 4
    assert out.splitlines()[0] == "4 model call(s) to make"
    code, _, err, _, client = judge_pair(w, ["ra"], ["rb"], prefers_a, "--only", "nope")
    assert code == 2 and "nope" in err and client.prompts == []


def test_only_also_narrows_the_ids_only_in_b(w):
    ids = {"x": "PASS", "y": "FAIL", "z": "PASS"}
    w.add_report("ra", ids, answers={i: f"A-{i}" for i in ids})
    both = {**ids, "q": "PASS"}
    w.add_report("rb", both, answers={i: f"B-{i}" for i in both})
    code, out, _, _, _ = judge_pair(w, ["ra"], ["rb"], prefers_a, "--only", "y")
    assert code == 0
    assert "q: not judged" not in out
    code, out, _, _, _ = judge_pair(w, ["ra"], ["rb"], prefers_a)
    assert "q: not judged: only in b" in out


def test_position_bias_is_a_consistent_flagged_tie_never_a_preference(w):
    two_reports(w)
    code, out, _, _, _ = judge_pair(w, ["ra"], ["rb"], lambda c, o, t: reply("1"))
    assert code == 0
    assert "TIE x: because (order-inconsistent)" in out
    row = json.loads((w.pairwise / "ra__rb.jsonl").read_text("utf-8").splitlines()[0])
    assert row["outcome"] == "tie" and row["consistent"] is False
    assert "3 tie (3 order-inconsistent)" in out


def test_a_model_error_in_one_order_is_an_error_outcome(w):
    two_reports(w)
    seen = []

    def rule(case_id, one, two):
        seen.append(case_id)
        if case_id == "y" and "B-" in one:
            return ModelError("overloaded")
        return prefers_a(case_id, one, two)

    code, out, _, _, _ = judge_pair(w, ["ra"], ["rb"], rule)
    assert code == 0
    assert "ERROR y: because" in out  # the first order's reason
    rows = [json.loads(x) for x in (w.pairwise / "ra__rb.jsonl").read_text("utf-8").splitlines()]
    y = rows[1]
    assert y["outcome"] is None
    assert y["orders"][1] == {"first": "b", "better": None, "reason": "overloaded"}
    assert "2 A, 0 B, 0 tie (0 order-inconsistent), 1 error" in out


def test_a_bad_reply_is_an_error_outcome(w):
    two_reports(w)
    code, out, _, _, _ = judge_pair(w, ["ra"], ["rb"], lambda c, o, t: "I prefer the first")
    assert code == 0
    assert out.count("ERROR ") == 3


def test_list_form_pairs_a_k_with_b_k(w):
    for k in (1, 2):
        w.add_report(f"a{k}", {"x": "PASS"}, answers={"x": f"A-x{k}"})
        w.add_report(f"b{k}", {"x": "PASS"}, answers={"x": f"B-x{k}"})
    argv = [
        "--a",
        str(w.runs / "a1.json"),
        str(w.runs / "a2.json"),
        "--b",
        str(w.runs / "b1.json"),
        str(w.runs / "b2.json"),
    ]
    code, out, err, _, client = judge_pair(w, None, None, command_args=argv)
    assert code == 0, err
    assert len(client.prompts) == 4
    assert sorted(p.name for p in w.pairwise.iterdir()) == ["a1__b1.jsonl", "a2__b2.jsonl"]
    assert "pair 1: a1 (a) against b1 (b)" in out and "pair 2: a2 (a) against b2 (b)" in out
    seen = [p for p in client.prompts if "A-x2" in p]
    assert len(seen) == 2 and all("B-x2" in p and "A-x1" not in p for p in seen)


def test_unequal_counts_exit_2_without_a_call(w):
    for n in ("a1", "a2", "b1"):
        w.add_report(n, {"x": "PASS"})
    argv = ["--a", str(w.runs / "a1.json"), str(w.runs / "a2.json"), "--b", str(w.runs / "b1.json")]
    code, out, err, factory, client = judge_pair(w, None, None, command_args=argv)
    assert code == 2 and out == ""
    assert "same count" in err
    assert factory.calls == [] and client.prompts == []


def test_missing_key_exits_2_before_any_call(w):
    two_reports(w)
    code, out, err, factory, client = judge_pair(w, ["ra"], ["rb"], env={})
    assert code == 2 and out == ""
    assert "Missing ANTHROPIC_API_KEY" in err
    assert factory.calls == [] and client.prompts == []
    assert list(w.pairwise.iterdir()) == []


def test_naming_reports_both_ways_or_neither_exits_2(w):
    two_reports(w)
    p = str(w.runs / "ra.json")
    code, _, err, _, client = judge_pair(w, None, None, command_args=[p, p, "--a", p, "--b", p])
    assert code == 2 and client.prompts == []
    code, _, _, _, _ = judge_pair(w, None, None, command_args=[])
    assert code == 2


def test_a_mixed_side_exits_2(w):
    w.add_report("a1", {"x": "PASS"})
    w.add_report("a2", {"x": "PASS"}, model="other")
    w.add_report("b1", {"x": "PASS"})
    w.add_report("b2", {"x": "PASS"})
    argv = [
        "--a",
        str(w.runs / "a1.json"),
        str(w.runs / "a2.json"),
        "--b",
        str(w.runs / "b1.json"),
        str(w.runs / "b2.json"),
    ]
    code, _, err, _, client = judge_pair(w, None, None, command_args=argv)
    assert code == 2 and "model" in err and client.prompts == []


def test_between_side_differences_are_warnings(w):
    w.add_report("ra", {"x": "PASS"}, answers={"x": "A-x"})
    w.add_report("rb", {"x": "PASS"}, answers={"x": "B-x"}, model="m2")
    code, out, _, _, _ = judge_pair(w, ["ra"], ["rb"])
    assert code == 0
    assert "warning: model differs: a m, b m2" in out.splitlines()


def test_an_edited_question_is_not_judged_and_no_shared_case_exits_2(w):
    w.add_report("ra", {"x": "PASS", "y": "PASS"}, questions={"x": "old"}, answers={"y": "A-y"})
    w.add_report("rb", {"x": "PASS", "y": "PASS"}, questions={"x": "new"}, answers={"y": "B-y"})
    code, out, _, _, client = judge_pair(w, ["ra"], ["rb"])
    assert code == 0 and len(client.prompts) == 2
    assert "x: not judged: the question differs between a and b" in out
    w.add_report("rc", {"q": "PASS"})
    code, _, err, _, _ = judge_pair(w, ["ra"], ["rc"])
    assert code == 2 and "share no case" in err


def test_a_rerun_rewrites_the_file_whole(w):
    two_reports(w)
    judge_pair(w, ["ra"], ["rb"])
    judge_pair(w, ["ra"], ["rb"], prefers_a, "--only", "x")
    rows = (w.pairwise / "ra__rb.jsonl").read_text("utf-8").splitlines()
    assert len(rows) == 1


def test_no_langfuse_and_no_label_are_written(w):
    two_reports(w)
    judge_pair(w, ["ra"], ["rb"], env={**ENV, "LANGFUSE_HOST": "http://x"})
    assert sorted(p.name for p in w.pairwise.iterdir()) == ["ra__rb.jsonl"]
