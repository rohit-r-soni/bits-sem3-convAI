"""Lexicons that map free-text phrases to canonical slot values (departments, resolutions, contact channel)."""
from __future__ import annotations

import re
from typing import Optional

from ..services.policy import ComplaintPolicy
from ..services.records import HospitalRecordsService

CONTACT_WORDS = {
    "phone": "phone", "call": "phone", "mobile": "phone", "telephone": "phone", "ring": "phone",
    "email": "email", "e-mail": "email", "mail": "email",
    "sms": "sms", "text": "sms", "message": "sms", "whatsapp": "sms",
}
_CONTACT_ALT = "|".join(sorted(map(re.escape, CONTACT_WORDS), key=len, reverse=True))
# "contact me by email", "reach me on phone", "via sms", "prefer email"
CONTACT_IN_SENTENCE = re.compile(
    rf"\b(?:by|via|on|through|over|prefer|preferably|using)\s+(?:a\s+|an\s+)?({_CONTACT_ALT})\b"
)
CONTACT_BARE = re.compile(rf"\b({_CONTACT_ALT})\b")

RESOLUTION_BARE = {
    "apology": "apology", "sorry": "apology", "apologise": "apology", "apologize": "apology",
    "refund": "refund", "money": "refund", "reimbursement": "refund",
    "call": "callback", "callback": "callback", "call back": "callback",
    "investigation": "investigation", "action": "investigation", "inquiry": "investigation", "enquiry": "investigation",
    "nothing": "record_only", "just record": "record_only", "just log": "record_only", "record it": "record_only",
    "no specific": "record_only", "just register": "record_only",
}


def _word_pattern(phrase: str) -> re.Pattern:
    return re.compile(r"(?<![a-z])" + re.escape(phrase.lower()) + r"(?![a-z])")


class Lexicon:
    def __init__(self, records: HospitalRecordsService, policy: ComplaintPolicy):
        self.records = records
        self.policy = policy
        self._dept_patterns = [
            (dept_id, _word_pattern(syn))
            for dept_id, d in records.departments.items()
            for syn in sorted(d["synonyms"], key=len, reverse=True)
        ]
        self._resolution_patterns = [
            (key, re.compile(r"\b" + re.escape(kw)))
            for key, r in policy.resolutions.items()
            for kw in r["keywords"]
        ]

    def find_department(self, text: str) -> Optional[str]:
        t = text.lower()
        # Accept the canonical id too (the LLM backend returns ids such as "general_medicine").
        if t.strip() in self.records.departments:
            return t.strip()
        best = None
        for dept_id, pat in self._dept_patterns:
            m = pat.search(t)
            if m and (best is None or m.start() < best[1]):
                best = (dept_id, m.start())
        return best[0] if best else None

    def find_resolution(self, text: str) -> Optional[str]:
        t = text.lower()
        for key, pat in self._resolution_patterns:
            if pat.search(t):
                return key
        return None

    def bare_resolution(self, text: str) -> Optional[str]:
        t = text.lower()
        for phrase, key in sorted(RESOLUTION_BARE.items(), key=lambda kv: len(kv[0]), reverse=True):
            if _word_pattern(phrase).search(t):
                return key
        return None

    @staticmethod
    def find_contact(text: str, bare_allowed: bool) -> Optional[str]:
        t = text.lower()
        m = CONTACT_IN_SENTENCE.search(t)
        if m:
            return CONTACT_WORDS[m.group(1)]
        if bare_allowed:
            m = CONTACT_BARE.search(t)
            if m:
                return CONTACT_WORDS[m.group(1)]
        return None
