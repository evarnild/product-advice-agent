import math

import pytest

from advisor.amounts import stated_amounts, unstated_price_filters


@pytest.mark.parametrize(
    ("question", "present"),
    [
        ("Headphones under 200 euros", {200}),
        ("Phone for €200", {200}),
        ("Phone for 200€", {200}),
        ("Phone for 200 euro", {200}),
        ("Laptop, 500 max", {500}),
        ("about 199.99", {199.99}),
        ("a 1.5 m cable", {1.5}),
        ("up to 1,000 euros", {1000, 1, 0}),
        ("up to 1 000 euros", {1000}),
        ("up to 1\u00a0000 euros", {1000}),
        ("up to 1.000 euros", {1000, 1.0}),
        ("up to 1,5 euros", {1.5}),
        ("a laptop around 2k", {2000, 2}),
        ("a laptop around 2 k", {2000}),
        ("a laptop around 2.5k", {2500, 2.5}),
        ("a laptop around 2,5k", {2500}),
        ("under 2K", {2000}),
        ("between 100 and 250", {100, 250}),
        ("from about 200 up to 549", {200, 549}),
        ("a 13 inch laptop", {13}),
        ("a 4k monitor", {4, 4000}),
        ("iPhone 13", {13}),
    ],
)
def test_stated_amounts_reads_digits(question, present):
    assert present <= stated_amounts(question)


@pytest.mark.parametrize(
    "question",
    ["", "Cheap earbuds", "two hundred euros", "a couple of hundred", "a grand"],
)
def test_stated_amounts_ignores_words_and_nothing(question):
    assert stated_amounts(question) == frozenset()


def test_k_needs_a_word_boundary():
    assert 2000 not in stated_amounts("2 keyboards")


def test_stated_amount_is_kept():
    assert unstated_price_filters("under 200 euros", {"max_price": 200}) == {}
    assert unstated_price_filters("500 max", {"max_price": 500.0}) == {}


def test_filter_without_a_number_in_the_question_is_dropped():
    assert unstated_price_filters("Cheap earbuds", {"max_price": 50}) == {"max_price": 50}
    assert unstated_price_filters("", {"max_price": 50}) == {"max_price": 50}


def test_tolerance_edges():
    q = "around 200 euros"
    assert unstated_price_filters(q, {"max_price": 201}) == {}
    assert unstated_price_filters(q, {"max_price": 199}) == {}
    assert unstated_price_filters(q, {"max_price": 201.01}) == {"max_price": 201.01}
    assert unstated_price_filters(q, {"min_price": 198.99}) == {"min_price": 198.99}
    assert unstated_price_filters("from about 200", {"min_price": 199}) == {}


def test_adjusted_number_is_dropped():
    assert unstated_price_filters("under 100", {"max_price": 200}) == {"max_price": 200}
    assert unstated_price_filters("about 900", {"max_price": 1000}) == {"max_price": 1000}


def test_min_price_zero_passes_but_max_price_zero_is_dropped():
    assert unstated_price_filters("cheap", {"min_price": 0}) == {}
    assert unstated_price_filters("cheap", {"min_price": 0.0}) == {}
    assert unstated_price_filters("cheap", {"max_price": 0}) == {"max_price": 0}
    assert unstated_price_filters("room 0", {"max_price": 0}) == {}


def test_no_limit_values_are_dropped():
    assert unstated_price_filters("a 13 inch laptop", {"max_price": 10000}) == {"max_price": 10000}
    assert unstated_price_filters("anything", {"max_price": 100000}) == {"max_price": 100000}


def test_digit_with_another_meaning_keeps_an_equal_filter():
    assert unstated_price_filters("a 13 inch laptop", {"max_price": 13}) == {}
    assert unstated_price_filters("a 4k monitor", {"max_price": 4000}) == {}


def test_thousand_forms_keep_the_filter():
    assert unstated_price_filters("up to 1,000 euros", {"max_price": 1000}) == {}
    assert unstated_price_filters("up to 1 000 euros", {"max_price": 1000}) == {}
    assert unstated_price_filters("up to 1.000 euros", {"max_price": 1000}) == {}
    assert unstated_price_filters("a laptop, 2k", {"max_price": 2000}) == {}
    assert unstated_price_filters("up to 1,5 euros", {"max_price": 1.5}) == {}


@pytest.mark.parametrize("bad", ["50", True, None, float("nan"), float("inf"), [50], 10**400])
def test_values_that_are_not_real_numbers_are_left_alone(bad):
    assert unstated_price_filters("cheap", {"max_price": bad}) == {}
    assert unstated_price_filters("cheap", {"min_price": bad}) == {}


def test_both_filters_are_checked_apart():
    got = unstated_price_filters("under 300", {"min_price": 50, "max_price": 300})
    assert got == {"min_price": 50}
    got = unstated_price_filters("cheap", {"min_price": 50, "max_price": 300})
    assert got == {"min_price": 50, "max_price": 300}


def test_no_filters_and_other_arguments():
    assert unstated_price_filters("cheap", {}) == {}
    assert unstated_price_filters("cheap", {"category": "phone", "limit": 5}) == {}


def test_result_is_a_plain_dict_of_floats_or_ints():
    got = unstated_price_filters("cheap", {"max_price": 50})
    assert isinstance(got, dict)
    assert not math.isnan(got["max_price"])
