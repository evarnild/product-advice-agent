"""The pairwise judge (§39): prompt, schema, parsing, both orders and case selection. Pure.

The caller reads the files, calls the model and writes the results. The judge sees one
case from two reports: the question once, then "Answer 1" and "Answer 2", each with the
searches it ran and its answer. It never sees the status, the checks, the report, the
model, the prompt or §16's verdict, so a preference is independent of them. Every case is
asked in both orders, so position bias can only lower the judge's decisiveness (B7).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from advisor.evals.judge import JudgeError, side_text

PROMPT_PATH = Path(__file__).parent / "prompts" / "judge-pair.md"

Side = Literal["a", "b"]
Better = Literal["a", "b", "tie"]


def template() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def template_sha256(text: str | None = None) -> str:
    """The sha256 of the template, as the pairwise files record it (B10)."""
    return hashlib.sha256((template() if text is None else text).encode("utf-8")).hexdigest()


# --- The case and the prompt (B4, B8) ----------------------------------------


@dataclass(frozen=True)
class PairCase:
    """One case present in both reports with the same question."""

    case_id: str
    question: str
    tools_a: Sequence[Mapping[str, Any]] | None
    answer_a: str
    tools_b: Sequence[Mapping[str, Any]] | None
    answer_b: str

    @property
    def identical(self) -> bool:
        """B8: the two answers are equal after stripping whitespace."""
        return self.answer_a.strip() == self.answer_b.strip()


def pair_text(case: PairCase, *, a_first: bool) -> str:
    """B4: the question once, then the two answers under "Answer 1" and "Answer 2"."""
    first = (case.tools_a, case.answer_a) if a_first else (case.tools_b, case.answer_b)
    second = (case.tools_b, case.answer_b) if a_first else (case.tools_a, case.answer_a)
    return "\n".join(
        [
            f"Customer question: {case.question}",
            "",
            "### Answer 1",
            side_text(*first),
            "",
            "### Answer 2",
            side_text(*second),
        ]
    )


def build_prompt(case: PairCase, *, a_first: bool, text: str | None = None) -> str:
    """The template with the pair filled in (one pass, so a slot-like answer stays as it is)."""
    base = template() if text is None else text
    filled = pair_text(case, a_first=a_first)
    return re.sub(r"\[\[pair\]\]", lambda _: filled, base)


def select_cases(
    a: Mapping[str, Any], b: Mapping[str, Any], only: Sequence[str] | None = None
) -> tuple[list[PairCase], list[str]]:
    """B8: the cases to judge from two parsed reports, and a line for each not judged.

    A case is judged when its id is in both reports with the same question, whatever its
    status, unless either side's status is ERROR. `only` narrows the ids.
    """
    cases_b = {c["id"]: c for c in b["cases"]}
    chosen: list[PairCase] = []
    skipped: list[str] = []
    seen = set()
    for ca in a["cases"]:
        case_id = ca["id"]
        seen.add(case_id)
        if only is not None and case_id not in only:
            continue
        cb = cases_b.get(case_id)
        if cb is None:
            skipped.append(f"{case_id}: not judged: only in a")
        elif ca["question"] != cb["question"]:
            skipped.append(f"{case_id}: not judged: the question differs between a and b")
        elif ca["status"] == "ERROR" or cb["status"] == "ERROR":
            side = (
                "a and b"
                if ca["status"] == cb["status"] == "ERROR"
                else ("a" if ca["status"] == "ERROR" else "b")
            )
            skipped.append(f"{case_id}: not judged: error in {side}")
        else:
            chosen.append(
                PairCase(
                    case_id,
                    ca["question"],
                    ca.get("tools"),
                    ca["answer"],
                    cb.get("tools"),
                    cb["answer"],
                )
            )
    for case_id in cases_b:
        if case_id not in seen and (only is None or case_id in only):
            skipped.append(f"{case_id}: not judged: only in b")
    return chosen, skipped


# --- The reply (B6) ----------------------------------------------------------

# `reason` comes first so the model writes it before the choice.
PAIR_SCHEMA: Mapping[str, Any] = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "better": {"type": "string", "enum": ["1", "2", "tie"]},
    },
    "required": ["reason", "better"],
    "additionalProperties": False,
}

Choice = Literal["1", "2", "tie"]
_CHOICES: Mapping[str, Choice] = {"1": "1", "2": "2", "tie": "tie"}


@dataclass(frozen=True)
class PairVerdict:
    better: Choice
    reason: str


def parse_pair(text: str) -> PairVerdict | JudgeError:
    """B6: the whole reply is one JSON object `{"reason": "...", "better": "1"|"2"|"tie"}`.

    Read strictly (no scan for an object inside prose, a fence or a think block);
    anything else is a `JudgeError`.
    """
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if not isinstance(value, dict):
        return JudgeError("the model answer is not a JSON object")
    raw = value.get("better")
    better = _CHOICES.get(raw) if isinstance(raw, str) else None
    if better is None:
        return JudgeError('the JSON has no \'better\' that is "1", "2" or "tie"')
    reason = value.get("reason")
    if not isinstance(reason, str):
        return JudgeError("the JSON has no string 'reason'")
    return PairVerdict(better, reason.strip())


# --- Both orders (B7) --------------------------------------------------------


@dataclass(frozen=True)
class OrderResult:
    first: Side  # whose answer was shown as "Answer 1"
    better: Better | None  # None: a judge error
    reason: str


def order_result(first: Side, reply: PairVerdict | JudgeError) -> OrderResult:
    """Map one order's reply back to a side."""
    if isinstance(reply, JudgeError):
        return OrderResult(first, None, reply.reason)
    if reply.better == "tie":
        return OrderResult(first, "tie", reply.reason)
    second: Side = "b" if first == "a" else "a"
    return OrderResult(first, first if reply.better == "1" else second, reply.reason)


@dataclass(frozen=True)
class Outcome:
    outcome: Better | None  # None: error
    consistent: bool  # False only when the two orders disagree (B7)
    orders: tuple[OrderResult, OrderResult]

    @property
    def reason(self) -> str:
        """B9: the first order's reason."""
        return self.orders[0].reason


def outcome(a_first: PairVerdict | JudgeError, b_first: PairVerdict | JudgeError) -> Outcome:
    """B7: the replies of the order with A first and the order with B first.

    The side when both orders name it, `tie` when both say tie, `tie` marked
    order-inconsistent when they disagree; an error in either order is `error`.
    """
    first = order_result("a", a_first)
    second = order_result("b", b_first)
    orders = (first, second)
    if first.better is None or second.better is None:
        return Outcome(None, True, orders)
    if first.better == second.better:
        return Outcome(first.better, True, orders)
    return Outcome("tie", False, orders)


def identical_outcome() -> Outcome:
    """B8: equal answers are a tie with no model call."""
    reason = "identical answers"
    return Outcome("tie", True, (OrderResult("a", "tie", reason), OrderResult("b", "tie", reason)))
