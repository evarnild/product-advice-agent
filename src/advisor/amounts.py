"""Which price filters the customer's question supports (§33). Pure.

The model sometimes turns "cheap" or "affordable" into a `max_price`. A price
filter is kept only when its value is a number the question writes in digits
(within 1, to allow "from about 200" sent as 199). Amounts in words are not
read; a doubtful parse only adds candidates, so it errs towards keeping a filter.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Any, TypeGuard

PRICE_FILTERS = ("min_price", "max_price")
TOLERANCE = 1.0

_DIGITS = re.compile(r"\d+")
_DECIMAL = re.compile(r"(?<!\d)(\d+)[.,](\d+)(?!\d)")
_DOT_COMMA_GROUPS = re.compile(r"(?<!\d)\d{1,3}(?:[.,]\d{3})+(?!\d)")
_SPACE_GROUPS = re.compile(r"(?<!\d)\d{1,3}(?:[ \u00a0]\d{3})+(?!\d)")
_THOUSANDS = re.compile(r"(?<!\d)(\d+(?:[.,]\d+)?)\s?k\b")


def stated_amounts(question: str) -> frozenset[float]:
    """Every number the question writes in digits, with the readings it can have."""
    text = question.lower()
    found: set[float] = {float(m) for m in _DIGITS.findall(text)}
    found.update(float(f"{a}.{b}") for a, b in _DECIMAL.findall(text))
    for m in _DOT_COMMA_GROUPS.findall(text):
        found.add(float(re.sub(r"\D", "", m)))
    for m in _SPACE_GROUPS.findall(text):
        found.add(float(re.sub(r"\D", "", m)))
    for m in _THOUSANDS.findall(text):
        found.add(float(m.replace(",", ".")) * 1000)
    return frozenset(found)


def _real_number(v: Any) -> TypeGuard[float]:
    if not isinstance(v, int | float) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(float(v))
    except OverflowError:  # an integer too large for a float: the tool answers
        return False


def unstated_price_filters(question: str, arguments: Mapping[str, Any]) -> dict[str, float]:
    """The `max_price` / `min_price` the question does not support, with their values.

    Values that are not real numbers are left to the tool's own validation, and
    `min_price` 0 excludes nothing, so neither is reported.
    """
    amounts = stated_amounts(question)
    out: dict[str, float] = {}
    for name in PRICE_FILTERS:
        v = arguments.get(name)
        if not _real_number(v):
            continue
        if name == "min_price" and v == 0:
            continue
        if any(abs(v - s) <= TOLERANCE for s in amounts):
            continue
        out[name] = v
    return out
