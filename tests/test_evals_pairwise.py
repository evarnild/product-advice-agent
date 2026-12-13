import itertools
import json

import pytest

from advisor.evals import pairwise as pw
from advisor.evals.judge import JudgeError

TOOLS_A = [
    {
        "name": "search_products",
        "arguments": {"category": "headphones", "max_price": 200},
        "results": [{"id": "P-001", "name": "Auralis Calm 300", "price": 189}],
    }
]
TOOLS_B = [{"name": "search_products", "arguments": {"category": "laptops"}, "results": []}]


def case(a="Try the Auralis Calm 300 (P-001).", b="Nothing fits."):
    return pw.PairCase("hp", "headphones under 200?", TOOLS_A, a, TOOLS_B, b)


def report(cases, **extra):
    r = {"cases": cases}
    r.update(extra)
    return r


def rc(case_id, status="PASS", answer="x", question=None, tools=None):
    return {
        "id": case_id,
        "question": question or f"q {case_id}",
        "answer": answer,
        "status": status,
        "tools": tools or [],
    }


# --- B4, B5: the prompt ------------------------------------------------------


def test_the_prompt_holds_the_question_once_and_each_side_under_its_label():
    prompt = pw.build_prompt(case(), a_first=True)
    assert prompt.count("headphones under 200?") == 1
    one, two = prompt.split("### Answer 2")
    assert "### Answer 1" in one
    assert "Try the Auralis Calm 300 (P-001)." in one and "Nothing fits." not in one
    assert "Nothing fits." in two and "Try the Auralis" not in two
    assert '"category": "headphones"' in one and "returned 1 product(s)" in one
    assert '"id": "P-001"' in one
    assert '"category": "laptops"' in two and "returned 0 product(s)" in two


def test_swapping_the_order_swaps_the_sides():
    prompt = pw.build_prompt(case(), a_first=False)
    one, two = prompt.split("### Answer 2")
    assert "Nothing fits." in one and "Try the Auralis" in two


def test_the_prompt_shows_nothing_it_must_not():
    r = report(
        [
            {
                **rc("hp"),
                "question": "headphones under 200?",
                "status": "FAIL",
                "checks": [{"name": "grounded", "ok": False, "reason": "SECRETCHECK"}],
                "model": "SECRETMODEL",
            }
        ],
        model="SECRETMODEL",
        provider="SECRETPROVIDER",
    )
    (c,), _ = pw.select_cases(r, r)
    prompt = pw.build_prompt(c, a_first=True)
    for word in ("SECRET", "FAIL", "PASS", "status", "checks", "grounded", "judge-no-fit", ".json"):
        assert word not in prompt, word
    assert "20261111T093005Z" not in prompt


def test_a_slot_like_answer_is_not_replaced():
    c = pw.PairCase("x", "q", None, "[[pair]] and [[pair]]", None, "b")
    prompt = pw.build_prompt(c, a_first=True)
    assert prompt.count("[[pair]]") == 2


def test_the_template_states_each_criterion_point():
    t = pw.template()
    flat = " ".join(t.split())
    assert "Decide which answer serves this customer better" in flat
    assert "offers the products the search results show fit the request as asked" in flat
    assert "says plainly when nothing in the search results fits the request as asked" in flat
    assert "states no product detail" in flat and "that the search results do not show" in flat
    assert "assumes no constraint" in flat and "that the customer did not give" in flat
    assert "offers only alternatives that serve the customer's need" in flat
    assert "is clear and no longer than it needs to be" in flat
    assert 'and "tie" when neither is better on these points or both are equally bad' in flat
    assert '"better": "1" or "2" or "tie"' in flat


def test_the_template_has_no_examples_and_one_slot():
    t = pw.template()
    assert t.count("[[pair]]") == 1
    assert "Example" not in t and "example" not in t
    assert "[[examples]]" not in t


def test_the_template_hash_is_of_the_file():
    import hashlib

    assert pw.template_sha256() == hashlib.sha256(pw.template().encode()).hexdigest()
    assert pw.template_sha256("x") != pw.template_sha256("y")


# --- B6: parsing ---------------------------------------------------------------


@pytest.mark.parametrize("better", ["1", "2", "tie"])
def test_parse_each_choice(better):
    v = pw.parse_pair(json.dumps({"reason": " why ", "better": better}))
    assert v == pw.PairVerdict(better, "why")


@pytest.mark.parametrize(
    "text",
    [
        "I think 1",
        'Sure: {"reason": "r", "better": "1"}',
        '```json\n{"reason": "r", "better": "1"}\n```',
        '<think>hmm</think>{"reason": "r", "better": "1"}',
        '{"reason": "r"}',
        '{"reason": "r", "better": "3"}',
        '{"reason": "r", "better": 1}',
        '{"reason": "r", "better": "TIE"}',
        '{"reason": "r", "better": null}',
        '{"reason": 5, "better": "1"}',
        '{"better": "1"}',
        '["1"]',
        "",
    ],
)
def test_parse_rejects_anything_else(text):
    assert isinstance(pw.parse_pair(text), JudgeError)


def test_the_schema_puts_reason_first_and_closes_the_object():
    assert list(pw.PAIR_SCHEMA["properties"]) == ["reason", "better"]
    assert pw.PAIR_SCHEMA["properties"]["better"]["enum"] == ["1", "2", "tie"]
    assert pw.PAIR_SCHEMA["additionalProperties"] is False
    assert pw.PAIR_SCHEMA["required"] == ["reason", "better"]


# --- B7: the outcome table ---------------------------------------------------

V1, V2, VT = (pw.PairVerdict(b, f"r-{b}") for b in ("1", "2", "tie"))
ERR = JudgeError("boom")


@pytest.mark.parametrize(
    ("a_first", "b_first", "outcome", "consistent"),
    [
        (V1, V2, "a", True),  # A first and "1" is A; B first and "2" is A
        (V2, V1, "b", True),
        (V1, V1, "tie", False),  # position bias: always "1"
        (V2, V2, "tie", False),
        (VT, VT, "tie", True),
        (V1, VT, "tie", False),
        (VT, V1, "tie", False),
        (V2, VT, "tie", False),
        (VT, V2, "tie", False),
        (ERR, V1, None, True),
        (V1, ERR, None, True),
        (ERR, ERR, None, True),
        (ERR, VT, None, True),
    ],
)
def test_the_outcome_table(a_first, b_first, outcome, consistent):
    got = pw.outcome(a_first, b_first)
    assert got.outcome == outcome
    assert got.consistent is consistent


def test_every_pair_of_replies_is_covered_and_never_a_side_without_agreement():
    replies = [V1, V2, VT, ERR]
    for x, y in itertools.product(replies, replies):
        got = pw.outcome(x, y)
        if got.outcome in ("a", "b"):
            assert got.orders[0].better == got.orders[1].better == got.outcome
        if ERR in (x, y):
            assert got.outcome is None


def test_orders_record_who_was_first_and_the_mapped_choice():
    got = pw.outcome(V1, V2)
    first, second = got.orders
    assert (first.first, first.better, first.reason) == ("a", "a", "r-1")
    assert (second.first, second.better, second.reason) == ("b", "a", "r-2")
    assert got.reason == "r-1"
    got = pw.outcome(ERR, V1)
    assert got.orders[0].better is None and got.orders[0].reason == "boom"


# --- B8: which cases ---------------------------------------------------------


def test_cases_in_both_reports_with_the_same_question_are_judged_whatever_the_status():
    a = report([rc("x", "PASS"), rc("y", "FAIL"), rc("z", "PASS")])
    b = report([rc("x", "FAIL"), rc("y", "FAIL")])
    cases, skipped = pw.select_cases(a, b)
    assert [c.case_id for c in cases] == ["x", "y"]
    assert skipped == ["z: not judged: only in a"]


def test_an_error_on_either_side_is_not_judged_and_says_which():
    a = report([rc("x", "ERROR"), rc("y"), rc("w", "ERROR")])
    b = report([rc("x"), rc("y", "ERROR"), rc("w", "ERROR")])
    cases, skipped = pw.select_cases(a, b)
    assert cases == []
    assert skipped == [
        "x: not judged: error in a",
        "y: not judged: error in b",
        "w: not judged: error in a and b",
    ]


def test_an_edited_question_and_ids_on_one_side_are_listed():
    a = report([rc("x", question="old"), rc("y")])
    b = report([rc("x", question="new"), rc("y"), rc("only-b")])
    cases, skipped = pw.select_cases(a, b)
    assert [c.case_id for c in cases] == ["y"]
    assert skipped == [
        "x: not judged: the question differs between a and b",
        "only-b: not judged: only in b",
    ]


def test_only_narrows_the_set():
    a = report([rc("x"), rc("y"), rc("z")])
    b = report([rc("x"), rc("y"), rc("z")])
    cases, skipped = pw.select_cases(a, b, only=["y"])
    assert [c.case_id for c in cases] == ["y"]
    assert skipped == []


def test_identical_answers_after_strip_are_a_tie_without_a_call():
    c = case(a="same answer\n", b="  same answer")
    assert c.identical
    assert not case().identical
    got = pw.identical_outcome()
    assert got.outcome == "tie" and got.consistent
    assert got.reason == "identical answers"
    assert [o.better for o in got.orders] == ["tie", "tie"]
    assert [o.first for o in got.orders] == ["a", "b"]
