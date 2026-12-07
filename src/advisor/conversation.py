"""A conversation: the turns the advisor sees, and the store that keeps them.

Pure: no I/O and no SDK. The agent stays stateless; the caller adds turns.
"""

from __future__ import annotations

import secrets
import threading
from collections import OrderedDict
from dataclasses import dataclass, field

MAX_HISTORY_TURNS = 6
MAX_CONVERSATIONS = 20


@dataclass(frozen=True)
class Turn:
    question: str
    answer: str


def add_turn(history: tuple[Turn, ...], turn: Turn) -> tuple[Turn, ...]:
    """Append a turn and keep the last MAX_HISTORY_TURNS."""
    return (*history, turn)[-MAX_HISTORY_TURNS:]


def customer_text(history: tuple[Turn, ...] | list[Turn], question: str) -> str:
    """What the customer wrote: every question in the history, then this one.

    Answers never count: a price the advisor wrote is not an amount the
    customer stated (§33).
    """
    return "\n".join([*(t.question for t in history), question])


def _new_id() -> str:
    return secrets.token_hex(8)


@dataclass
class Conversation:
    id: str = field(default_factory=_new_id)
    history: tuple[Turn, ...] = ()
    transcript: list[Turn] = field(default_factory=list)
    turns_taken: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def dropped(self) -> int:
        """How many shown turns the advisor no longer sees."""
        return len(self.transcript) - len(self.history)


class ConversationStore:
    """At most `max_conversations`, least recently used out first."""

    def __init__(self, max_conversations: int = MAX_CONVERSATIONS) -> None:
        self._max = max_conversations
        self._items: OrderedDict[str, Conversation] = OrderedDict()
        self._guard = threading.Lock()

    def get_or_create(self, session_id: str) -> Conversation:
        with self._guard:
            found = self._items.get(session_id)
            if found is None:
                found = Conversation()
                self._items[session_id] = found
            self._items.move_to_end(session_id)
            while len(self._items) > self._max:
                self._items.popitem(last=False)
            return found

    def reset(self, session_id: str) -> Conversation:
        with self._guard:
            fresh = Conversation()
            self._items[session_id] = fresh
            self._items.move_to_end(session_id)
            while len(self._items) > self._max:
                self._items.popitem(last=False)
            return fresh
