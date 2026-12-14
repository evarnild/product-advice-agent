from fractions import Fraction

import pytest

from advisor.evals.baseline import compare, source_warnings
from advisor.evals.paired import (
    PairedError,
    between_warnings,
    favour,
    format_p,
    pair_cases,
    rate,
    side_check,
    sign_sentence,
    sign_test,
    wilson,
)


def test_sign_test_hand_values():
    assert sign_test(0, 0) == 1
    assert sign_test(5, 0) == Fraction(1, 16)  # 0.0625
    assert sign_test(6, 0) == Fraction(1, 32)  # 0.03125
    assert sign_test(6, 6) == Fraction(1, 32)
    assert sign_test(6, 3) == 1  # symmetric
    assert sign_test(10, 5) == 1
    assert sign_test(10, 1) == Fraction(2 * 11, 1024)
    assert sign_test(7, 1) == Fraction(2 * 8, 128)


def test_sign_test_large_n_is_exact():
    # n = 60, x = 20: 2 * sum_{i<=20} C(60, i) / 2**60, checked against the definition.
    import math

    want = Fraction(2 * sum(math.comb(60, i) for i in range(21)), 2**60)
    assert sign_test(60, 20) == want
    assert sign_test(60, 40) == want
    assert 0.0 < float(want) < 0.05
    assert format_p(sign_test(60, 30)) == "1.000"


def test_sign_test_rejects_impossible_counts():
    with pytest.raises(ValueError):
        sign_test(3, 4)


def test_p_prints_to_three_decimals():
    assert format_p(Fraction(1, 32)) == "0.031"
    assert format_p(Fraction(1)) == "1.000"
    assert format_p(Fraction(1, 16)) == "0.062"


def test_sentences():
    assert sign_sentence(0, 0) == "no case differs"
    s5 = sign_sentence(5, 0)
    assert s5.startswith("too few to test: 5 cases differ; at least 6 are needed")
    assert "0.062" in s5  # still prints p
    assert sign_sentence(6, 6).startswith("B better than A")
    assert sign_sentence(6, 0).startswith("A better than B")
    assert sign_sentence(6, 3).startswith("no evidence of a difference")
    assert "0.031" in sign_sentence(6, 6)
    # p = 0.109 at 8 of 10 differing: not below 0.05
    assert sign_sentence(10, 8).startswith("no evidence of a difference")
    assert sign_sentence(10, 9).startswith("B better than A")  # p = 0.021


def test_wilson_8_of_10():
    lo, hi = wilson(8, 10)
    assert round(lo, 3) == 0.490
    assert round(hi, 3) == 0.943


def test_wilson_extremes_stay_inside_0_1():
    lo, hi = wilson(0, 5)
    assert lo == 0.0 and 0.0 < hi < 1.0
    lo, hi = wilson(5, 5)
    assert hi == 1.0 and 0.0 < lo < 1.0
    with pytest.raises(ValueError):
        wilson(0, 0)


def test_rate_counts_only_repeats_with_a_value():
    assert rate([True, False, True]) == (2, 3)
    assert rate([True, None, False]) == (1, 2)
    assert rate([None, None]) is None
    assert rate([]) is None


def test_favour_with_unequal_repeat_counts():
    a = {"x": [True, True, True], "y": [True], "z": [False, False], "w": [True, None], "n": [None]}
    b = {"x": [True, False, False], "y": [True, True], "z": [False], "w": [True], "n": [True]}
    f = favour(a, b, ["x", "y", "z", "w", "n"])
    assert [c.text() for c in f.favour_a] == ["x: a 3/3, b 1/3"]
    assert f.favour_b == ()
    assert f.even == 3  # y 1/1 vs 2/2, z 0/2 vs 0/1, w 1/1 vs 1/1
    assert f.n == 1  # n has no value on A: left out


def test_favour_one_report_each_is_the_discordant_split():
    a = {"c1": [True], "c2": [False], "c3": [True], "c4": [False]}
    b = {"c1": [False], "c2": [True], "c3": [True], "c4": [True]}
    f = favour(a, b, list(a))
    assert [c.case_id for c in f.favour_a] == ["c1"]
    assert [c.case_id for c in f.favour_b] == ["c2", "c4"]
    assert f.even == 1


def rep(cases, **extra):
    base = {
        "provider": "ollama",
        "model": "m",
        "cases_sha256": "c",
        "prompt_sha256": "p",
        "catalogue_sha256": "k",
        "hash_form": "lf",
        "cases": [
            {"id": i, "question": q, "answer": "x", "status": "PASS"} for i, q in cases.items()
        ],
    }
    base.update(extra)
    return base


def test_side_check_accepts_repeats_of_one_configuration():
    side = [("r1", rep({"a": "q"})), ("r2", rep({"a": "q"}, started="later"))]
    side_check(side, "a")


@pytest.mark.parametrize(
    "field", ["provider", "model", "cases_sha256", "prompt_sha256", "catalogue_sha256"]
)
def test_side_check_names_field_and_reports(field):
    side = [("r1", rep({"a": "q"})), ("r2", rep({"a": "q"}, **{field: "other"}))]
    with pytest.raises(PairedError) as e:
        side_check(side, "b")
    text = str(e.value)
    assert field in text and "r1" in text and "r2" in text and "side b" in text


def test_between_warnings_use_compares_words():
    a = [("r1", rep({"a": "q"}, model="m1"))]
    b = [("r2", rep({"a": "q"}, model="m2", prompt_sha256="p2"))]
    assert between_warnings(a, b) == [
        "model differs: a m1, b m2",
        "prompt_sha256 differs: a p, b p2",
    ]
    assert between_warnings(a, a) == []


def test_between_warnings_include_the_hash_form_note():
    a = [("r1", rep({"a": "q"}, hash_form="raw"))]
    a[0][1].pop("hash_form")
    b = [("r2", rep({"a": "q"}, prompt_sha256="p2"))]
    (w,) = between_warnings(a, b)
    assert w.startswith("prompt_sha256 differs: a p, b p2; hashed differently (a: raw bytes")
    assert "b: lf" in w and "does not show whether the content changed" in w


def test_compare_and_source_warnings_share_one_text():
    old = {**rep({"a": "q"}), "source": "s", "cases": {"a": "PASS"}}
    new = rep({"a": "q"}, model="m2", cases_sha256="c2")
    old.pop("hash_form")
    assert compare(new, old).warnings == source_warnings(old, new, "baseline", "report")
    assert compare(new, old).warnings[0] == "model differs: baseline m, report m2"
    assert (
        "hashed differently (baseline: raw bytes, before §29, report: lf)"
        in (compare(new, old).warnings[1])
    )


def test_pair_cases_by_id_and_question():
    a = [("r1", rep({"x": "q1", "y": "q2", "z": "q3"}))]
    b = [("r2", rep({"x": "q1", "y": "EDITED", "w": "q4"}))]
    p = pair_cases(a, b)
    assert p.ids == ("x",)
    assert p.edited == ("y",)
    assert p.only_a == ("z",)
    assert p.only_b == ("w",)


def test_pair_cases_no_shared_case():
    with pytest.raises(PairedError, match="share no case"):
        pair_cases([("r1", rep({"x": "q"}))], [("r2", rep({"x": "other"}))])
