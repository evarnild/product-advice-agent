"""§39 AC7: `advisor-analysis judge-pair-validate` and the agreement rule (B12-B13)."""

import io
from datetime import UTC, datetime

import pytest

from advisor.evals import paired
from advisor.evals import pairwise as pw
from advisor.evals.analysis import main
from advisor.models.base import ModelError
from tests.paired_world import World
from tests.test_analysis_judge_pair import Factory, Judge, reply

ENV = {"ANTHROPIC_API_KEY": "sk-ant-test-key"}
WHEN = datetime(2026, 12, 13, 9, 0, 0, tzinfo=UTC)


def row(owner, judge, consistent=True, ref="f#x", note="", reason="r"):
    return pw.PairRow(ref, owner, note, judge, consistent, reason)


def rows_of(hits, misses, owner="a", judge_miss="b"):
    return [row(owner, owner) for _ in range(hits)] + [
        row(owner, judge_miss) for _ in range(misses)
    ]


@pytest.mark.parametrize(
    ("hits", "total", "trusted"),
    [
        (29, 29, False),  # all right, one pair short of 30
        (30, 30, True),
        (24, 30, True),  # exactly 0.80
        (23, 30, False),  # 0.767
        (80, 100, True),
        (79, 100, False),  # 0.79
    ],
)
def test_the_bar_at_its_boundaries(hits, total, trusted):
    a = pw.pair_agreement(rows_of(hits, total - hits))
    assert a.trusted is trusted
    assert (a.hits, a.decided) == (hits, total)
    assert (a.reasons == ()) is trusted


def test_the_reasons_say_what_is_missing():
    a = pw.pair_agreement(rows_of(5, 1))
    assert "agreement 0.83 (5/6)" not in " ".join(a.reasons)  # the rate is fine
    assert a.reasons == ("6 owner-decided pairs; at least 30 are needed",)
    a = pw.pair_agreement(rows_of(20, 20))
    assert a.reasons == ("agreement 0.50 (20/40) is below 0.80",)
    a = pw.pair_agreement([])
    assert "undefined" in a.reasons[0] and "0 owner-decided pairs" in a.reasons[1]


def test_a_judge_tie_or_error_is_a_miss():
    rows = [row("a", "a")] * 30 + [row("a", "tie")] * 10 + [row("b", None)] * 10
    a = pw.pair_agreement(rows)
    assert (a.hits, a.decided) == (30, 50)
    assert a.errors == 10
    assert not a.trusted
    # 30 hits and no misses is trusted; adding one tie miss per 4 hits stays at the bar
    assert pw.pair_agreement([row("a", "a")] * 32 + [row("a", "tie")] * 8).trusted
    assert not pw.pair_agreement([row("a", "a")] * 31 + [row("a", "tie")] * 8).trusted


def test_owner_ties_are_in_the_table_and_in_no_rate():
    rows = rows_of(30, 0) + [row("tie", "a")] * 5 + [row("tie", "tie", consistent=False)] * 2
    a = pw.pair_agreement(rows)
    assert a.trusted and a.decided == 30 and a.hits == 30
    assert a.table[("tie", "a")] == 5 and a.table[("tie", "tie")] == 2
    assert a.table[("a", "a")] == 30
    assert a.inconsistent == 2


def test_the_markdown_has_what_the_spec_lists():
    rows = [
        row("a", "a", ref="f#1"),
        row("a", "b", ref="f#2", note="B invents a spec", reason="A is longer"),
        row("tie", "a", ref="f#3", reason="A names a product"),
        row("b", None, ref="f#4", reason="the model answer is not a JSON object"),
        row("a", "tie", consistent=False, ref="f#5"),
    ]
    text = pw.validation_markdown(
        rows, model="claude-haiku-5-5", prompt_sha256="abc", skipped=["s"]
    )
    lines = text.splitlines()
    assert lines[0] == "# Judge validation: pairwise judge"
    assert lines[2].startswith("**Verdict: not trusted.** ")
    assert "- Model: claude-haiku-5-5" in lines and "- Prompt sha256: abc" in lines
    assert "- Judge errors: 1 (counted as misses)" in lines
    assert "- Order-inconsistent outcomes: 1" in lines
    assert "| owner a | 1 | 1 | 1 |" in lines
    assert "| owner b | 0 | 0 | 0 |" in lines
    assert "| owner tie | 1 | 0 | 0 |" in lines
    assert "- f#2: owner a, judge b" in lines
    assert "  - owner: B invents a spec" in lines and "  - judge: A is longer" in lines
    assert "- f#3: owner tie, judge a" in lines
    assert "- f#4: owner b, judge ERROR" in lines
    assert "- f#1: owner a, judge a" not in lines
    assert "## Skipped" in lines and "- s" in lines


def test_a_trusted_markdown_is_read_as_trusted_by_the_trust_label():
    text = pw.validation_markdown(rows_of(30, 0), model="m", prompt_sha256="HASH")
    assert text.splitlines()[2] == "**Verdict: trusted.**"
    assert paired.trust_label(text, ["HASH"]) == "judge trusted"
    assert paired.trust_label(text, ["OTHER"]).startswith("advisory (the validation was of")
    assert paired.trust_label(text, ["HASH", "OTHER"]) == (
        "advisory (the validation was of a different prompt)"
    )
    assert paired.trust_label(text, []) == (
        "advisory (no prompt hash to match the validation against)"
    )
    assert paired.trust_label("**Verdict: trusted.**\n", ["HASH"]) == (
        "advisory (no prompt hash to match the validation against)"
    )
    bad = pw.validation_markdown(rows_of(1, 0), model="m", prompt_sha256="HASH")
    assert paired.trust_label(bad, ["HASH"]).startswith("advisory (the judge is not trusted")


# --- the command -------------------------------------------------------------

IDS = [f"c{i:02d}" for i in range(32)]


@pytest.fixture
def w(tmp_path):
    world = World(tmp_path)
    world.labels = world.pairwise / "labels"
    world.labels.mkdir()
    world.add_report("ra", {i: "PASS" for i in IDS}, answers={i: f"A-{i}" for i in IDS})
    world.add_report("rb", {i: "PASS" for i in IDS}, answers={i: f"B-{i}" for i in IDS})
    return world


def write_labels(w, choices, name="ra__rb.jsonl", answers=None):
    lines = [
        pw.pair_label_line(
            i, c, f"note {i}", WHEN, f"question {i}", f"A-{i}", (answers or {}).get(i, f"B-{i}")
        )
        for i, c in choices.items()
    ]
    (w.labels / name).write_text("".join(lines), encoding="utf-8")


def validate(w, rule, *extra, env=ENV):
    client = Judge(rule)
    factory = Factory(client)
    out, err = io.StringIO(), io.StringIO()
    code = main(
        [
            "judge-pair-validate",
            "--labels-dir",
            str(w.labels),
            "--runs-dir",
            str(w.runs),
            "--out",
            str(w.pairwise_validation),
            *extra,
        ],
        env=env,
        client_factory=factory,
        out=out,
        err=err,
    )
    return code, out.getvalue(), err.getvalue(), factory, client


def says_a(case_id, one, two):
    return reply("1") if "A-" in one else reply("2")


def test_a_judge_that_agrees_with_30_choices_is_trusted(w):
    write_labels(w, {i: "a" for i in IDS[:30]})
    code, out, err, factory, client = validate(w, says_a)
    assert code == 0, err
    assert len(client.prompts) == 60
    text = w.pairwise_validation.read_text(encoding="utf-8")
    assert text.splitlines()[2] == "**Verdict: trusted.**"
    assert "| owner a | 30 | 0 | 0 |" in text
    assert f"- Prompt sha256: {pw.template_sha256()}" in text
    assert "trusted: wrote" in out.splitlines()[-1]
    assert factory.calls == [("anthropic", "claude-haiku-5-5", "sk-ant-test-key", None)]
    assert paired.trust_label(text, [pw.template_sha256()]) == "judge trusted"


def test_29_agreeing_choices_are_not_trusted(w):
    write_labels(w, {i: "a" for i in IDS[:29]})
    validate(w, says_a)
    text = w.pairwise_validation.read_text(encoding="utf-8")
    assert text.splitlines()[2].startswith("**Verdict: not trusted.** 29 owner-decided pairs")


def test_ties_errors_and_disagreements_are_reported(w):
    write_labels(w, {"c00": "a", "c01": "b", "c02": "tie", "c03": "a", "c04": "a"})

    def rule(case_id, one, two):
        if case_id == "c03":
            return ModelError("overloaded")
        if case_id == "c04":
            return reply("1")  # position bias: a consistent flagged tie
        return says_a(case_id, one, two)

    code, out, _, _, _ = validate(w, rule)
    assert code == 0
    text = w.pairwise_validation.read_text(encoding="utf-8")
    assert "- Owner-chosen pairs: 5 (4 with a side, 1 ties)" in text
    assert "| owner a | 1 | 0 | 1 |" in text
    assert "| owner b | 1 | 0 | 0 |" in text
    assert "| owner tie | 1 | 0 | 0 |" in text
    assert "- Judge errors: 1 (counted as misses)" in text
    assert "- Order-inconsistent outcomes: 1" in text
    assert "- ra__rb#c01: owner b, judge a" in text
    assert "  - owner: note c01" in text
    assert "- ra__rb#c03: owner a, judge ERROR" in text
    assert "- ra__rb#c04: owner a, judge tie" in text
    assert "- ra__rb#c02: owner tie, judge a" in text
    assert "ra__rb#c00" not in text.split("## Disagreements")[1]
    assert "TIE ra__rb#c04: because (order-inconsistent)" in out


def test_files_whose_reports_are_missing_are_skipped_and_listed(w):
    write_labels(w, {"c00": "a"})
    write_labels(w, {"c00": "a"}, name="ra__gone.jsonl")
    write_labels(w, {"c00": "a"}, name="nodash.jsonl")
    code, out, _, _, client = validate(w, says_a)
    assert code == 0
    assert len(client.prompts) == 2
    text = w.pairwise_validation.read_text(encoding="utf-8")
    skipped = text.split("## Skipped")[1]
    assert "ra__gone.jsonl: report gone.json is not in" in skipped
    assert "nodash.jsonl: the name is not <a>__<b>.jsonl" in skipped
    assert "skipped ra__gone.jsonl" in out


def test_a_label_whose_answers_changed_is_skipped(w):
    write_labels(w, {"c00": "a", "c01": "a"}, answers={"c01": "OLD ANSWER"})
    _, _, _, _, client = validate(w, says_a)
    assert len(client.prompts) == 2
    text = w.pairwise_validation.read_text(encoding="utf-8")
    assert "ra__rb#c01: the answers differ" in text


def test_the_last_choice_for_a_case_is_the_one_judged(w):
    first = pw.pair_label_line("c00", "b", "", WHEN, "question c00", "A-c00", "B-c00")
    last = pw.pair_label_line("c00", "a", "", WHEN, "question c00", "A-c00", "B-c00")
    (w.labels / "ra__rb.jsonl").write_text(first + last, encoding="utf-8")
    validate(w, says_a)
    assert "| owner a | 1 | 0 | 0 |" in w.pairwise_validation.read_text(encoding="utf-8")


def test_missing_key_exits_2_without_a_call_or_a_file(w):
    write_labels(w, {"c00": "a"})
    code, out, err, factory, client = validate(w, says_a, env={})
    assert code == 2 and out == "" and "Missing ANTHROPIC_API_KEY" in err
    assert factory.calls == [] and client.prompts == []
    assert not w.pairwise_validation.exists()


def test_no_label_files_writes_a_not_trusted_report(w):
    code, _, _, _, client = validate(w, says_a)
    assert code == 0 and client.prompts == []
    assert "not trusted" in w.pairwise_validation.read_text(encoding="utf-8").splitlines()[2]


def test_a_bad_labels_file_exits_2(w):
    (w.labels / "ra__rb.jsonl").write_text("{nope\n", encoding="utf-8")
    code, _, err, _, _ = validate(w, says_a)
    assert code == 2 and "line 1" in err
