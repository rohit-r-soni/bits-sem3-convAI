"""NLU interface shared by the rule-based and LLM backends."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional, Protocol

from ..models import NLUResult


@dataclass
class NLUContext:
    """What the dialogue manager tells the NLU about the conversation so far.

    `expected_slot` lets short answers ("Friday", "email", "the second one") be interpreted
    against the question that was just asked.
    """

    today: date
    expected_slot: Optional[str] = None
    stage: str = "idle"
    frame: dict = field(default_factory=dict)
    last_bot_message: str = ""
    visit_options: list[str] = field(default_factory=list)


class NLUBackend(Protocol):
    name: str

    def parse(self, text: str, ctx: NLUContext) -> NLUResult: ...
