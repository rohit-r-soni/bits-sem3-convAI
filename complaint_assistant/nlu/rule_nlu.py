"""Deterministic rule-based NLU (regex + lexicons + policy classifier).

It is the default backend: it runs offline, costs nothing, and gives repeatable results for the
test suite. It extracts every slot it can find in a message, so one message can fill several
slots at once ("P1001, cardiology on 3 Dec, Dr Rao was rude, I want an apology").
"""
from __future__ import annotations

import re
from typing import Optional

from ..models import ExtractedSlots, Intent, NLUResult
from ..services.policy import PolicyKnowledgeBase
from ..services.records import HospitalRecordsService
from .base import NLUContext
from .classifier import ComplaintClassifier
from .dates import find_date
from .lexicon import Lexicon

TICKET_RE = re.compile(r"\bcmp-?\s?(\d{8})-?(\d{4})\b", re.I)
PATIENT_RE = re.compile(r"\bp\s?-?\s?(\d{4})\b", re.I)
BARE_PATIENT_RE = re.compile(r"^\D*(\d{4})\D*$")
VISIT_RE = re.compile(r"\bv\s?-?(\d{4})\b", re.I)
DOCTOR_RE = re.compile(r"\b(?:dr\.?|doctor)\s+([a-z]+)(?:\s+([a-z]+))?", re.I)
DOCTOR_STOP = {"was", "is", "had", "did", "said", "told", "kept", "and", "but", "who", "at", "in", "on", "the",
               "didn", "didnt", "never", "not", "gave", "made", "were", "has", "have", "very", "himself", "herself"}

RESTART_RE = re.compile(r"\b(start over|start again|restart|reset|new complaint|cancel (this|the|my) complaint|forget (it|this))\b")
STATUS_RE = re.compile(r"\b(status|track|update on|progress|what happened to|follow up on)\b.*\b(complaint|ticket)\b|\b(complaint|ticket)\b.*\b(status)\b")
CONFIRM_RE = re.compile(r"^(yes|yeah|yep|yup|y|sure|ok|okay|confirm(ed)?|correct|right|go ahead|please do|submit( it)?|do it|"
                        r"that'?s (right|correct|fine|it)|looks good|sounds good|perfect|that one|this one)\b")
DENY_RE = re.compile(r"^(no|nope|nah|n|not yet|wait|hold on|don'?t|incorrect|wrong)\b")
GOODBYE_RE = re.compile(r"^(bye|goodbye|good bye|thanks|thank you|thx|that'?s all|nothing else|no thanks|no thank you|see you)\b")
GREET_RE = re.compile(r"^(hi|hello|hey|hiya|good (morning|afternoon|evening)|namaste)\b")
HELP_RE = re.compile(r"\b(help|what can you do|how does this work|what do you do)\b")
COMPLAIN_RE = re.compile(r"\b(complain|complaint|grievance|feedback|report (a|an) (issue|problem)|not happy|unhappy|"
                         r"disappointed|raise (a|an) (issue|ticket|complaint)|bad experience)\b")
CORRECTION_RE = re.compile(r"\b(actually|instead|i meant|sorry,? (it|i)|correction|change (it|that|the|my)|not the|rather|"
                           r"wrong (date|id|doctor|department)|update (the|my)|make it|my mistake|i was wrong)\b")
QUESTION_RE = re.compile(r"(\?\s*$)|^(how|what|when|can|could|will|would|is|are|who|do|does|why|where)\b")
OUT_OF_SCOPE_RE = re.compile(
    r"\b(weather|joke|cricket|movie|news|recipe|stock price|share price|bitcoin|song|"
    r"(book|schedule|make|fix) (an? |my )?(new )?appointment|lab report|test results?|visiting hours|"
    r"doctor'?s (phone|number)|insurance claim|parking)\b"
)
GENERIC_NEGATIVE = re.compile(r"\b(not happy|unhappy|terrible|horrible|awful|worst|poor|bad|nobody|no one|refused|lost|"
                              r"never|didn'?t|did not|wasn'?t|was not|couldn'?t|could not|without)\b")
WANT_RE = re.compile(r"\b(want|would like|i'?d like|expect|need|looking for|request|prefer|contact me|reach me)\b")
# Checked in order: ordinal words before bare numbers so "the second one" -> "2", not "1".
ORDINALS = {"first": "1", "1st": "1", "second": "2", "2nd": "2", "third": "3", "3rd": "3",
            "latest": "1", "1": "1", "2": "2", "3": "3", "one": "1", "two": "2", "three": "3"}
CATEGORY_WORDS = {
    "billing": "billing", "bill": "billing", "hygiene": "hygiene", "cleanliness": "hygiene",
    "staff behaviour": "staff_behaviour", "staff behavior": "staff_behaviour", "behaviour": "staff_behaviour",
    "behavior": "staff_behaviour", "waiting": "wait_time", "wait time": "wait_time", "delay": "wait_time",
    "care quality": "care_quality", "clinical care": "care_quality", "quality of care": "care_quality",
    "appointment": "appointment", "scheduling": "appointment", "pharmacy": "pharmacy", "other": "other",
}
_CAT_ALT = "|".join(sorted(map(re.escape, CATEGORY_WORDS), key=len, reverse=True))
CATEGORY_EXPLICIT_RE = re.compile(rf"\b(category|classify|classified|categori[sz]e|file it|mark it|put it|treat it)\b.*?\b({_CAT_ALT})\b")
SENTENCE_SPLIT = re.compile(r"(?<![Dd]r\.)(?<=[.!?;])\s+|\s+(?:but|also|and also)\s+(?=[a-z])", re.I)


class RuleBasedNLU:
    name = "rule"

    def __init__(self, records: HospitalRecordsService, lexicon: Lexicon,
                 classifier: ComplaintClassifier, kb: PolicyKnowledgeBase):
        self.records = records
        self.lex = lexicon
        self.clf = classifier
        self.kb = kb

    # ------------------------------------------------------------------ public
    def parse(self, text: str, ctx: NLUContext) -> NLUResult:
        raw = " ".join(text.replace("’", "'").split())
        t = raw.lower()
        if not re.search(r"[a-z0-9]", t):
            return NLUResult(intent=Intent.UNCLEAR, source=self.name)

        slots, unparsed_date = self.extract_slots(raw, ctx)
        intent = self._intent(t, slots, ctx)
        if intent == Intent.UNCLEAR and unparsed_date:  # "31/02": a date answer, just an invalid one
            intent = Intent.PROVIDE_INFO
        is_correction = bool(CORRECTION_RE.search(t)) or (bool(DENY_RE.search(t)) and bool(slots.filled()))
        return NLUResult(intent=intent, slots=slots, is_correction=is_correction,
                         unparsed_date=unparsed_date, source=self.name)

    # ------------------------------------------------------------------ slots
    def extract_slots(self, raw: str, ctx: NLUContext) -> tuple[ExtractedSlots, Optional[str]]:
        t = raw.lower()
        s = ExtractedSlots()
        expected = ctx.expected_slot

        m = TICKET_RE.search(t)
        if m:
            s.ticket_id = f"CMP-{m.group(1)}-{m.group(2)}"
            t = TICKET_RE.sub(" ", t)

        m = PATIENT_RE.search(t)
        if m:
            s.patient_id = f"P{m.group(1)}"
        elif expected == "patient_id":
            m = BARE_PATIENT_RE.match(t)
            if m:
                s.patient_id = f"P{m.group(1)}"

        m = VISIT_RE.search(t)
        if m:
            s.visit_choice = f"V{m.group(1)}"

        scrubbed = PATIENT_RE.sub(" ", VISIT_RE.sub(" ", t))
        s.visit_date, raw_date = find_date(scrubbed, ctx.today)
        unparsed = raw_date if (raw_date and s.visit_date is None) else None

        s.department = self.lex.find_department(t)
        s.doctor_name = self._doctor(raw)

        s.desired_resolution = self.lex.find_resolution(t)
        if not s.desired_resolution and expected == "desired_resolution":
            s.desired_resolution = self.lex.bare_resolution(t)

        s.contact_pref = self.lex.find_contact(
            t, bare_allowed=(expected == "contact_pref" or bool(re.search(r"\b(contact|reach me|channel)\b", t))))

        m = CATEGORY_EXPLICIT_RE.search(t)
        if m:
            s.category = CATEGORY_WORDS[m.group(2)]

        if expected == "visit_choice" and not s.visit_choice:
            words_only = {"one", "two", "three"}
            for word, num in ORDINALS.items():
                if word in words_only and (s.department or s.doctor_name):  # "the cardiology one"
                    continue
                if re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", t):
                    s.visit_choice = num
                    break

        s.complaint_text = self._complaint_text(raw, s, ctx)
        return s, unparsed

    def _doctor(self, raw: str) -> Optional[str]:
        for m in DOCTOR_RE.finditer(raw):
            first, second = m.group(1), m.group(2)
            if first.lower() in DOCTOR_STOP:
                continue
            if second and second.lower() not in DOCTOR_STOP and self.records.find_doctors(f"{first} {second}"):
                return f"{first} {second}".title()
            return first.title()
        return None

    def _complaint_text(self, raw: str, s: ExtractedSlots, ctx: NLUContext) -> Optional[str]:
        """Keep the sentences that describe a problem; drop sentences that only carry IDs or requests."""
        kept = []
        for sentence in (p.strip() for p in SENTENCE_SPLIT.split(raw) if p and p.strip()):
            low = sentence.lower()
            asks_outcome = self.lex.find_resolution(low) or self.lex.find_contact(low, True)
            is_request = asks_outcome and (WANT_RE.search(low) or ctx.expected_slot in ("desired_resolution", "contact_pref")
                                           or len(low.split()) <= 4)
            if is_request:
                continue
            if self.clf.has_complaint_signal(low) or GENERIC_NEGATIVE.search(low):
                cleaned = TICKET_RE.sub("", PATIENT_RE.sub("", sentence))
                cleaned = re.sub(r"^(hi|hello|hey)\b[,!.]?\s*", "", cleaned.strip(" ,:;-"), flags=re.I)
                cleaned = re.sub(r"^(my )?patient id is\s*[,.]?\s*", "", cleaned, flags=re.I).strip(" ,:;-")
                cleaned = re.sub(r"^(please )?(change|update|correct) (the |my )?(complaint|description)( text)? (to|as)\s*:?\s*", "",
                                 cleaned, flags=re.I).strip(" ,:;-")
                if cleaned:
                    kept.append(cleaned[0].upper() + cleaned[1:])
        if kept:
            return " ".join(kept)
        # The bot just asked "what happened?" - treat a free-text answer as the description.
        if ctx.expected_slot == "complaint_text" and len(raw.split()) >= 3:
            other = s.model_copy(update={"complaint_text": None, "department": None}).filled()
            if not other:
                return raw
        return None

    # ------------------------------------------------------------------ intent
    def _intent(self, t: str, s: ExtractedSlots, ctx: NLUContext) -> Intent:
        filled = s.filled()
        if RESTART_RE.search(t):
            return Intent.RESTART
        if s.ticket_id or STATUS_RE.search(t):
            return Intent.CHECK_STATUS
        substantive = set(self.clf.match(t)) - {"appointment"}  # "book an appointment" is not a complaint signal
        if OUT_OF_SCOPE_RE.search(t) and not substantive and not GENERIC_NEGATIVE.search(t) and not COMPLAIN_RE.search(t):
            s.complaint_text = None  # "book an appointment" is a request, not a complaint about one
            return Intent.OUT_OF_SCOPE
        if not s.complaint_text and QUESTION_RE.search(t) and self.kb.search(t):
            return Intent.POLICY_QUESTION
        if not filled and GOODBYE_RE.search(t):
            return Intent.GOODBYE
        if CONFIRM_RE.search(t) and not (filled.keys() - {"visit_choice"}):
            return Intent.CONFIRM
        if DENY_RE.search(t) and not filled:
            return Intent.DENY
        if s.complaint_text or (COMPLAIN_RE.search(t) and not filled):
            return Intent.FILE_COMPLAINT
        if filled:
            return Intent.PROVIDE_INFO
        if GREET_RE.search(t):
            return Intent.GREET
        if HELP_RE.search(t):
            return Intent.HELP
        if COMPLAIN_RE.search(t):
            return Intent.FILE_COMPLAINT
        return Intent.UNCLEAR
