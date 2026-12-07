import json

import pytest

from advisor.agent import (
    FALLBACK_ANSWER,
    MAX_TURNS,
    SEARCH_FIRST_TEXT,
    Tool,
    answer_question,
    load_system_prompt,
    run_agent,
    search_tool,
)
from advisor.catalogue import (
    Product,
    keyword_set,
    keywords_matched,
    load_catalogue,
    search_products,
)
from advisor.models.base import Message, ModelError, ModelTurn, ToolCall, Usage
from advisor.models.fake import ScriptedModelClient
from advisor.tracing import NoopTracer
from tests.helpers import RecordingTracer

CAT = [
    Product("P-001", "Alpha Phone", "Acme", "phone", 100.0, True, {"ram": "4 GB"}, "d"),
    Product("P-002", "Beta Phone", "Acme", "phone", 50.0, True, {}, "d"),
    Product("P-003", "Gamma Laptop", "Acme", "laptop", 500.0, True, {}, "d"),
]


def call(args, name="search_products", cid="c1"):
    return ModelTurn(tool_calls=(ToolCall(cid, name, args),), usage=Usage(5, 2), model="fake-1")


def final(text):
    return ModelTurn(text=text, usage=Usage(7, 3), model="fake-1")


def tool_results_sent(request):
    last = request.messages[-1]
    assert last.role == "user"
    return last.tool_results


def test_tool_call_then_final_text():
    fake = ScriptedModelClient([call({"category": "phone", "max_price": 80}), final("Try P-002.")])
    result = run_agent("phone under 80?", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "Try P-002."
    assert not result.fallback
    assert len(fake.requests) == 2
    assert [r.schema for r in fake.requests] == [None, None]
    assert all(m.text != SEARCH_FIRST_TEXT for m in fake.requests[1].messages)
    first = fake.requests[0]
    assert first.messages[0].text == "phone under 80?"
    assert [t.name for t in first.tools] == ["search_products"]
    assert first.system == load_system_prompt()
    (res,) = tool_results_sent(fake.requests[1])
    assert res.call_id == "c1"
    assert not res.is_error
    items = json.loads(res.content)
    assert [i["id"] for i in items] == ["P-002"]
    assert items[0]["name"] == "Beta Phone"
    # the assistant's tool call is in the history the model sees
    assert fake.requests[1].messages[1].tool_calls[0].arguments == {
        "category": "phone",
        "max_price": 80,
    }


def test_tool_arguments_reach_search():
    fake = ScriptedModelClient(
        [call({"category": "laptop", "keywords": ["gamma"], "limit": 1}), final("ok")]
    )
    run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    items = json.loads(tool_results_sent(fake.requests[1])[0].content)
    assert [i["id"] for i in items] == ["P-003"]


def test_no_result_is_empty_list_not_error():
    fake = ScriptedModelClient([call({"category": "camera"}), final("none")])
    run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    (res,) = tool_results_sent(fake.requests[1])
    assert not res.is_error
    assert json.loads(res.content) == []


def test_fallback_after_exactly_five_turns():
    assert MAX_TURNS == 5
    fake = ScriptedModelClient([call({"category": "phone"})], repeat_last=True)
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert len(fake.requests) == 5
    assert result.answer == FALLBACK_ANSWER
    assert result.fallback
    assert FALLBACK_ANSWER == (
        "I couldn't find a good answer to that. "
        "Try asking about a product category or a price range."
    )


def test_final_text_on_fifth_turn_is_kept():
    fake = ScriptedModelClient([call({})] * 4 + [final("late")])
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "late"
    assert len(fake.requests) == 5


def test_unknown_tool_gives_error_result_and_counts_as_a_turn():
    fake = ScriptedModelClient(
        [call({}, name="launch_rocket"), final("sorry"), final("sorry again")]
    )
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "sorry again"
    (res,) = tool_results_sent(fake.requests[1])
    assert res.is_error
    assert "launch_rocket" in res.content
    # another tool name is not a search: the model is still asked to search
    assert len(fake.requests) == 3
    assert fake.requests[2].messages[-1] == Message("user", SEARCH_FIRST_TEXT)


def test_bad_arguments_give_error_result():
    bad_args = [
        {"category": "toaster"},
        {"max_price": "lots"},
        {"keywords": "notalist"},
        {"limit": "x"},
        {"bogus": 1},
        {"in_stock_only": "yes"},
    ]
    for args in bad_args:
        fake = ScriptedModelClient([call(args), final("fixed")])
        result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
        (res,) = tool_results_sent(fake.requests[1])
        assert res.is_error, args
        assert result.answer == "fixed"


def test_multiple_calls_in_one_turn_all_answered_in_order():
    turn = ModelTurn(
        tool_calls=(
            ToolCall("a", "search_products", {"category": "phone"}),
            ToolCall("b", "nope", {}),
        )
    )
    fake = ScriptedModelClient([turn, final("done")])
    run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    results = tool_results_sent(fake.requests[1])
    assert [r.call_id for r in results] == ["a", "b"]
    assert [r.is_error for r in results] == [False, True]


def test_tool_that_raises_unexpectedly_becomes_error_result():
    def boom(args):
        raise ValueError("kaput")

    from advisor.models.base import ToolSpec

    tool = Tool(ToolSpec("search_products", "x", {}), boom)
    fake = ScriptedModelClient([call({}), final("ok")])
    run_agent("q", fake, [tool], NoopTracer())
    (res,) = tool_results_sent(fake.requests[1])
    assert res.is_error


def test_empty_turn_counts_and_continues():
    fake = ScriptedModelClient([ModelTurn(), final("then text"), final("after request")])
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "after request"
    assert result.turns == 3
    assert len(fake.requests) == 3


def test_text_before_any_search_gets_one_request_to_search():
    fake = ScriptedModelClient(
        [
            final("Let me check the catalogue."),
            call({"category": "phone", "max_price": 80}),
            final("Try P-002."),
        ]
    )
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "Try P-002."
    assert result.turns == 3
    assert not result.fallback
    assert len(fake.requests) == 3
    assert fake.requests[1].messages[-2:] == (
        Message("assistant", "Let me check the catalogue."),
        Message("user", SEARCH_FIRST_TEXT),
    )


def test_text_after_the_request_is_the_answer():
    fake = ScriptedModelClient(
        [final("I only help with electronics."), final("Sorry, I only help with electronics.")]
    )
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "Sorry, I only help with electronics."
    assert result.turns == 2
    assert not result.fallback
    assert len(fake.requests) == 2
    asks = [m for m in fake.requests[1].messages if m.text == SEARCH_FIRST_TEXT]
    assert len(asks) == 1


def test_the_request_uses_one_of_the_five_turns():
    fake = ScriptedModelClient([final("x")] + [call({"category": "phone"})] * 4)
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert len(fake.requests) == MAX_TURNS
    assert result.answer == FALLBACK_ANSWER
    assert result.fallback
    assert result.turns == MAX_TURNS
    assert fake.requests[1].messages[-1].text == SEARCH_FIRST_TEXT


def test_text_on_the_last_turn_is_kept_without_a_search():
    fake = ScriptedModelClient([call({}, name="nope")] * 4 + [final("late")])
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "late"
    assert not result.fallback
    assert len(fake.requests) == 5


def test_text_on_turn_four_is_asked_and_text_on_turn_five_is_returned():
    fake = ScriptedModelClient([call({}, name="nope")] * 3 + [final("x"), final("y")])
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "y"
    assert result.turns == 5
    assert not result.fallback
    assert len(fake.requests) == 5
    assert fake.requests[4].messages[-1] == Message("user", SEARCH_FIRST_TEXT)


def test_a_search_keeps_counting_after_later_tool_turns():
    fake = ScriptedModelClient([call({"category": "phone"}), call({}, name="nope"), final("done")])
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    assert result.answer == "done"
    assert len(fake.requests) == 3


def test_the_request_shows_as_one_more_generation_in_the_trace():
    tracer = RecordingTracer()
    fake = ScriptedModelClient(
        [final("Let me check the catalogue."), call({"category": "phone"}), final("ans")]
    )
    run_agent("q", fake, [search_tool(CAT)], tracer)
    assert tracer.kinds == ["generation", "generation", "tool", "generation"]
    assert tracer.events[0][3] == "Let me check the catalogue."


def test_search_first_text_is_pinned():
    assert SEARCH_FIRST_TEXT == (
        "You answered without searching the catalogue. If my question is about "
        "products, call search_products first and answer from what it returns. "
        "If it is not about the shop's products, reply without searching."
    )


def test_tracer_sees_generations_and_tools_in_order():
    tracer = RecordingTracer()
    fake = ScriptedModelClient([call({"category": "phone"}), final("ans")])
    run_agent("q", fake, [search_tool(CAT)], tracer)
    assert tracer.kinds == ["generation", "tool", "generation"]
    assert tracer.events[0][1:3] == ("fake-1", Usage(5, 2))
    assert tracer.events[0][4] == ["search_products"]
    assert tracer.events[1][1:] == (
        "search_products",
        {"category": "phone"},
        search_tool(CAT).run({"category": "phone"}),
        False,
    )
    assert tracer.events[2][3] == "ans"


def test_system_prompt_file_content():
    p = load_system_prompt()
    assert "search_products" in p
    assert "id" in p


ARG_CAT = [
    Product("P-010", "Cheap Phone", "Acme", "phone", 50.0, True, {"ram": "2 GB"}, "basic"),
    Product("P-011", "Mid Phone", "Acme", "phone", 150.0, False, {"ram": "4 GB"}, "solid zoom"),
    Product("P-012", "Pro Phone", "Acme", "phone", 250.0, True, {"ram": "8 GB"}, "zoom lens"),
    Product("P-013", "Max Phone", "Acme", "phone", 350.0, True, {"ram": "16 GB"}, "huge"),
]


AMOUNTS = "between 100, 160 and 200 euros, or 9999"  # states every price the tests send


def _ids_for(args):
    fake = ScriptedModelClient([call(args), final("ok")])
    run_agent(AMOUNTS, fake, [search_tool(ARG_CAT)], NoopTracer())
    (res,) = tool_results_sent(fake.requests[1])
    assert not res.is_error
    return [i["id"] for i in json.loads(res.content)]


def test_each_tool_argument_alone_changes_the_results():
    assert _ids_for({}) == ["P-010", "P-011", "P-012", "P-013"]
    assert _ids_for({"min_price": 200}) == ["P-012", "P-013"]
    assert _ids_for({"max_price": 200}) == ["P-010", "P-011"]
    assert _ids_for({"keywords": ["zoom"]}) == ["P-011", "P-012"]
    assert _ids_for({"in_stock_only": True}) == ["P-010", "P-012", "P-013"]
    assert _ids_for({"limit": 2}) == ["P-010", "P-011"]
    assert _ids_for({"category": "laptop"}) == []


def test_tool_result_carries_all_fields_including_specs():
    fake = ScriptedModelClient([call({"limit": 1}), final("ok")])
    run_agent("q", fake, [search_tool(ARG_CAT)], NoopTracer())
    (item,) = json.loads(tool_results_sent(fake.requests[1])[0].content)
    assert item == {
        "id": "P-010",
        "name": "Cheap Phone",
        "brand": "Acme",
        "category": "phone",
        "price_eur": 50.0,
        "in_stock": True,
        "specs": {"ram": "2 GB"},
        "description": "basic",
    }


def test_bad_argument_errors_name_the_argument():
    cases = [
        ({"max_price": "lots"}, "max_price"),
        ({"max_price": True}, "max_price"),
        ({"min_price": "x"}, "min_price"),
        ({"min_price": False}, "min_price"),
        ({"limit": "x"}, "limit"),
        ({"limit": True}, "limit"),
        ({"limit": 2.5}, "limit"),
        ({"keywords": "notalist"}, "keywords"),
        ({"keywords": [1]}, "keywords"),
        ({"in_stock_only": "yes"}, "in_stock_only"),
        ({"category": "toaster"}, "category"),
        ({"bogus": 1}, "bogus"),
    ]
    for args, name in cases:
        fake = ScriptedModelClient([call(args), final("fixed")])
        run_agent("q", fake, [search_tool(CAT)], NoopTracer())
        (res,) = tool_results_sent(fake.requests[1])
        assert res.is_error, args
        assert f"{name}" in res.content, (args, res.content)
        assert "failed" not in res.content, (args, res.content)


def test_failed_run_closes_the_trace_then_raises():
    tracer = RecordingTracer()
    fake = ScriptedModelClient([ModelError("down")])
    with pytest.raises(ModelError):
        answer_question("q", fake, [search_tool(CAT)], tracer)
    assert tracer.kinds == ["begin", "check", "fail"]
    assert tracer.events[1][1:3] == ("input", True)
    assert tracer.events[2] == ("fail", "ModelError: down")


def test_failed_run_does_not_record_finish():
    tracer = RecordingTracer()
    with pytest.raises(RuntimeError):
        answer_question("q", ScriptedModelClient([RuntimeError("x")]), [], tracer)
    assert "finish" not in tracer.kinds


def test_unparsable_ollama_arguments_get_an_error_result_and_the_run_goes_on():
    fake = ScriptedModelClient(
        [call({"_unparsable_arguments": "not json"}), final("Sorry, try again.")]
    )
    result = run_agent("q", fake, [search_tool(CAT)], NoopTracer())
    (tool_result,) = tool_results_sent(fake.requests[1])
    assert tool_result.is_error
    assert "unknown argument(s): _unparsable_arguments" in tool_result.content
    assert result.answer == "Sorry, try again."


def _tool_events(tracer):
    return [e for e in tracer.events if e[0] == "tool"]


def test_tracer_gets_the_rows_the_model_got():
    fake = ScriptedModelClient([call({"category": "phone", "max_price": 80}), final("ok")])
    tracer = RecordingTracer()
    run_agent("a phone under 80", fake, [search_tool(CAT)], tracer)
    (event,) = _tool_events(tracer)
    (res,) = tool_results_sent(fake.requests[1])
    assert event[3] == json.loads(res.content)
    assert [r["id"] for r in event[3]] == ["P-002"]
    assert res.content == json.dumps(event[3])
    assert event[4] is False


def test_tracer_gets_an_empty_list_on_every_error_path():
    def boom(args):
        raise RuntimeError("bug")

    from advisor.models.base import ToolSpec

    bad = Tool(ToolSpec("broken", "x", {}), boom)
    script = [
        ModelTurn(
            tool_calls=(
                ToolCall("a", "no_such_tool", {}),
                ToolCall("b", "search_products", {"category": "toaster"}),
                ToolCall("c", "broken", {}),
            ),
            usage=Usage(1, 1),
            model="fake-1",
        ),
        final("done"),
    ]
    tracer = RecordingTracer()
    run_agent("q", ScriptedModelClient(script), [search_tool(CAT), bad], tracer)
    events = _tool_events(tracer)
    assert [e[1] for e in events] == ["no_such_tool", "search_products", "broken"]
    assert [e[3] for e in events] == [[], [], []]
    assert all(e[4] is True for e in events)


MANY = [
    Product(f"P-{i:03d}", f"Phone {i}", "Acme", "phone", float(i), True, {}, "plain")
    for i in range(1, 16)
]


def _ids_many(args):
    fake = ScriptedModelClient([call(args), final("ok")])
    run_agent("q", fake, [search_tool(MANY)], NoopTracer())
    (res,) = tool_results_sent(fake.requests[1])
    assert not res.is_error
    return [i["id"] for i in json.loads(res.content)]


def test_tool_default_limit_is_ten_and_explicit_limit_is_passed_through():
    assert len(_ids_many({})) == 10
    assert len(_ids_many({"limit": 3})) == 3
    assert len(_ids_many({"limit": 99})) == 10


def test_tool_ranks_by_keywords_matched_and_any_keyword_matches():
    assert _ids_for({"keywords": ["zoom", "solid", "nothing"]}) == ["P-011", "P-012"]
    assert _ids_for({"keywords": ["zoom", "lens"]}) == ["P-012", "P-011"]


def test_schema_text_says_any_keyword_matches_and_default_ten():
    props = search_tool(ARG_CAT).spec.parameters["properties"]
    kw = props["keywords"]["description"]
    assert "Any one keyword can match" in kw and "more of the keywords come first" in kw
    assert "all appear" not in kw
    assert "default 10" in props["limit"]["description"]
    desc = " ".join(search_tool(ARG_CAT).spec.description.split())
    assert "each row has keywords_matched" in desc
    assert "no product matches any keyword" in desc and "keywords_matched 0" in desc


def test_prompt_tells_the_model_to_put_distinguishing_words_in_keywords():
    text = " ".join(load_system_prompt().split())
    assert (
        "Put the words that distinguish what the customer wants (a use such as "
        '"student" or "running", a feature such as "noise-cancelling") into '
        "`keywords`; extra keywords no longer empty a search."
    ) in text


def test_prompt_tells_the_model_to_set_in_stock_only_only_when_asked():
    text = " ".join(load_system_prompt().split())
    assert (
        "Set `in_stock_only` only when the customer asks for products in stock; "
        "otherwise leave it off, so an out-of-stock match can still be named and flagged."
    ) in text


def test_prompt_tells_the_model_to_set_a_price_filter_only_for_a_stated_amount():
    text = " ".join(load_system_prompt().split())
    assert (
        "Never invent a price limit. Set `max_price` or `min_price` only when the "
        'customer writes an amount (a number), such as "under 200 euros", '
        '"about 900 euros" or "500 max". "Cheap", "budget", "affordable", '
        '"inexpensive" and "good value" are not an amount: for "Any affordable '
        'lamp for the desk?" search without `max_price` and `min_price`, and '
        "put the lower-priced results first in your answer instead. Do not say that "
        "the results fit, exceed or are within the customer's budget, price range or "
        "price limit unless the customer wrote an amount: just give each product's price."
    ) in text


def test_prompt_empty_result_line_does_not_offer_a_higher_budget_unprompted():
    text = " ".join(load_system_prompt().split())
    assert (
        "suggest how the customer could widen the search (another category or fewer "
        "keywords; a higher price limit only when the customer gave one)."
    ) in text
    assert "a higher budget" not in text


def test_committed_catalogue_student_laptop_under_700_finds_p009():
    # §22 AC4, no fake: P-009 was the 10th cheapest of {laptop, max_price 700}.
    catalogue = load_catalogue()
    found = search_products(catalogue, category="laptop", max_price=700, keywords=["student"])
    assert found[0].id == "P-009"
    fake = ScriptedModelClient([call({"category": "laptop", "max_price": 700}), final("ok")])
    run_agent("a laptop under 700", fake, [search_tool(catalogue)], NoopTracer())
    (res,) = tool_results_sent(fake.requests[1])
    ids = [i["id"] for i in json.loads(res.content)]
    assert len(ids) == 10
    assert "P-009" in ids


# --- §22 B11 / AC9: keyword fallback and keywords_matched in the tool ---


def _rows(args, catalogue=ARG_CAT):
    fake = ScriptedModelClient([call(args), final("ok")])
    run_agent(AMOUNTS, fake, [search_tool(catalogue)], NoopTracer())
    (res,) = tool_results_sent(fake.requests[1])
    assert not res.is_error
    return json.loads(res.content)


def test_no_match_keyword_search_falls_back_to_filter_only_rows_with_count_zero():
    rows = _rows({"category": "phone", "keywords": ["student"]})
    assert [r["id"] for r in rows] == ["P-010", "P-011", "P-012", "P-013"]
    assert all(r["keywords_matched"] == 0 for r in rows)
    # same rows as the filter-only search, in the normal order
    assert [r["id"] for r in rows] == _ids_for({"category": "phone"})


def test_fallback_respects_category_price_stock_and_limit():
    kw = ["nothing-like-this"]
    assert [r["id"] for r in _rows({"category": "phone", "min_price": 200, "keywords": kw})] == [
        "P-012",
        "P-013",
    ]
    assert [r["id"] for r in _rows({"max_price": 160, "keywords": kw})] == ["P-010", "P-011"]
    assert [r["id"] for r in _rows({"in_stock_only": True, "keywords": kw})] == [
        "P-010",
        "P-012",
        "P-013",
    ]
    assert [r["id"] for r in _rows({"limit": 2, "keywords": kw})] == ["P-010", "P-011"]
    assert _rows({"category": "laptop", "keywords": kw}) == []
    assert _rows({"min_price": 9999, "keywords": kw}) == []


def test_search_with_matches_has_no_fallback_rows_and_counts_each_row():
    rows = _rows({"keywords": ["zoom", "lens", "nothing"]})
    assert [(r["id"], r["keywords_matched"]) for r in rows] == [("P-012", 2), ("P-011", 1)]


def test_duplicate_and_spelling_variant_keywords_count_once():
    cat = [
        Product("P-020", "Quiet Phone", "Acme", "phone", 10.0, True, {}, "in-ear noise cancelling")
    ]
    rows = _rows({"keywords": ["in-ear", "in ear", "IN-EAR", "noise-cancelling"]}, cat)
    assert rows[0]["keywords_matched"] == 2


def test_blank_only_keywords_have_no_field_and_no_fallback_change():
    for kws in ([" "], [""], ["-", " "], []):
        rows = _rows({"category": "phone", "keywords": kws})
        assert [r["id"] for r in rows] == ["P-010", "P-011", "P-012", "P-013"]
        assert all("keywords_matched" not in r for r in rows)
    assert _rows({"category": "laptop", "keywords": [" "]}) == []


def test_search_without_keywords_has_no_keywords_matched_field():
    rows = _rows({"category": "phone"})
    assert rows and all("keywords_matched" not in r for r in rows)


def test_blank_keywords_alongside_real_ones_still_count():
    rows = _rows({"keywords": ["", "zoom"]})
    assert [(r["id"], r["keywords_matched"]) for r in rows] == [("P-011", 1), ("P-012", 1)]


def test_prompt_tells_the_model_a_zero_match_row_is_not_a_fit():
    text = " ".join(load_system_prompt().split())
    assert (
        "A row with `keywords_matched` 0 does not have the features asked for: say so, "
        "and do not present it as a fit."
    ) in text


# --- §33 amendment 2: price filters the question does not contain are dropped ---

NOTE = (
    "These price filters were not applied: the customer's question does not contain "
    "that amount. The results are not limited by price. Do not tell the customer "
    "there is a price limit."
)


def test_invented_price_cap_is_dropped_and_the_model_is_told():
    fake = ScriptedModelClient([call({"category": "phone", "max_price": 50}), final("Try these.")])
    tracer = RecordingTracer()
    run_agent("Cheap phones?", fake, [search_tool(CAT)], tracer)
    (res,) = tool_results_sent(fake.requests[1])
    assert not res.is_error
    body = json.loads(res.content)
    assert body["ignored_filters"] == {"max_price": 50}
    assert body["note"] == NOTE
    assert [r["id"] for r in body["results"]] == ["P-002", "P-001"]
    (event,) = _tool_events(tracer)
    assert event[2] == {"category": "phone", "not_applied": {"max_price": 50}}
    assert [r["id"] for r in event[3]] == ["P-002", "P-001"]
    assert event[4] is False


def test_stated_amount_keeps_the_cap_and_the_plain_list():
    fake = ScriptedModelClient([call({"category": "phone", "max_price": 80}), final("ok")])
    tracer = RecordingTracer()
    run_agent("A phone under 80 euros", fake, [search_tool(CAT)], tracer)
    (res,) = tool_results_sent(fake.requests[1])
    items = json.loads(res.content)
    assert isinstance(items, list)
    assert [i["id"] for i in items] == ["P-002"]
    (event,) = _tool_events(tracer)
    assert event[2] == {"category": "phone", "max_price": 80}


def test_min_price_zero_alone_is_untouched():
    fake = ScriptedModelClient([call({"min_price": 0}), final("ok")])
    tracer = RecordingTracer()
    run_agent("cheap stuff", fake, [search_tool(CAT)], tracer)
    (res,) = tool_results_sent(fake.requests[1])
    assert isinstance(json.loads(res.content), list)
    assert "not_applied" not in _tool_events(tracer)[0][2]


def test_only_the_unstated_filter_is_dropped():
    fake = ScriptedModelClient([call({"min_price": 60, "max_price": 500}), final("ok")])
    tracer = RecordingTracer()
    run_agent("a laptop for 500 euros", fake, [search_tool(CAT)], tracer)
    body = json.loads(tool_results_sent(fake.requests[1])[0].content)
    assert body["ignored_filters"] == {"min_price": 60}
    assert [r["id"] for r in body["results"]] == ["P-002", "P-001", "P-003"]
    assert _tool_events(tracer)[0][2] == {"max_price": 500, "not_applied": {"min_price": 60}}


def test_a_second_search_is_checked_against_the_same_question():
    fake = ScriptedModelClient(
        [
            call({"max_price": 80}, cid="a"),
            call({"max_price": 600}, cid="b"),
            call({"max_price": 80}, cid="c"),
            final("ok"),
        ]
    )
    run_agent("something under 80", fake, [search_tool(CAT)], NoopTracer())
    first = json.loads(tool_results_sent(fake.requests[1])[0].content)
    assert isinstance(first, list)
    second = json.loads(tool_results_sent(fake.requests[2])[0].content)
    assert second["ignored_filters"] == {"max_price": 600}
    third = json.loads(tool_results_sent(fake.requests[3])[0].content)
    assert isinstance(third, list)
    assert [r["id"] for r in third] == ["P-002"]


def test_a_number_too_large_for_a_float_does_not_end_the_run():
    fake = ScriptedModelClient(
        [call({"max_price": 10**400}), call({"max_price": 10**400}, cid="b"), final("ok")]
    )
    result = run_agent("Cheap phones?", fake, [search_tool(CAT)], NoopTracer())
    (res,) = tool_results_sent(fake.requests[1])
    assert res.is_error
    assert res.content == "error: tool failed (OverflowError)"
    assert result.answer == "ok"


def test_a_bad_argument_still_gives_its_error_string():
    fake = ScriptedModelClient([call({"max_price": "50"}), final("ok")])
    (res,) = tool_results_sent(_after(fake, "Cheap phones?"))
    assert res.is_error
    assert res.content == "error: 'max_price' must be a number"


def _after(fake, question):
    run_agent(question, fake, [search_tool(CAT)], NoopTracer())
    return fake.requests[1]


def test_other_tools_are_never_touched():
    from advisor.models.base import ToolSpec

    seen = []

    def run(args):
        seen.append(dict(args))
        return [{"x": 1}]

    other = Tool(ToolSpec("other", "x", {}), run)
    fake = ScriptedModelClient([call({"max_price": 50}, name="other"), final("ok"), final("ok")])
    tracer = RecordingTracer()
    run_agent("cheap", fake, [other], tracer)
    assert seen == [{"max_price": 50}]
    assert json.loads(tool_results_sent(fake.requests[1])[0].content) == [{"x": 1}]
    assert _tool_events(tracer)[0][2] == {"max_price": 50}


def test_unknown_tool_is_unchanged():
    fake = ScriptedModelClient([call({"max_price": 50}, name="nope"), final("ok"), final("ok")])
    (res,) = tool_results_sent(_after(fake, "cheap"))
    assert res.content == "error: unknown tool 'nope'"


def test_tool_description_says_an_unstated_price_filter_is_ignored():
    description = " ".join(search_tool(CAT).spec.description.split())
    assert (
        "A price filter the customer's question does not contain as a number is ignored."
    ) in description


def test_joined_keyword_matches_hyphenated_text_and_counts_once():  # §32 T6
    cat = [Product("P-020", "Watch", "Acme", "phone", 10.0, True, {}, "with heart-rate tracking")]
    rows = _rows({"keywords": ["heartrate"]}, cat)
    assert [(r["id"], r["keywords_matched"]) for r in rows] == [("P-020", 1)]
    rows = _rows({"keywords": ["heartrate", "heart rate", "heart-rate"]}, cat)
    assert [(r["id"], r["keywords_matched"]) for r in rows] == [("P-020", 1)]


# --- §30: a named product the filters drop is still shown, marked ---


def _real(args):
    return _rows(args, load_catalogue())


def _last_named(rows, pid):
    assert rows[-1]["id"] == pid
    return rows[-1]


def test_named_product_dropped_by_stock_filter_is_appended_with_its_real_fields():
    rows = _real({"keywords": ["Sonavo Quiet Pro"], "in_stock_only": True})
    p = _last_named(rows, "P-004")
    assert (p["category"], p["price_eur"], p["in_stock"]) == ("headphones", 159, False)
    assert p["filters_failed"] == ["in_stock_only"]
    assert p["keywords_matched"] == 1
    front = rows[:-1]
    assert front and all(r["keywords_matched"] == 0 and r["in_stock"] for r in front)
    assert all("filters_failed" not in r for r in front)


def test_named_product_dropped_by_stock_with_matching_category():
    rows = _real({"keywords": ["Norvik Canvas 13"], "category": "tablet", "in_stock_only": True})
    p = _last_named(rows, "P-024")
    assert (p["category"], p["price_eur"], p["in_stock"]) == ("tablet", 799, False)
    assert p["filters_failed"] == ["in_stock_only"]


def test_named_product_dropped_by_category_and_price():
    base = {"keywords": ["Norvik Fold"], "category": "tablet", "in_stock_only": True}
    rows = _real({**base, "max_price": 200})
    p = _last_named(rows, "P-017")
    assert (p["category"], p["price_eur"], p["in_stock"]) == ("phone", 1499, False)
    assert p["filters_failed"] == ["category", "max_price", "in_stock_only"]
    assert all("filters_failed" not in r for r in rows[:-1])
    rows = _real({**base, "min_price": 100})
    assert _last_named(rows, "P-017")["filters_failed"] == ["category", "in_stock_only"]


def test_search_naming_no_product_is_unchanged():
    cat = load_catalogue()
    args = {"keywords": ["student"], "category": "tablet", "max_price": 200}
    rows = _real(args)
    words = keyword_set(["student"])
    expected = search_products(
        cat, category="tablet", max_price=200, keywords=["student"], limit=10
    )
    if not expected:  # no tablet under 200 mentions "student": the B11 fallback rows
        expected = search_products(cat, category="tablet", max_price=200, limit=10)
    assert expected
    assert [r["id"] for r in rows] == [p.id for p in expected]
    assert [r["keywords_matched"] for r in rows] == [keywords_matched(p, words) for p in expected]
    assert all("filters_failed" not in r for r in rows)


NAMED = [
    Product("P-001", "Alpha Phone", "Acme", "phone", 100.0, True, {}, "d"),
    Product("P-002", "Beta Phone", "Acme", "phone", 50.0, False, {}, "d"),
    Product("P-003", "Gamma Laptop", "Acme", "laptop", 500.0, True, {}, "d"),
    Product("P-004", "Quiet Pro", "Acme", "laptop", 700.0, True, {}, "d"),
    Product("P-005", "Sonavo Quiet Pro", "Acme", "laptop", 800.0, False, {}, "d"),
]


def test_named_product_passing_every_filter_is_returned_once_unmarked():
    rows = _rows({"keywords": ["Alpha Phone"], "category": "phone"}, NAMED)
    assert [r["id"] for r in rows] == ["P-001"]
    assert "filters_failed" not in rows[0]


def test_brand_and_partial_name_add_no_row():
    rows = _rows({"keywords": ["Acme"], "category": "laptop", "in_stock_only": True}, NAMED)
    assert all("filters_failed" not in r for r in rows)
    rows = _rows({"keywords": ["Pro"], "in_stock_only": True}, NAMED)
    assert [r["id"] for r in rows] == ["P-004"]
    # "Quiet Pro" is a whole name (P-004, passes) and a part of P-005's name
    rows = _rows({"keywords": ["Quiet Pro"], "in_stock_only": True}, NAMED)
    assert [r["id"] for r in rows] == ["P-004"]


def test_name_variants_in_case_and_separators_add_the_row():
    for kw in ("norvik fold", "Norvik-Fold", "NORVIK FOLD", "NorvikFold"):
        rows = _real({"keywords": [kw], "in_stock_only": True})
        assert rows[-1]["id"] == "P-017", kw
        assert rows[-1]["filters_failed"] == ["in_stock_only"]


def test_two_names_add_two_rows_and_a_repeated_name_one():
    rows = _rows(
        {"keywords": ["Beta Phone", "Sonavo Quiet Pro", "Beta Phone"], "in_stock_only": True}, NAMED
    )
    named = [r for r in rows if "filters_failed" in r]
    assert [r["id"] for r in named] == ["P-002", "P-005"]
    assert [r["id"] for r in rows[-2:]] == ["P-002", "P-005"]


def test_no_or_blank_keywords_add_no_named_rows():
    for kws in (None, [], [" "], ["", "-"]):
        args = {"in_stock_only": True}
        if kws is not None:
            args["keywords"] = kws
        rows = _rows(args, NAMED)
        assert all("filters_failed" not in r for r in rows)
        assert all(r["in_stock"] for r in rows)


def test_limit_neither_cuts_nor_counts_named_rows():
    rows = _rows({"keywords": ["Beta Phone"], "in_stock_only": True, "limit": 1}, NAMED)
    # the fallback has rows (nothing in stock matches), cut to one; the named row follows
    assert len(rows) == 2
    assert rows[0]["keywords_matched"] == 0 and "filters_failed" not in rows[0]
    assert rows[1]["id"] == "P-002"
    rows = _rows(
        {"keywords": ["Sonavo Quiet Pro", "Beta Phone"], "in_stock_only": True, "limit": 1}, NAMED
    )
    assert [r["id"] for r in rows if "filters_failed" in r] == ["P-002", "P-005"]


def test_full_name_search_puts_the_product_first_under_limit_one():
    for name, pid in (("Sonavo Quiet Pro", "P-004"), ("Norvik Fold", "P-017")):
        rows = _real({"keywords": [name], "limit": 1})
        assert [r["id"] for r in rows] == [pid]


def test_tracer_gets_the_named_rows_too():
    fake = ScriptedModelClient(
        [call({"keywords": ["Beta Phone"], "in_stock_only": True}), final("ok")]
    )
    tracer = RecordingTracer()
    run_agent("q", fake, [search_tool(NAMED)], tracer)
    (event,) = _tool_events(tracer)
    (res,) = tool_results_sent(fake.requests[1])
    assert event[3] == json.loads(res.content)
    assert event[3][-1]["filters_failed"] == ["in_stock_only"]


def test_tool_description_explains_filters_failed():
    desc = " ".join(search_tool(NAMED).spec.description.split())
    assert "A row with filters_failed is a product the customer named" in desc
    assert "do not offer it as a fit" in desc


def test_named_product_failing_only_min_price_is_appended():
    rows = _real({"keywords": ["Sonavo Quiet Pro"], "min_price": 200})
    p = _last_named(rows, "P-004")
    assert p["filters_failed"] == ["min_price"]
    assert (p["category"], p["price_eur"], p["in_stock"]) == ("headphones", 159, False)


def test_named_product_passing_every_filter_but_cut_by_limit_is_not_appended():
    # Decision (a) of §30: only products the filters drop are added, not ones `limit` cuts.
    rows = _real({"keywords": ["Norvik Fold", "phone", "camera"]})
    assert len(rows) == 10
    assert "P-017" not in [r["id"] for r in rows]
    assert all("filters_failed" not in r for r in rows)


# --- §37: history ------------------------------------------------------------

from advisor.conversation import Turn  # noqa: E402


def test_no_history_sends_exactly_the_question():
    def run(**kw):
        fake = ScriptedModelClient([call({"category": "phone"}), final("ok")])
        tracer = RecordingTracer()
        run_agent("phones?", fake, [search_tool(CAT)], tracer, **kw)
        return fake.requests, tracer.events

    plain = run()
    assert plain[0][0].messages == (Message("user", "phones?"),)
    assert run(history=()) == plain


def test_history_is_replayed_as_user_assistant_pairs_then_the_question():
    history = (Turn("q1", "a1"), Turn("q2", "a2"))
    fake = ScriptedModelClient([call({"category": "phone"}), final("a3")])
    run_agent("q3", fake, [search_tool(CAT)], NoopTracer(), history)
    expected = (
        Message("user", "q1"),
        Message("assistant", "a1"),
        Message("user", "q2"),
        Message("assistant", "a2"),
        Message("user", "q3"),
    )
    assert fake.requests[0].messages == expected
    assert fake.requests[1].messages[:5] == expected
    for m in fake.requests[0].messages:
        assert not m.tool_calls and not m.tool_results


def test_a_followup_after_a_search_does_not_replay_earlier_tool_results():
    first = ScriptedModelClient([call({"category": "phone"}), final("Try P-002.")])
    run_agent("phones?", first, [search_tool(CAT)], NoopTracer())
    second = ScriptedModelClient([final("ok")], repeat_last=True)
    run_agent(
        "cheaper?", second, [search_tool(CAT)], NoopTracer(), (Turn("phones?", "Try P-002."),)
    )
    assert all(not m.tool_results and not m.tool_calls for m in second.requests[0].messages)


def test_answer_question_returns_str_and_does_not_touch_the_history():
    history = (Turn("q1", "a1"),)
    fake = ScriptedModelClient([call({"category": "phone"}), final("a2")])
    out = answer_question("q2", fake, [search_tool(CAT)], NoopTracer(), history)
    assert out == "a2"
    assert history == (Turn("q1", "a1"),)
    assert fake.requests[0].messages[0] == Message("user", "q1")


def test_the_tracer_begins_with_the_current_question_only():
    tracer = RecordingTracer()
    fake = ScriptedModelClient([call({"category": "phone"}), final("a2")])
    answer_question("q2", fake, [search_tool(CAT)], tracer, (Turn("q1", "a1"),))
    assert tracer.events[0] == ("begin", "q2")


def test_a_followup_answered_without_searching_gets_the_search_first_text_once():
    fake = ScriptedModelClient([final("from memory"), final("still no search")])
    result = run_agent("and cheaper?", fake, [search_tool(CAT)], NoopTracer(), (Turn("q", "a"),))
    assert result.answer == "still no search"
    assert len(fake.requests) == 2
    nudges = [m for m in fake.requests[1].messages if m.text == SEARCH_FIRST_TEXT]
    assert len(nudges) == 1


def test_a_price_limit_stated_in_an_earlier_customer_turn_is_kept():
    fake = ScriptedModelClient([call({"category": "phone", "max_price": 150}), final("ok")])
    history = (Turn("phones under 150 euros", "Try P-001."),)
    run_agent("and in stock?", fake, [search_tool(CAT)], NoopTracer(), history)
    (res,) = tool_results_sent(fake.requests[1])
    assert isinstance(json.loads(res.content), list)


def test_a_number_only_in_an_earlier_answer_is_dropped():
    fake = ScriptedModelClient([call({"category": "phone", "max_price": 150}), final("ok")])
    history = (Turn("anything good?", "Try X at 150 euros"),)
    run_agent("and in stock?", fake, [search_tool(CAT)], NoopTracer(), history)
    body = json.loads(tool_results_sent(fake.requests[1])[0].content)
    assert body["ignored_filters"] == {"max_price": 150}


def test_history_empty_gives_the_old_behaviour_for_the_price_rule():
    fake = ScriptedModelClient([call({"max_price": 150}), final("ok")])
    run_agent("something good", fake, [search_tool(CAT)], NoopTracer(), ())
    body = json.loads(tool_results_sent(fake.requests[1])[0].content)
    assert body["ignored_filters"] == {"max_price": 150}
