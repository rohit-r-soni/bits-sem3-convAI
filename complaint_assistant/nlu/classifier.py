"""Complaint category + priority classifier driven entirely by the sample policy file.

Rule-based on purpose: the category decides which team receives the ticket and the priority
decides the SLA, so the decision must be explainable ("matched: waited, hours") and auditable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..services.policy import ComplaintPolicy

PRIORITY_RANK = {"low": 0, "medium": 1, "high": 2}


def keyword_pattern(kw: str) -> re.Pattern:
    """Long keywords act as stems ("negligen" -> negligence); short ones must match whole words ("fee" != "feel")."""
    kw = kw.lower()
    tail = "" if len(kw) >= 6 else r"(?![a-z])"
    return re.compile(r"(?<![a-z])" + re.escape(kw) + tail)


@dataclass
class Classification:
    category: str
    priority: str
    secondary: list[str] = field(default_factory=list)
    matched: dict[str, list[str]] = field(default_factory=dict)


class ComplaintClassifier:
    def __init__(self, policy: ComplaintPolicy):
        self.policy = policy
        self._cat_patterns = {
            cat: [(kw, keyword_pattern(kw)) for kw in cfg["keywords"]]
            for cat, cfg in policy.categories.items()
        }
        self._high = [keyword_pattern(k) for k in policy.priority_cfg["high_keywords"]]
        self._defaults = policy.priority_cfg["category_default"]

    def has_complaint_signal(self, text: str) -> bool:
        return bool(self.match(text))

    def match(self, text: str) -> dict[str, list[str]]:
        t = text.lower()
        hits = {}
        for cat, pats in self._cat_patterns.items():
            found = [kw for kw, p in pats if p.search(t)]
            if found:
                hits[cat] = found
        return hits

    def classify(self, text: str) -> Classification:
        hits = self.match(text)
        if not hits:
            return Classification(category="other", priority=self._priority(text, ["other"]))
        # Most keyword hits wins; ties go to the category with the higher default priority.
        ranked = sorted(
            hits,
            key=lambda c: (len(hits[c]), PRIORITY_RANK[self._defaults.get(c, "low")]),
            reverse=True,
        )
        return Classification(
            category=ranked[0],
            secondary=ranked[1:],
            priority=self._priority(text, ranked),
            matched=hits,
        )

    def _priority(self, text: str, categories: list[str]) -> str:
        if any(p.search(text.lower()) for p in self._high):
            return "high"
        return max((self._defaults.get(c, "low") for c in categories), key=PRIORITY_RANK.get)

    def priority_for(self, text: str, category: str, secondary: list[str]) -> str:
        return self._priority(text, [category, *secondary])
