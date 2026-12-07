from advisor.conversation import (
    MAX_HISTORY_TURNS,
    Conversation,
    ConversationStore,
    Turn,
    add_turn,
    customer_text,
)


def _turns(n):
    return [Turn(f"q{i}", f"a{i}") for i in range(1, n + 1)]


def _fill(n):
    history = ()
    for t in _turns(n):
        history = add_turn(history, t)
    return history


def test_reset_on_a_new_id_keeps_at_most_20_and_drops_the_least_recently_used():
    store = ConversationStore()
    for i in range(20):
        store.get_or_create(f"s{i}")
    store.reset("new")
    assert len(store._items) == 20
    assert "s0" not in store._items and "new" in store._items and "s1" in store._items


def test_history_keeps_the_last_six_turns():
    assert _fill(6) == tuple(_turns(6))
    history = _fill(7)
    assert history == tuple(_turns(7)[1:])
    conversation = Conversation(history=history, transcript=_turns(7))
    assert conversation.dropped == 1


def test_max_history_turns_is_six():
    assert MAX_HISTORY_TURNS == 6


def test_customer_text_is_the_questions_oldest_first_then_the_current_one():
    history = (Turn("first", "ANSWER-ONE"), Turn("second", "ANSWER-TWO"))
    assert customer_text(history, "third") == "first\nsecond\nthird"


def test_customer_text_of_no_history_is_the_question():
    assert customer_text((), "just this") == "just this"


def test_a_turn_dropped_from_the_window_no_longer_counts():
    history = ()
    for t in [Turn("under 150 euros", "a1"), *_turns(6)]:
        history = add_turn(history, t)
    assert "150" not in customer_text(history, "and in stock?")


def test_store_keeps_20_conversations_and_drops_the_least_recently_used():
    store = ConversationStore()
    first = store.get_or_create("s1")
    for i in range(2, 21):
        store.get_or_create(f"s{i}")
    store.get_or_create("s1")  # touch #1 again
    store.get_or_create("s21")
    assert store.get_or_create("s1") is first
    # s2 was the least recently used: a new one is created for it
    assert store.get_or_create("s2").history == ()


def test_dropped_conversation_is_really_gone():
    store = ConversationStore()
    first = store.get_or_create("s1")
    for i in range(2, 22):
        store.get_or_create(f"s{i}")
    assert store.get_or_create("s1") is not first


def test_reset_gives_a_new_id_and_no_history():
    store = ConversationStore()
    old = store.get_or_create("s")
    old.history = _fill(2)
    new = store.reset("s")
    assert new.id != old.id
    assert new.history == ()
    assert store.get_or_create("s") is new


def test_turns_taken_counts_every_attempt():
    conversation = Conversation()
    assert conversation.turns_taken == 0
    conversation.turns_taken += 1
    assert conversation.history == () and conversation.turns_taken == 1
