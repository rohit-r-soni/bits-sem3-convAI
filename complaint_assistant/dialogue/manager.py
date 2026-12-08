"""Dialogue manager: the deterministic policy that owns state, validation and actions.

Per turn:  guardrails -> NLU -> route by intent/stage -> apply slots (with dependency invalidation)
           -> validate & resolve via mock services -> decide next action -> templated reply.

Design rules enforced here (not left to the LLM):
  * every value is validated against mock data or policy before it is used;
  * the write action (create ticket) only happens after an explicit "yes" on a full summary;
  * any change after the summary was shown requires a fresh confirmation;
  * replies only report results actually returned by a service call (success OR failure).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Optional

from .. import guardrails
from .. import responses as R
from ..guardrails import GuardKind
from ..models import Intent, NLUResult, Visit
from ..nlu.base import NLUBackend, NLUContext
from ..nlu.classifier import ComplaintClassifier
from ..responses import Responder, fmt_date
from ..services.errors import ServiceError
from ..services.policy import ComplaintPolicy, PolicyKnowledgeBase
from ..services.records import HospitalRecordsService
from ..services.tickets import TicketService
from .state import DialogueState, Stage

SLOT_LABELS = {
    "patient_id": "patient ID", "visit_date": "visit date", "department_hint": "department",
    "doctor_hint": "doctor", "complaint_text": "complaint description", "category_override": "category",
    "desired_resolution": "requested outcome", "contact_pref": "contact preference",
}


@dataclass
class TurnResult:
    reply: str
    stage: str
    nlu: Optional[NLUResult] = None
    guard: Optional[str] = None
    actions: list[dict] = field(default_factory=list)   # every service/tool call with its real result
    events: list[str] = field(default_factory=list)     # corrections, invalidations, decisions
    latency_ms: float = 0.0


class _Turn:
    """Accumulates the reply parts, tool calls and events of one turn."""

    def __init__(self) -> None:
        self.parts: list[str] = []
        self.actions: list[dict] = []
        self.events: list[str] = []
        self.asked = False  # a question has already been asked this turn

    def say(self, text: str, asks: bool = False) -> None:
        self.parts.append(text)
        self.asked = self.asked or asks

    def act(self, tool: str, args: dict, result) -> None:
        self.actions.append({"tool": tool, "args": args, "result": result})


class DialogueManager:
    def __init__(self, nlu: NLUBackend, records: HospitalRecordsService, tickets: TicketService,
                 policy: ComplaintPolicy, kb: PolicyKnowledgeBase, classifier: ComplaintClassifier,
                 today_fn: Callable[[], date]):
        self.nlu = nlu
        self.records = records
        self.tickets = tickets
        self.policy = policy
        self.kb = kb
        self.clf = classifier
        self.today = today_fn
        self.r = Responder(records, policy)

    # =================================================================== entry point
    def handle(self, st: DialogueState, text: str) -> TurnResult:
        t0 = time.perf_counter()
        st.turn += 1
        st.history.append({"role": "user", "text": text})
        tr = _Turn()
        nlu: Optional[NLUResult] = None

        guard = guardrails.check(text)
        if guard and guard.kind == GuardKind.EMERGENCY:
            tr.say(R.EMERGENCY)
            tr.events.append(f"guardrail: emergency keyword '{guard.matched}', no further processing")
        elif guard and guard.kind == GuardKind.MEDICAL_ADVICE:
            tr.say(R.MEDICAL_ADVICE)
            tr.events.append(f"guardrail: medical-advice request '{guard.matched}' declined")
            self._reprompt(st, tr)
        else:
            if guard and guard.kind == GuardKind.EMERGENCY_NOTE:
                st.frame.safety_flag = True
                st.frame.priority = "high" if st.frame.priority else None
                tr.events.append(f"guardrail: past emergency '{guard.matched}' -> safety flag, high priority")
            nlu = self.nlu.parse(text, self._context(st))
            self._route(st, nlu, tr)
            if guard and guard.kind == GuardKind.EMERGENCY_NOTE:
                tr.say(R.EMERGENCY_NOTE.format(kw=guard.matched))

        reply = "\n\n".join(p for p in tr.parts if p)
        st.last_bot_message = reply
        st.history.append({"role": "assistant", "text": reply})
        return TurnResult(reply=reply, stage=st.stage.value, nlu=nlu, guard=guard.kind.value if guard else None,
                          actions=tr.actions, events=tr.events,
                          latency_ms=round((time.perf_counter() - t0) * 1000, 2))

    def _context(self, st: DialogueState) -> NLUContext:
        options = [self.r.visit_line(v) for v in self._visits_by_id(st.visit_options)]
        return NLUContext(today=self.today(), expected_slot=st.expected_slot, stage=st.stage.value,
                          frame=st.frame_summary(), last_bot_message=st.last_bot_message, visit_options=options)

    # =================================================================== routing
    def _route(self, st: DialogueState, nlu: NLUResult, tr: _Turn) -> None:
        i, s = nlu.intent, nlu.slots

        if i == Intent.RESTART:
            st.reset_complaint(keep_patient=False)
            tr.events.append("state reset by user")
            tr.say(R.RESTARTED)
            return
        if i == Intent.GOODBYE:
            if st.stage != Stage.SUBMITTED and st.has_progress():
                tr.say("Just so you know, your complaint has NOT been submitted. Your details are kept for this "
                       "session if you want to finish it later.")
            tr.say(self.r.closing(st.submitted_ticket_id))
            return
        if i == Intent.GREET and not st.has_progress():
            tr.say(R.GREETING)
            return
        if i == Intent.HELP:
            tr.say(R.HELP)
            self._reprompt(st, tr)
            return
        if i == Intent.POLICY_QUESTION:
            self._answer_policy(st, nlu, tr)
            return
        if i == Intent.OUT_OF_SCOPE:
            tr.say(R.OUT_OF_SCOPE)
            self._reprompt(st, tr)
            return

        # ---- ticket status check (a side task: the complaint in progress is kept)
        in_status = st.stage == Stage.STATUS_LOOKUP
        if i == Intent.CHECK_STATUS or (in_status and (s.ticket_id or s.patient_id)):
            self._status(st, nlu, tr)
            return
        if in_status:  # user moved on: drop the status task, resume the complaint
            self._resume(st)

        # ---- after submission
        if st.stage == Stage.SUBMITTED:
            if i in (Intent.FILE_COMPLAINT, Intent.PROVIDE_INFO) and not nlu.is_correction:
                st.reset_complaint(keep_patient=True)
                tr.events.append("new complaint started after previous submission")
            elif nlu.is_correction or i == Intent.PROVIDE_INFO:
                tr.say(f"Ticket {st.submitted_ticket_id} has already been submitted, so I can't change it here. "
                       "If you'd like, describe the issue again and I'll start a new complaint.")
                return
            else:
                tr.say("Is there anything else I can help with? I can record another complaint or check a ticket's status.")
                return

        # ---- confirmation gate
        if st.stage == Stage.REVIEW:
            if i == Intent.CONFIRM:
                self._submit(st, tr)
                return
            if i == Intent.DENY and not s.filled():
                st.expected_slot = None
                tr.say("No problem, nothing has been submitted. What would you like to change?", asks=True)
                return

        # ---- picking one of several visits
        if st.stage == Stage.CHOOSING_VISIT:
            if not self._choose_visit(st, nlu, tr):
                return
            if not nlu.slots.filled():  # pure choice ("2", "yes, that one"): continue with the next question
                self._resolve(st, tr)
                self._next(st, tr)
                return

        if i == Intent.UNCLEAR:
            tr.say(R.UNCLEAR)
            self._reprompt(st, tr)
            return
        if i in (Intent.CONFIRM, Intent.DENY) and not s.filled():
            if not st.has_progress() and st.stage == Stage.COLLECTING:
                if i == Intent.CONFIRM:  # "yes" to "would you like to record a complaint?"
                    self._next(st, tr)
                else:
                    tr.say("No problem. I'm here if you want to record a complaint or check a ticket's status.")
                return
            self._reprompt(st, tr)
            return

        # ---- FILE_COMPLAINT / PROVIDE_INFO (or GREET with details): slot filling
        was_review = st.stage == Stage.REVIEW
        changed = self._apply(st, nlu, tr)
        if nlu.is_correction and not changed and not tr.parts:
            tr.say("Sure. What would you like to change?", asks=True)
            return
        self._resolve(st, tr)
        self._next(st, tr, was_review=was_review and bool(changed))

    # =================================================================== slot filling
    def _apply(self, st: DialogueState, nlu: NLUResult, tr: _Turn) -> list[str]:
        f, s = st.frame, nlu.slots
        changed: list[str] = []
        visit_locked = f.visit_id is not None and not nlu.is_correction

        if nlu.unparsed_date:
            tr.say(f"I couldn't read '{nlu.unparsed_date}' as a valid date. Could you give it like '3 Dec' or '03/12/2026'?",
                   asks=True)
            st.expected_slot = "visit_date"

        updates = {
            "patient_id": s.patient_id,
            "visit_date": s.visit_date,
            # once a visit is matched, a department/doctor mentioned in passing is not a correction
            "department_hint": None if visit_locked else s.department,
            "doctor_hint": None if visit_locked else s.doctor_name,
            "category_override": s.category,
            "desired_resolution": s.desired_resolution,
            "contact_pref": s.contact_pref,
        }
        if s.complaint_text:
            old = f.complaint_text
            if old and not nlu.is_correction and s.complaint_text.lower() not in old.lower():
                updates["complaint_text"] = f"{old} {s.complaint_text}"   # additional detail
            else:
                updates["complaint_text"] = s.complaint_text

        for slot, value in updates.items():
            change = st.set_slot(slot, value)
            if not change:
                continue
            changed.append(slot)
            if change.is_correction and slot != "complaint_text":
                old_v = fmt_date(change.old) if slot == "visit_date" else change.old
                new_v = fmt_date(change.new) if slot == "visit_date" else change.new
                tr.say(f"Updated {SLOT_LABELS[slot]}: {old_v} -> {new_v}.")
                tr.events.append(f"correction: {slot} {change.old} -> {change.new}; re-checking dependents")
            elif slot == "complaint_text" and change.old:
                tr.events.append("complaint text extended; re-classifying")
        return changed

    # =================================================================== validation & lookups
    def _resolve(self, st: DialogueState, tr: _Turn) -> None:
        f, today = st.frame, self.today()

        # 1. patient must exist
        if f.patient_id and not f.patient_name:
            try:
                patient = self.records.get_patient(f.patient_id)
            except ServiceError as e:
                tr.act("records.get_patient", {"patient_id": f.patient_id}, {"error": e.message})
                tr.say("I couldn't reach the hospital records system just now, so I can't verify your details yet. "
                       "Please try again in a moment.", asks=True)
                return
            tr.act("records.get_patient", {"patient_id": f.patient_id}, {"found": bool(patient)})
            if not patient:
                tr.say(f"I couldn't find any patient with ID {f.patient_id}. Please check the ID on your OPD card or receipt.",
                       asks=True)
                st.clear_slot("patient_id")
                st.expected_slot = "patient_id"
            else:
                f.patient_name = patient.name

        # 2. date must be in the past and inside the complaint window (policy POL-3)
        if f.visit_date:
            if f.visit_date > today:
                tr.say(f"{fmt_date(f.visit_date)} is in the future. Complaints can only be raised about past visits. "
                       "What was the date of your visit?", asks=True)
                st.clear_slot("visit_date")
                st.expected_slot = "visit_date"
            elif (today - f.visit_date).days > self.policy.window_days:
                tr.say(f"{fmt_date(f.visit_date)} is more than {self.policy.window_days} days ago. Under the complaint policy "
                       "[POL-3], older visits must be raised with the Patient Relations office directly. "
                       "Was there a more recent visit you want to complain about?", asks=True)
                st.clear_slot("visit_date")
                st.expected_slot = "visit_date"

        # 3. look up the visit
        if f.patient_name and f.visit_date and not f.visit_id:
            self._lookup_visit(st, tr)

        # 4. classify the complaint
        if f.complaint_text and not f.category:
            c = self.clf.classify(f.complaint_text)
            f.category = f.category_override or c.category
            f.secondary_categories = [x for x in ([c.category] + c.secondary) if x != f.category]
            f.priority = "high" if f.safety_flag else self.clf.priority_for(f.complaint_text, f.category, f.secondary_categories)
            tr.act("classifier.classify", {"text": f.complaint_text},
                   {"category": f.category, "secondary": f.secondary_categories, "priority": f.priority, "matched": c.matched})
            tr.say(f"I've noted your complaint and classified it as '{self.policy.category_label(f.category)}' "
                   f"({f.priority} priority).")
        elif f.safety_flag and f.priority and f.priority != "high":
            f.priority = "high"

    def _lookup_visit(self, st: DialogueState, tr: _Turn) -> None:
        f = st.frame
        args = {"patient_id": f.patient_id, "visit_date": f.visit_date.isoformat(),
                "department": f.department_hint, "doctor_name": f.doctor_hint}
        try:
            visits = self.records.find_visits(f.patient_id, f.visit_date, f.department_hint, f.doctor_hint)
        except ServiceError as e:
            tr.act("records.find_visits", args, {"error": e.message})
            tr.say("I couldn't reach the hospital records system to look up your visit. Please try again in a moment.",
                   asks=True)
            return
        tr.act("records.find_visits", args, {"visit_ids": [v.id for v in visits]})

        if len(visits) == 1:
            self._select_visit(st, visits[0], tr)
            return
        if len(visits) > 1:
            self._offer_visits(st, visits, tr, f"You had {len(visits)} visits on {fmt_date(f.visit_date)}:")
            return

        # No exact match: explain why, using what the records actually say.
        same_day = self.records.find_visits(f.patient_id, f.visit_date)
        if same_day and (f.department_hint or f.doctor_hint):
            wanted = " / ".join(x for x in [self.records.department_name(f.department_hint) if f.department_hint else None,
                                            f"Dr. {f.doctor_hint}" if f.doctor_hint else None] if x)
            tr.events.append(f"no visit matches {wanted} on {f.visit_date}; offering visits from that date")
            intro = (f"I couldn't find a visit with {wanted} on {fmt_date(f.visit_date)}. "
                     f"Our records show this on that date:")
            if len(same_day) == 1:
                st.stage, st.visit_options, st.expected_slot = Stage.CHOOSING_VISIT, [same_day[0].id], "visit_choice"
                tr.say(f"{intro}\n  - {self.r.visit_line(same_day[0])}\nIs this the visit you mean? "
                       "(reply 'yes', or correct the date or doctor)", asks=True)
            else:
                self._offer_visits(st, same_day, tr, intro)
            return

        recent = self.records.recent_visits(f.patient_id)
        msg = f"I couldn't find any visit for {f.patient_id} on {fmt_date(f.visit_date)}."
        if recent:
            msg += " Your most recent visits are:\n" + "\n".join(f"  - {self.r.visit_line(v)}" for v in recent)
        tr.say(msg + "\nWhich date was your visit?", asks=True)
        st.clear_slot("visit_date")
        st.expected_slot = "visit_date"

    def _offer_visits(self, st: DialogueState, visits: list[Visit], tr: _Turn, intro: str) -> None:
        st.stage = Stage.CHOOSING_VISIT
        st.visit_options = [v.id for v in visits]
        st.expected_slot = "visit_choice"
        tr.events.append(f"ambiguous visit reference: {st.visit_options}")
        tr.say(self.r.visit_choices(visits, intro), asks=True)

    def _select_visit(self, st: DialogueState, v: Visit, tr: _Turn) -> None:
        f = st.frame
        f.visit_id, f.visit_department, f.visit_doctor_id = v.id, v.department, v.doctor_id
        f.visit_date = v.date
        # Hints the user gave stay (they are re-checked if the date changes later); hints that
        # contradict the record the user just picked are dropped (direct assignment: no invalidation).
        if f.department_hint and f.department_hint != v.department:
            f.department_hint = None
        note = None
        if f.doctor_hint and not self.records.doctor_matches(v.doctor_id, f.doctor_hint):
            dropped = f.doctor_hint
            f.doctor_hint = None
            tr.events.append(f"doctor hint '{dropped}' dropped: chosen visit is with {self.records.doctor_name(v.doctor_id)}")
            if f.complaint_text and dropped.lower() in f.complaint_text.lower():
                note = f"Note: your description still mentions Dr. {dropped}. Tell me if you'd like to update it."
        st.visit_options = []
        if st.stage == Stage.CHOOSING_VISIT:
            st.stage = Stage.COLLECTING
        tr.say(f"Thanks{', ' + f.patient_name.split()[0] if f.patient_name else ''}. I found your visit: {self.r.visit_line(v)}.")
        if note:
            tr.say(note)

    def _choose_visit(self, st: DialogueState, nlu: NLUResult, tr: _Turn) -> bool:
        """Resolve the user's pick. Returns True if normal processing should continue."""
        options = self._visits_by_id(st.visit_options)
        s, choice = nlu.slots, None
        if s.department or s.doctor_name:  # "the cardiology one", "the one with Dr Menon"
            narrowed = [v for v in options
                        if (not s.department or v.department == s.department)
                        and (not s.doctor_name or self.records.doctor_matches(v.doctor_id, s.doctor_name))]
            if len(narrowed) == 1:
                choice = narrowed[0]
        if choice is None and s.visit_choice and s.visit_choice.isdigit() and 1 <= int(s.visit_choice) <= len(options):
            choice = options[int(s.visit_choice) - 1]
        elif choice is None and s.visit_choice and s.visit_choice.upper() in st.visit_options:
            choice = options[st.visit_options.index(s.visit_choice.upper())]
        elif choice is None and nlu.intent == Intent.CONFIRM and len(options) == 1:
            choice = options[0]

        if choice:
            tr.events.append(f"visit chosen: {choice.id}")
            self._select_visit(st, choice, tr)
            nlu.slots.department = nlu.slots.doctor_name = nlu.slots.visit_choice = None
            return True
        if nlu.intent == Intent.DENY or s.visit_date or s.patient_id:
            st.stage, st.visit_options = Stage.COLLECTING, []
            if not (s.visit_date or s.patient_id):
                st.clear_slot("visit_date")
                st.expected_slot = "visit_date"
                tr.say("OK. " + self.r.ask("visit_date"), asks=True)
                return False
            return True
        tr.say(f"Please reply with the number of the visit (1 to {len(options)}), or give a different date.", asks=True)
        return False

    def _visits_by_id(self, ids: list[str]) -> list[Visit]:
        index = {v.id: v for v in self.records.visits}
        return [index[i] for i in ids if i in index]

    # =================================================================== next action
    def _next(self, st: DialogueState, tr: _Turn, was_review: bool = False) -> None:
        if st.stage == Stage.CHOOSING_VISIT or tr.asked:
            if st.stage == Stage.REVIEW:
                st.stage = Stage.COLLECTING
            return
        missing = st.missing_slots()
        if missing:
            slot = missing[0]
            if slot == "visit_id":  # lookup failed for a service reason; the message was already given
                return
            st.stage, st.expected_slot = Stage.COLLECTING, slot
            tr.say(self.r.ask(slot), asks=True)
            return
        st.stage, st.expected_slot = Stage.REVIEW, "confirm"
        if was_review:
            tr.events.append("details changed after summary: fresh confirmation required")
        tr.say(self.r.summary(st.frame), asks=True)

    def _reprompt(self, st: DialogueState, tr: _Turn) -> None:
        if st.stage == Stage.REVIEW:
            tr.say("Shall I submit the complaint summarised above? Reply 'yes' to submit, or tell me what to change.", asks=True)
        elif st.stage == Stage.CHOOSING_VISIT:
            tr.say(f"Which visit is the complaint about? Reply with a number from 1 to {len(st.visit_options)}.", asks=True)
        elif st.stage == Stage.SUBMITTED:
            tr.say("Is there anything else I can help with?", asks=True)
        elif st.stage == Stage.STATUS_LOOKUP and st.expected_slot:
            tr.say(self.r.ask(st.expected_slot), asks=True)
        elif st.has_progress() and st.expected_slot in R.QUESTIONS:
            tr.say(self.r.ask(st.expected_slot), asks=True)
        elif st.has_progress() and [m for m in st.missing_slots() if m != "visit_id"]:
            slot = [m for m in st.missing_slots() if m != "visit_id"][0]
            st.expected_slot = slot
            tr.say(self.r.ask(slot), asks=True)
        else:
            tr.say("Would you like to record a complaint about a hospital visit?", asks=True)

    # =================================================================== write action
    def _submit(self, st: DialogueState, tr: _Turn) -> None:
        f = st.frame
        if st.submitted_ticket_id:  # idempotency: a second "yes" must not create a duplicate ticket
            tr.say(f"This complaint is already registered as {st.submitted_ticket_id}.")
            return
        if st.missing_slots():
            st.stage = Stage.COLLECTING
            self._next(st, tr)
            return
        fields = {
            "patient_id": f.patient_id, "visit_id": f.visit_id, "visit_date": f.visit_date,
            "department": f.visit_department, "department_name": self.records.department_name(f.visit_department),
            "doctor_id": f.visit_doctor_id, "doctor_name": self.records.doctor_name(f.visit_doctor_id),
            "complaint_text": f.complaint_text, "category": f.category,
            "category_label": self.policy.category_label(f.category),
            "secondary_categories": f.secondary_categories, "priority": f.priority,
            "assigned_team": self.policy.team_for(f.category),
            "desired_resolution": f.desired_resolution, "contact_pref": f.contact_pref,
        }
        try:
            ticket = self.tickets.create_ticket(fields, self.today(), self.policy.sla_days[f.priority])
        except ServiceError as e:
            tr.act("tickets.create_ticket", {"patient_id": f.patient_id, "visit_id": f.visit_id}, {"error": e.message})
            tr.events.append("ticket creation failed; state kept for retry")
            tr.say("I'm sorry, the complaint system is not responding right now, so your complaint has NOT been "
                   "submitted yet. Your details are saved. Reply 'yes' to try again in a moment.", asks=True)
            return
        tr.act("tickets.create_ticket", {"patient_id": f.patient_id, "visit_id": f.visit_id},
               {"ticket_id": ticket.ticket_id, "status": ticket.status})
        st.stage, st.expected_slot, st.submitted_ticket_id = Stage.SUBMITTED, None, ticket.ticket_id
        tr.say(self.r.ticket_created(ticket))

    # =================================================================== side tasks
    def _answer_policy(self, st: DialogueState, nlu: NLUResult, tr: _Turn) -> None:
        question = st.history[-1]["text"]
        hits = self.kb.search(question)
        tr.act("policy_kb.search", {"query": question}, {"hits": [h.id for h in hits]})
        if hits:
            tr.say(self.r.policy_answer(hits[0]))
        else:
            tr.say("I couldn't find that in the complaint policy, so I'd rather not guess. "
                   "The Patient Relations office can answer it directly.")
        if st.has_progress() or st.stage != Stage.COLLECTING:
            self._reprompt(st, tr)

    def _resume(self, st: DialogueState) -> None:
        st.stage = st.resume_stage or Stage.COLLECTING
        st.expected_slot = st.resume_expected
        st.resume_stage = st.resume_expected = None
        st.pending_ticket_id = None

    def _status(self, st: DialogueState, nlu: NLUResult, tr: _Turn) -> None:
        if st.stage != Stage.STATUS_LOOKUP:
            st.resume_stage, st.resume_expected = st.stage, st.expected_slot
        tid = nlu.slots.ticket_id or st.pending_ticket_id
        pid = nlu.slots.patient_id or (st.frame.patient_id if st.frame.patient_name else None)
        if not tid:
            st.stage, st.expected_slot = Stage.STATUS_LOOKUP, "ticket_id"
            tr.say(self.r.ask("ticket_id"), asks=True)
            return
        if not pid:
            st.stage, st.expected_slot, st.pending_ticket_id = Stage.STATUS_LOOKUP, "patient_id", tid
            tr.say(f"For privacy, please confirm the patient ID linked to {tid}.", asks=True)
            return
        try:
            ticket = self.tickets.get_ticket(tid)
        except ServiceError as e:
            tr.act("tickets.get_ticket", {"ticket_id": tid}, {"error": e.message})
            tr.say("I couldn't reach the complaint system to check that ticket. Please try again shortly.")
            self._resume(st)
            return
        found = ticket is not None and ticket.patient_id == pid
        tr.act("tickets.get_ticket", {"ticket_id": tid, "patient_id": pid}, {"found": found})
        if found:
            tr.say(self.r.ticket_status(ticket))
        else:  # same message whether the ticket is missing or belongs to someone else (no data leak)
            tr.say(f"I couldn't find a complaint {tid} linked to patient ID {pid}. Please check the ticket ID.")
        self._resume(st)
        if st.has_progress() and st.stage != Stage.SUBMITTED:
            self._reprompt(st, tr)
