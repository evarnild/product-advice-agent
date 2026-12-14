import json

import pytest

from tests.paired_world import World

IDS = [f"c{i}" for i in range(1, 11)]


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def all_pass(**changes):
    return {**{i: "PASS" for i in IDS}, **changes}


def test_sections_come_in_order_with_one_report_a_side(w):
    w.add_report("a1", all_pass(c1="FAIL", c2="FAIL"))
    w.add_report("b1", all_pass(c3="FAIL"))
    code, out, err = w.paired(["a1"], ["b1"])
    assert code == 0, err
    heads = [line for line in out.splitlines() if line.startswith("## ")]
    assert heads[0] == "## 1. Code checks"
    assert heads[1] == "## 2. Noise"
    assert heads[2].startswith("## 3. judge-no-fit verdicts")
    assert heads[3].startswith("## 4. Pairwise preferences")
    assert len(heads) == 4
    assert "a: a1 8/10; mean pass rate 0.800; 0 ERROR" in out
    assert "b: b1 9/10; mean pass rate 0.900; 0 ERROR" in out
    assert "c1: a 0/1, b 1/1" in out and "c2: a 0/1, b 1/1" in out
    assert "c3: a 1/1, b 0/1" in out
    assert (
        "3 cases differ, 2 favour b: too few to test: 3 cases differ; at least 6 are needed" in out
    )


def test_noise_only_with_repeats(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass(gps="FAIL") | {"gps": "PASS", "dead": "FAIL"})
    w.add_report("b2", all_pass() | {"gps": "FAIL", "dead": "FAIL"})
    w.add_report("b3", all_pass() | {"gps": "PASS", "dead": "FAIL"})
    w.add_report("a1x", all_pass() | {"gps": "PASS", "dead": "PASS"})
    code, out, _ = w.paired(["a1x"], ["b1", "b2", "b3"])
    assert code == 0
    assert "a: one run: per-case noise is not measured" in out
    assert "b: 1 of 12 cases passed in some repeats only" in out
    assert "  gps 2/3" in out
    # 0/3 and 3/3 are not noise
    assert "dead 0/3" not in out and "c1 3/3" not in out


def test_repeats_give_rates_and_the_favour_form(w):
    for k, status in enumerate(["PASS", "PASS", "PASS"], start=1):
        w.add_report(f"a{k}", all_pass() | {"gps-watch": status})
    for k, status in enumerate(["PASS", "FAIL", "FAIL"], start=1):
        w.add_report(f"b{k}", all_pass() | {"gps-watch": status})
    code, out, _ = w.paired(["a1", "a2", "a3"], ["b1", "b2", "b3"])
    assert code == 0
    assert "gps-watch: a 3/3, b 1/3" in out
    assert "a: a1 11/11; a2 11/11; a3 11/11; mean pass rate 1.000" in out
    assert "b: b1 11/11; b2 10/11; b3 10/11; mean pass rate 0.939" in out
    assert "cases that favour a (1):" in out


def test_errors_are_counted_and_are_failures(w):
    w.add_report("a1", all_pass(c1="ERROR"))
    w.add_report("b1", all_pass())
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "a: a1 9/10; mean pass rate 0.900; 1 ERROR" in out
    assert "c1: a 0/1, b 1/1" in out


def test_a_significant_difference_is_stated_not_decided(w):
    w.add_report("a1", {i: "FAIL" for i in IDS[:7]} | {i: "PASS" for i in IDS[7:]})
    w.add_report("b1", all_pass())
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "7 cases differ, 7 favour b: B better than A (p = 0.016)" in out


def test_no_evidence_wording(w):
    w.add_report("a1", {i: "FAIL" for i in IDS[:3]} | {i: "PASS" for i in IDS[3:]})
    w.add_report(
        "b1",
        {i: "PASS" for i in IDS[:3]} | {i: "FAIL" for i in IDS[3:6]} | {i: "PASS" for i in IDS[6:]},
    )
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "6 cases differ, 3 favour b: no evidence of a difference (p = 1.000)" in out
    assert "no difference" not in out.replace("no evidence of a difference", "")


def test_no_case_differs(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass())
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "0 cases differ, 0 favour b: no case differs" in out


def test_judge_verdicts_pair_cases_with_a_verdict_on_both_sides(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass())
    w.add_judgements("a1", {"c1": True, "c2": False, "c3": None, "c4": True})
    w.add_judgements("b1", {"c1": True, "c2": True, "c3": True, "c5": False})
    _, out, _ = w.paired(["a1"], ["b1"])
    sec = out.split("## 3.")[1]
    assert "2 cases have a verdict on both sides" in sec
    assert "c2: a 0/1, b 1/1" in sec
    assert "c1" not in sec.split("cases that favour")[1]  # c1 agrees; c3 has no a verdict


def test_missing_judgement_file_is_named(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass())
    w.add_judgements("a1", {"c1": True})
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "b: no judgements file for b1" in out
    assert "0 cases have a verdict on both sides" in out
    assert "a: no judgements file" not in out


def test_an_empty_judgement_file_is_not_a_missing_one(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass())
    w.add_judgements("a1", {"c1": True})
    w.add_judgements("b1", {})  # what the judge writes when nothing was in scope: "\n"
    assert (w.judgements / "b1.jsonl").read_text("utf-8") == "\n"
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "no judgements file" not in out
    assert "0 cases have a verdict on both sides" in out


@pytest.mark.parametrize(
    ("setup", "label"),
    [
        ("trusted", "judge trusted"),
        ("not trusted", "advisory (the judge is not trusted by its validation)"),
        ("missing", "advisory (no validation file)"),
        ("changed", "advisory (the validation was of a different prompt)"),
    ],
)
def test_section_3_trust_label(w, setup, label):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass())
    w.add_judgements("a1", {"c1": True}, prompt="PH")
    w.add_judgements("b1", {"c1": False}, prompt="PH")
    if setup == "trusted":
        w.add_validation(w.judge_validation)
    elif setup == "not trusted":
        w.add_validation(w.judge_validation, verdict="not trusted")
    elif setup == "changed":
        w.add_validation(w.judge_validation, prompt="OTHER")
    _, out, _ = w.paired(["a1"], ["b1"])
    assert f"## 3. judge-no-fit verdicts ({label})" in out


def test_baseline_resolves_to_its_source_report(w):
    w.add_report("20261207T155915Z-ollama", all_pass(c1="FAIL"))
    w.add_report("b1", all_pass())
    w.baseline.write_text(
        json.dumps({"source": "20261207T155915Z-ollama.json", "cases": {"c1": "FAIL"}}),
        encoding="utf-8",
    )
    code, out, err = w.paired(["baseline"], ["b1"])
    assert code == 0, err
    assert "a: 1 report(s): 20261207T155915Z-ollama" in out
    assert "c1: a 0/1, b 1/1" in out


def test_baseline_whose_source_is_missing_exits_2_with_the_words(w):
    w.add_report("b1", all_pass())
    w.baseline.write_text(
        json.dumps({"source": "gone.json", "cases": {"c1": "PASS"}}), encoding="utf-8"
    )
    code, out, err = w.paired(["baseline"], ["b1"])
    assert code == 2
    assert out == ""
    assert "the baseline's source report gone.json is not in evals/runs/" in err


def test_a_mixed_side_exits_2_naming_field_and_reports(w):
    w.add_report("a1", all_pass())
    w.add_report("a2", all_pass(), model="other-model")
    w.add_report("b1", all_pass())
    code, out, err = w.paired(["a1", "a2"], ["b1"])
    assert code == 2 and out == ""
    assert "side a" in err and "model" in err and "a1" in err and "a2" in err


def test_between_side_differences_are_warnings_in_compares_words(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass(), model="m2", prompt_sha256="p2")
    code, out, _ = w.paired(["a1"], ["b1"])
    assert code == 0
    assert "warning: model differs: a m, b m2" in out
    assert "warning: prompt_sha256 differs: a p, b p2" in out


def test_hash_form_note_between_sides(w):
    w.add_report("a1", all_pass())
    path = w.runs / "a1.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["hash_form"]
    path.write_text(json.dumps(data), encoding="utf-8")
    w.add_report("b1", all_pass(), cases_sha256="c2")
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "warning: cases_sha256 differs: a c, b c2; hashed differently (a: raw bytes" in out


def test_an_edited_question_is_left_out_and_listed(w):
    w.add_report("a1", all_pass(), questions={"c1": "old words"})
    w.add_report("b1", all_pass(c9="FAIL"), questions={"c1": "new words"})
    code, out, _ = w.paired(["a1"], ["b1"])
    assert code == 0
    assert "9 cases paired by id" in out
    assert "left out, question differs: c1" in out
    assert "c1:" not in out.split("## 1.")[1]


def test_cases_on_one_side_only_are_counted(w):
    w.add_report("a1", all_pass() | {"extra": "PASS"})
    w.add_report("b1", all_pass() | {"other": "PASS", "other2": "FAIL"})
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "in a only (1): extra" in out
    assert "in b only (2): other, other2" in out


def test_no_shared_case_exits_2(w):
    w.add_report("a1", {"x": "PASS"})
    w.add_report("b1", {"y": "PASS"})
    code, out, err = w.paired(["a1"], ["b1"])
    assert code == 2 and out == ""
    assert "share no case" in err


def test_missing_report_exits_2(w):
    w.add_report("b1", all_pass())
    code, _, err = w.paired(["nope"], ["b1"])
    assert code == 2 and "Cannot read" in err


def test_out_writes_the_same_text_and_nothing_else(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass(c1="FAIL"))
    before = w.snapshot()
    code, stdout, _ = w.paired(["a1"], ["b1"])
    assert code == 0
    assert w.snapshot() == before  # nothing written without --out
    target = w.root / "out" / "paired.md"
    code, stdout2, _ = w.paired(["a1"], ["b1"], "--out", str(target))
    assert stdout2 == stdout
    assert target.read_text(encoding="utf-8") == stdout
    assert [p for p in w.snapshot() if p not in before] == ["out", "out\\paired.md"] or [
        p for p in w.snapshot() if p not in before
    ] == ["out", "out/paired.md"]


# --- section 4: pairwise preferences -----------------------------------------


def two_sides(w):
    w.add_report("a1", all_pass())
    w.add_report("b1", all_pass())


def section4(out):
    return out.split("## 4.")[1]


def test_section_4_counts_wins_losses_and_ties_of_b(w):
    two_sides(w)
    outcomes = {i: "b" for i in IDS[:7]} | {"c8": "a", "c9": "tie", "c10": "tie"}
    w.add_pairwise("a1", "b1", outcomes)
    code, out, err = w.paired(["a1"], ["b1"])
    assert code == 0, err
    s4 = section4(out)
    assert "pair a1 (a) and b1 (b): 10 line(s)" in s4
    assert "over 10 cases: b wins 7, a wins 1, ties 2 (tie share 0.200)" in s4
    assert "judge errors: 0; order-inconsistent outcomes: 0" in s4
    assert "8 cases decided, 7 favour b: no evidence of a difference (p = 0.070)" in s4
    assert (
        "b's win rate over the 8 decided cases (ties left out): 0.875, 95% interval 0.529 to 0.978"
        in s4
    )


def test_section_4_states_a_significant_preference(w):
    two_sides(w)
    w.add_pairwise("a1", "b1", {i: "b" for i in IDS[:8]})
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "8 cases decided, 8 favour b: B better than A (p = 0.008)" in section4(out)


def test_section_4_reverse_file_is_read_with_the_sides_swapped(w):
    two_sides(w)
    # the file is b1__a1: its "a" is this comparison's B
    w.add_pairwise("b1", "a1", {"c1": "a", "c2": "a", "c3": "b", "c4": "tie"})
    code, out, _ = w.paired(["a1"], ["b1"])
    assert code == 0
    s4 = section4(out)
    assert "pair a1 (a) and b1 (b) (read as b1__a1, sides swapped): 4 line(s)" in s4
    assert "over 4 cases: b wins 2, a wins 1, ties 1" in s4


def test_section_4_missing_file_is_named_with_the_command(w):
    two_sides(w)
    _, out, _ = w.paired(["a1"], ["b1"])
    s4 = section4(out)
    assert "no pairwise file for a1 (a) and b1 (b): run advisor-analysis judge-pair a1 b1" in s4
    assert "wins" not in s4


def test_section_4_errors_and_order_inconsistent_are_counted(w):
    two_sides(w)
    w.add_pairwise(
        "a1",
        "b1",
        {"c1": "b", "c2": None, "c3": "tie", "c4": "tie"},
        consistent={"c3": False, "c4": False},
    )
    _, out, _ = w.paired(["a1"], ["b1"])
    s4 = section4(out)
    assert "judge errors: 1; order-inconsistent outcomes: 2" in s4
    assert "over 3 cases: b wins 1, a wins 0, ties 2" in s4


def test_section_4_with_repeats_nets_the_pairs_per_case(w):
    for k in (1, 2, 3):
        w.add_report(f"a{k}", all_pass())
        w.add_report(f"b{k}", all_pass())
    w.add_pairwise("a1", "b1", {"c1": "b", "c2": "a", "c3": "b"})
    w.add_pairwise("a2", "b2", {"c1": "b", "c2": "tie", "c3": "a"})
    w.add_pairwise("a3", "b3", {"c1": "tie", "c2": "a", "c3": "b"})
    code, out, _ = w.paired(["a1", "a2", "a3"], ["b1", "b2", "b3"])
    assert code == 0
    s4 = section4(out)
    # c1: +1 +1 0 = B; c2: -1 0 -1 = A; c3: +1 -1 +1 = B
    assert "over 3 cases: b wins 2, a wins 1, ties 0" in s4
    assert s4.count("line(s)") == 3


def test_section_4_uses_the_smaller_repeat_count(w):
    for n in ("a1", "a2", "b1"):
        w.add_report(n, all_pass())
    w.add_pairwise("a1", "b1", {"c1": "b"})
    _, out, _ = w.paired(["a1", "a2"], ["b1"])
    s4 = section4(out)
    assert s4.count("line(s)") == 1 and "run advisor-analysis judge-pair" not in s4


def test_section_4_ignores_cases_left_out_of_the_pairing(w):
    w.add_report("a1", all_pass(), questions={"c1": "old"})
    w.add_report("b1", all_pass(), questions={"c1": "new"})
    w.add_pairwise("a1", "b1", {"c1": "b", "c2": "b"})
    _, out, _ = w.paired(["a1"], ["b1"])
    assert "over 1 cases: b wins 1" in section4(out)


@pytest.mark.parametrize(
    ("setup", "label"),
    [
        ("trusted", "judge trusted"),
        ("not trusted", "advisory (the judge is not trusted by its validation)"),
        ("missing", "advisory (no validation file)"),
        ("changed", "advisory (the validation was of a different prompt)"),
    ],
)
def test_section_4_trust_label(w, setup, label):
    two_sides(w)
    w.add_pairwise("a1", "b1", {"c1": "b"}, prompt="PW")
    if setup == "trusted":
        w.add_validation(w.pairwise_validation, prompt="PW")
    elif setup == "not trusted":
        w.add_validation(w.pairwise_validation, verdict="not trusted", prompt="PW")
    elif setup == "changed":
        w.add_validation(w.pairwise_validation, prompt="OTHER")
    _, out, _ = w.paired(["a1"], ["b1"])
    assert f"## 4. Pairwise preferences ({label})" in out
    # the two trust labels are independent
    assert "## 3. judge-no-fit verdicts (advisory (no validation file))" in out


def test_the_four_sections_in_order_and_each_ends_with_a_sentence(w):
    two_sides(w)
    w.add_judgements("a1", {"c1": True})
    w.add_judgements("b1", {"c1": False})
    w.add_pairwise("a1", "b1", {"c1": "a"})
    _, out, _ = w.paired(["a1"], ["b1"])
    positions = [out.index(h) for h in ("## 1.", "## 2.", "## 3.", "## 4.")]
    assert positions == sorted(positions)
    assert "too few to test: 1 cases differ; at least 6 are needed" in section4(out)
