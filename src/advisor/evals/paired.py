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
