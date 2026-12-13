"""Paired statistics for two sides of eval runs (§39). Pure: the caller reads the files.

A *side* is one report or several repeats of one configuration, each as `(name, report)`.
The case, not the repeat, is the unit (repeats of one case are not independent). Every test
here is the exact two-sided sign test on the cases that favour a side, in integers; floats
appear only in the Wilson interval. Nothing here decides anything: each section ends with a
sentence, never a verdict on the change.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from advisor.evals.baseline import SOURCE_FIELDS, source_warnings

Side = Sequence[tuple[str, Mapping[str, Any]]]

LEVEL = Fraction(1, 20)
MIN_DIFFERING = 6  # a split of 5 or fewer cannot reach p < 0.05


class PairedError(ValueError):
    """The two sides cannot be paired (exit 2)."""


# --- The test ---------------------------------------------------------------


def sign_test(n: int, x: int) -> Fraction:
    """B17: p = min(1, 2 * sum_{i<=min(x, n-x)} C(n, i) / 2**n), exact."""
    if n < 0 or not 0 <= x <= n:
        raise ValueError("need 0 <= x <= n")
    if n == 0:
        return Fraction(1)
    tail = sum(math.comb(n, i) for i in range(min(x, n - x) + 1))
    return min(Fraction(1), Fraction(2 * tail, 2**n))


def format_p(p: Fraction) -> str:
    """The p value to 3 decimals (`0.0625` prints `0.062`, as `format` rounds a tie to even)."""
    return f"{float(p):.3f}"


def sign_sentence(n: int, x: int, *, better: str = "B", other: str = "A") -> str:
    """B17: the sentence for n cases of which x favour `better`."""
    if n == 0:
        return "no case differs"
    p = sign_test(n, x)
    line = f"p = {format_p(p)}"
    if n < MIN_DIFFERING:
        return f"too few to test: {n} cases differ; at least {MIN_DIFFERING} are needed ({line})"
    if p < LEVEL:
        winner, loser = (better, other) if 2 * x > n else (other, better)
        return f"{winner} better than {loser} ({line})"
    return f"no evidence of a difference ({line})"


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The Wilson score interval of a proportion `wins / n` (n > 0)."""
    if n <= 0 or not 0 <= wins <= n:
        raise ValueError("need n > 0 and 0 <= wins <= n")
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


# --- Rates and who a case favours (B16) --------------------------------------

Values = Mapping[str, Sequence[bool | None]]  # case id -> one value per repeat (None: none)


def rate(values: Sequence[bool | None]) -> tuple[int, int] | None:
    """B16: (successes, repeats with a value), or None when no repeat has a value."""
    have = [v for v in values if v is not None]
    return (sum(1 for v in have if v), len(have)) if have else None


@dataclass(frozen=True)
class CaseRates:
    case_id: str
    a: tuple[int, int]
    b: tuple[int, int]

    def text(self) -> str:
        return f"{self.case_id}: a {self.a[0]}/{self.a[1]}, b {self.b[0]}/{self.b[1]}"


@dataclass(frozen=True)
class Favour:
    """B16: cases split by which side's rate is higher."""

    favour_a: tuple[CaseRates, ...]
    favour_b: tuple[CaseRates, ...]
    even: int

    @property
    def n(self) -> int:
        return len(self.favour_a) + len(self.favour_b)


def favour(a: Values, b: Values, ids: Sequence[str]) -> Favour:
    """Split `ids` by rate; a case with no value on a side is left out (it has no rate)."""
    to_a: list[CaseRates] = []
    to_b: list[CaseRates] = []
    even = 0
    for case_id in ids:
        ra, rb = rate(a.get(case_id, ())), rate(b.get(case_id, ()))
        if ra is None or rb is None:
            continue
        fa, fb = Fraction(*ra), Fraction(*rb)
        if fa > fb:
            to_a.append(CaseRates(case_id, ra, rb))
        elif fb > fa:
            to_b.append(CaseRates(case_id, ra, rb))
        else:
            even += 1
    return Favour(tuple(to_a), tuple(to_b), even)


# --- Which reports and cases pair (B21) --------------------------------------


def side_check(side: Side, label: str) -> None:
    """B21 within a side: one provider, model and the three hashes, else `PairedError`."""
    first_name, first = side[0]
    for name, report in side[1:]:
        for key in SOURCE_FIELDS:
            if report.get(key) != first.get(key):
                raise PairedError(
                    f"side {label}: {key} differs between {first_name} "
                    f"({first.get(key) or '(none)'}) and {name} ({report.get(key) or '(none)'}); "
                    "a side is repeats of one configuration"
                )


def between_warnings(a: Side, b: Side) -> list[str]:
    """B21 between sides: compare's words, `a` and `b` for the two sides."""
    return source_warnings(a[0][1], b[0][1], "a", "b")


def _questions(side: Side) -> dict[str, str]:
    questions: dict[str, str] = {}
    for _, report in side:
        for case in report["cases"]:
            questions.setdefault(case["id"], case["question"])
    return questions


@dataclass(frozen=True)
class Pairing:
    ids: tuple[str, ...]  # shared, same question, in side A's order
    edited: tuple[str, ...]  # same id, different question: left out
    only_a: tuple[str, ...]
    only_b: tuple[str, ...]


def pair_cases(a: Side, b: Side) -> Pairing:
    """B21: pair by id; an id whose question differs is left out and listed."""
    qa, qb = _questions(a), _questions(b)
    ids = [i for i in qa if i in qb and qa[i] == qb[i]]
    edited = [i for i in qa if i in qb and qa[i] != qb[i]]
    if not ids:
        raise PairedError("the two sides share no case (same id and same question)")
    return Pairing(
        tuple(ids),
        tuple(edited),
        tuple(i for i in qa if i not in qb),
        tuple(i for i in qb if i not in qa),
    )


# --- Trust labels (B20) ------------------------------------------------------

_VERDICT_LINE = "**Verdict: trusted.**"
_PROMPT_LINE = "- Prompt sha256: "


def trust_label(validation: str | None, prompt_hashes: Sequence[str]) -> str:
    """B20: `judge trusted`, or `advisory` with the reason.

    `validation` is the text of a `validation.md` (None: the file is missing); the label is
    trusted only when it says trusted and its prompt sha256 is the one every judgement used.
    """
    if validation is None:
        return "advisory (no validation file)"
    lines = validation.splitlines()
    if not any(line.startswith(_VERDICT_LINE) for line in lines):
        return "advisory (the judge is not trusted by its validation)"
    recorded = [
        line[len(_PROMPT_LINE) :].strip() for line in lines if line.startswith(_PROMPT_LINE)
    ]
    used = set(prompt_hashes)
    if not recorded or not used:
        return "advisory (no prompt hash to match the validation against)"
    if used != {recorded[0]}:
        return "advisory (the validation was of a different prompt)"
    return "judge trusted"


# --- Sections (B18) ----------------------------------------------------------


def _mean(rates: Sequence[Fraction]) -> str:
    return f"{float(sum(rates) / len(rates)):.3f}" if rates else "n/a"


def code_values(side: Side, ids: Sequence[str]) -> dict[str, list[bool | None]]:
    """B18.1: per case, one value per repeat that ran it; only PASS is a success."""
    out: dict[str, list[bool | None]] = {i: [] for i in ids}
    for _, report in side:
        status = {c["id"]: c["status"] for c in report["cases"]}
        for case_id in ids:
            if case_id in status:
                out[case_id].append(status[case_id] == "PASS")
    return out


def _signal(a: Values, b: Values, ids: Sequence[str]) -> list[str]:
    f = favour(a, b, ids)
    lines = [f"cases that favour a ({len(f.favour_a)}):" + ("" if f.favour_a else " none")]
    lines += [f"  {c.text()}" for c in f.favour_a]
    lines.append(f"cases that favour b ({len(f.favour_b)}):" + ("" if f.favour_b else " none"))
    lines += [f"  {c.text()}" for c in f.favour_b]
    lines.append(f"even: {f.even}")
    lines.append(
        f"{f.n} cases differ, {len(f.favour_b)} favour b: " + sign_sentence(f.n, len(f.favour_b))
    )
    return lines


def _runs(side: Side, ids: Sequence[str]) -> tuple[list[str], list[Fraction]]:
    """Passed/total per report over the paired cases that report ran."""
    parts: list[str] = []
    rates: list[Fraction] = []
    wanted = set(ids)
    for name, report in side:
        status = [c["status"] for c in report["cases"] if c["id"] in wanted]
        passed = sum(1 for s in status if s == "PASS")
        parts.append(f"{name} {passed}/{len(status)}")
        if status:
            rates.append(Fraction(passed, len(status)))
    return parts, rates


def section_code(a: Side, b: Side, ids: Sequence[str]) -> list[str]:
    """B18.1: passed/total per repeat, the mean rate, the split and the test."""
    va, vb = code_values(a, ids), code_values(b, ids)
    lines = ["## 1. Code checks", ""]
    for label, side in (("a", a), ("b", b)):
        parts, rates = _runs(side, ids)
        errors = sum(
            1 for _, r in side for c in r["cases"] if c["id"] in set(ids) and c["status"] == "ERROR"
        )
        lines.append(
            f"{label}: {'; '.join(parts)}; mean pass rate {_mean(rates)}; "
            f"{errors} ERROR (counted as a failure)"
        )
    return [*lines, *_signal(va, vb, ids)]


def section_noise(a: Side, b: Side, ids: Sequence[str]) -> list[str]:
    """B18.2: the cases that passed in some repeats and failed in others, per side."""
    lines = ["## 2. Noise", ""]
    for label, side in (("a", a), ("b", b)):
        if len(side) == 1:
            lines.append(f"{label}: one run: per-case noise is not measured")
            continue
        values = code_values(side, ids)
        noisy = []
        for case_id in ids:
            r = rate(values[case_id])
            if r is not None and 0 < r[0] < r[1]:
                noisy.append(f"{case_id} {r[0]}/{r[1]}")
        lines.append(f"{label}: {len(noisy)} of {len(ids)} cases passed in some repeats only")
        lines += [f"  {n}" for n in noisy]
    return lines


def judge_values(
    side: Side, judgements: Mapping[str, Sequence[Mapping[str, Any]] | None], ids: Sequence[str]
) -> tuple[dict[str, list[bool | None]], list[str]]:
    """B18.3: each case's non-null verdicts, one per judged repeat; and reports with no file."""
    out: dict[str, list[bool | None]] = {i: [] for i in ids}
    missing: list[str] = []
    for name, _ in side:
        rows = judgements.get(name)
        if rows is None:
            missing.append(name)
            continue
        verdicts = {r["case_id"]: r["pass"] for r in rows if isinstance(r.get("pass"), bool)}
        for case_id in ids:
            if case_id in verdicts:
                out[case_id].append(verdicts[case_id])
    return out, missing


def section_judge(
    a: Side,
    b: Side,
    ids: Sequence[str],
    judgements: Mapping[str, Sequence[Mapping[str, Any]] | None],
    trust: str,
) -> list[str]:
    """B18.3: §16's `judge-no-fit` verdicts, paired; a case needs a verdict on both sides."""
    va, missing_a = judge_values(a, judgements, ids)
    vb, missing_b = judge_values(b, judgements, ids)
    shared = [i for i in ids if rate(va[i]) is not None and rate(vb[i]) is not None]
    lines = [f"## 3. judge-no-fit verdicts ({trust})", ""]
    for label, missing in (("a", missing_a), ("b", missing_b)):
        lines += [
            f"{label}: no judgements file for {name} (run advisor-analysis judge on it)"
            for name in missing
        ]
    lines.append(f"{len(shared)} cases have a verdict on both sides")
    return [*lines, *_signal(va, vb, shared)]


@dataclass(frozen=True)
class PairFile:
    """One (A_k, B_k) pair's judgement file as found: `rows` is None when neither name exists."""

    a: str
    b: str
    rows: Sequence[Mapping[str, Any]] | None
    swapped: bool = False  # found as `<b>__<a>.jsonl`: read with the sides swapped


def _as_ab(row: Mapping[str, Any], swapped: bool) -> str | None:
    """The row's outcome from side A's point of view: "a", "b", "tie" or None (an error)."""
    outcome = row.get("outcome")
    if outcome not in ("a", "b", "tie"):
        return None
    if swapped and outcome != "tie":
        return "b" if outcome == "a" else "a"
    return str(outcome)


def section_pairwise(
    a: Side, b: Side, ids: Sequence[str], files: Sequence[PairFile], trust: str
) -> list[str]:
    """B18.4: B's wins, losses and ties over cases, the test, the interval, errors."""
    lines = [f"## 4. Pairwise preferences ({trust})", ""]
    wanted = set(ids)
    net: dict[str, int] = {}
    errors = inconsistent = 0
    found = 0
    for f in files:
        if f.rows is None:
            lines.append(
                f"no pairwise file for {f.a} (a) and {f.b} (b): "
                f"run advisor-analysis judge-pair {f.a} {f.b}"
            )
            continue
        found += 1
        how = f" (read as {f.b}__{f.a}, sides swapped)" if f.swapped else ""
        lines.append(f"pair {f.a} (a) and {f.b} (b){how}: {len(f.rows)} line(s)")
        for row in f.rows:
            case_id = row.get("case_id")
            if case_id not in wanted:
                continue
            side = _as_ab(row, f.swapped)
            if side is None:
                errors += 1
                continue
            if row.get("consistent") is False:
                inconsistent += 1
            net[str(case_id)] = net.get(str(case_id), 0) + (
                1 if side == "b" else -1 if side == "a" else 0
            )
    if not found:
        return lines
    wins = sum(1 for v in net.values() if v > 0)
    losses = sum(1 for v in net.values() if v < 0)
    ties = len(net) - wins - losses
    decided = wins + losses
    share = f"{ties / len(net):.3f}" if net else "n/a"
    lines.append(
        f"over {len(net)} cases: b wins {wins}, a wins {losses}, ties {ties} (tie share {share})"
    )
    lines.append(f"judge errors: {errors}; order-inconsistent outcomes: {inconsistent}")
    if decided:
        lo, hi = wilson(wins, decided)
        lines.append(
            f"b's win rate over the {decided} decided cases (ties left out): "
            f"{wins / decided:.3f}, 95% interval {lo:.3f} to {hi:.3f} (Wilson)"
        )
    lines.append(f"{decided} cases decided, {wins} favour b: " + sign_sentence(decided, wins))
    return lines


def header(a: Side, b: Side, pairing: Pairing, warnings: Sequence[str]) -> list[str]:
    def names(side: Side) -> str:
        return ", ".join(n for n, _ in side)

    lines = [
        "# Paired comparison",
        "",
        f"a: {len(a)} report(s): {names(a)}",
        f"b: {len(b)} report(s): {names(b)}",
        f"{len(pairing.ids)} cases paired by id",
    ]
    if pairing.edited:
        lines.append(f"left out, question differs: {', '.join(pairing.edited)}")
    if pairing.only_a:
        lines.append(f"in a only ({len(pairing.only_a)}): {', '.join(pairing.only_a)}")
    if pairing.only_b:
        lines.append(f"in b only ({len(pairing.only_b)}): {', '.join(pairing.only_b)}")
    lines += [f"warning: {w}" for w in warnings]
    return lines


def paired_text(
    a: Side,
    b: Side,
    *,
    judgements: Mapping[str, Sequence[Mapping[str, Any]] | None],
    judge_trust: str,
    pairwise: Sequence[str] | None = None,
) -> str:
    """The whole report (B15, B18): the sections in order, each ending with a sentence."""
    side_check(a, "a")
    side_check(b, "b")
    pairing = pair_cases(a, b)
    ids = pairing.ids
    blocks = [
        header(a, b, pairing, between_warnings(a, b)),
        section_code(a, b, ids),
        section_noise(a, b, ids),
        section_judge(a, b, ids, judgements, judge_trust),
    ]
    if pairwise is not None:
        blocks.append(list(pairwise))
    return "\n\n".join("\n".join(block) for block in blocks) + "\n"
