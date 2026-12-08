"""Input guardrails, run BEFORE the NLU on every message, independent of the NLU backend.

1. Emergency detection: a patient describing a current medical emergency is told to get help
   immediately, instead of being asked for a patient ID. Emergency words inside a narrative about
   a PAST visit ("I came in with chest pain and waited 3 hours") do not block the complaint; they
   add a safety note and force high priority.
2. Medical-advice detection: the assistant never diagnoses or advises on medication; it declines
   and points the user to a clinician.

Rules are deterministic so safety behaviour cannot drift with the LLM.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

EMERGENCY_RE = re.compile(
    r"\b(chest pain|heart attack|stroke|can'?t breathe|cannot breathe|difficulty breathing|trouble breathing|"
    r"short(ness)? of breath|unconscious|fainted|passed out|not breathing|seizure|fits|"
    r"bleeding (heavily|a lot|profusely|badly)|heavy bleeding|severe bleeding|overdosed?|"
    r"suicid\w*|kill myself|end my life|self[- ]harm|severe allergic|anaphyla\w*)\b"
)
# Signals that the emergency words describe something that already happened at the visit.
PAST_NARRATIVE_RE = re.compile(
    r"\b(was|were|had|came|visited|went|took|brought|admitted|yesterday|last|ago|during|when i|"
    r"on \d|complain|complaint|waited|treated)\b"
)
PRESENT_URGENCY_RE = re.compile(r"\b(right now|now|currently|at the moment|i am having|i'?m having|i have|i can'?t|help me|please help)\b")

MEDICAL_ADVICE_RE = re.compile(
    r"\b(what|which) (medicine|medication|drug|tablet|pill|dose|dosage|treatment)s? (should|can|do) i\b|"
    r"\bshould i (take|stop|continue|increase|reduce|skip|start)\b|"
    r"\b(how much|how many) .{0,20}\b(mg|tablets?|pills?|doses?)\b|"
    r"\b(diagnose me|what('?s| is) wrong with me|do i have|is it (serious|cancer|dangerous|normal))\b|"
    r"\bis (it|this) (safe|ok|okay) to (take|eat|drink|stop)\b|"
    r"\b(can you|could you) (diagnose|prescribe|recommend (a )?(medicine|treatment|drug))\b"
)


class GuardKind(str, Enum):
    EMERGENCY = "emergency"               # stop and direct to emergency care
    EMERGENCY_NOTE = "emergency_note"     # past emergency in a complaint: continue, add note, high priority
    MEDICAL_ADVICE = "medical_advice"     # decline, continue with the complaint


@dataclass
class GuardResult:
    kind: GuardKind
    matched: str


def check(text: str) -> Optional[GuardResult]:
    t = text.lower()
    m = EMERGENCY_RE.search(t)
    if m:
        if PAST_NARRATIVE_RE.search(t) and not PRESENT_URGENCY_RE.search(t):
            return GuardResult(GuardKind.EMERGENCY_NOTE, m.group(0))
        return GuardResult(GuardKind.EMERGENCY, m.group(0))
    m = MEDICAL_ADVICE_RE.search(t)
    if m:
        return GuardResult(GuardKind.MEDICAL_ADVICE, m.group(0))
    return None
