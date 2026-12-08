"""Complaint policy: categories, priority rules, SLA, and a small FAQ knowledge base with citations.

The FAQ retriever is deliberately simple (keyword + token overlap scoring) because the corpus
is six short sections; every answer is quoted verbatim from the policy and cited by section ID,
so the assistant never paraphrases policy into something the policy doesn't say.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_TOKEN = re.compile(r"[a-z]+")
_STOP = {"the", "a", "an", "is", "are", "my", "i", "to", "of", "it", "do", "does", "can", "will", "be", "for",
         "and", "or", "in", "on", "what", "how", "me", "if", "you", "your", "about", "this", "that", "with"}


def _tokens(text: str) -> set[str]:
    return {t for t in _TOKEN.findall(text.lower()) if t not in _STOP}


class ComplaintPolicy:
    def __init__(self, policy_file: Path):
        raw = json.loads(Path(policy_file).read_text(encoding="utf-8"))
        self.version: str = raw["version"]
        self.window_days: int = raw["complaint_window_days"]
        self.categories: dict[str, dict] = raw["categories"]
        self.priority_cfg: dict = raw["priority"]
        self.sla_days: dict[str, int] = raw["sla_days"]
        self.resolutions: dict[str, dict] = raw["resolutions"]
        self.faq: list[dict] = raw["faq"]

    def category_label(self, cat: Optional[str]) -> str:
        return self.categories.get(cat or "other", self.categories["other"])["label"]

    def team_for(self, cat: Optional[str]) -> str:
        return self.categories.get(cat or "other", self.categories["other"])["team"]

    def resolution_label(self, key: Optional[str]) -> str:
        return self.resolutions.get(key or "", {}).get("label", key or "-")


@dataclass
class PolicyHit:
    id: str
    title: str
    text: str
    score: float


class PolicyKnowledgeBase:
    """Retrieves the best-matching policy section for a process question."""

    MIN_SCORE = 1.0

    def __init__(self, policy: ComplaintPolicy):
        self.sections = policy.faq

    def search(self, question: str, k: int = 1) -> list[PolicyHit]:
        q = question.lower()
        q_tokens = _tokens(q)
        hits = []
        for s in self.sections:
            phrase_score = sum(2.0 for kw in s["keywords"] if kw in q)          # curated phrases weigh more
            overlap = len(q_tokens & _tokens(s["title"] + " " + s["text"])) * 0.5
            score = phrase_score + overlap
            if score >= self.MIN_SCORE:
                hits.append(PolicyHit(s["id"], s["title"], s["text"], score))
        return sorted(hits, key=lambda h: h.score, reverse=True)[:k]
