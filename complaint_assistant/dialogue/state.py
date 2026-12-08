"""Dialogue state: the complaint frame (slots), the dialogue stage and the slot-dependency graph.

Corrections work through the dependency graph: when a slot changes, every slot derived from it
is cleared, and the manager re-derives and re-validates them on the same turn. For example a new
visit date clears the matched visit (and with it the department/doctor taken from the record),
which forces a fresh lookup and a fresh doctor check.
"""
from __future__ import annotations

import uuid
from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class Stage(str, Enum):
    COLLECTING = "collecting"            # gathering / validating details
    CHOOSING_VISIT = "choosing_visit"    # several visits matched; user must pick one
    REVIEW = "review"                    # summary shown, waiting for explicit confirmation
    SUBMITTED = "submitted"              # ticket created
    STATUS_LOOKUP = "status_lookup"      # collecting a ticket id / patient id for a status check


class ComplaintFrame(BaseModel):
    # Values provided by the user
    patient_id: Optional[str] = None
    visit_date: Optional[date] = None
    department_hint: Optional[str] = None
    doctor_hint: Optional[str] = None
    complaint_text: Optional[str] = None
    category_override: Optional[str] = None
    desired_resolution: Optional[str] = None
    contact_pref: Optional[str] = None
    # Values derived from services / classifier (never typed by the user directly)
    patient_name: Optional[str] = None
    visit_id: Optional[str] = None
    visit_department: Optional[str] = None
    visit_doctor_id: Optional[str] = None
    category: Optional[str] = None
    secondary_categories: list[str] = Field(default_factory=list)
    priority: Optional[str] = None
    safety_flag: bool = False  # set when a past emergency is described: forces high priority


# slot -> slots that must be cleared (and re-derived) when it changes
DEPENDENCIES: dict[str, list[str]] = {
    "patient_id": ["patient_name", "visit_id"],
    "visit_date": ["visit_id"],
    "department_hint": ["visit_id"],
    "doctor_hint": ["visit_id"],
    "visit_id": ["visit_department", "visit_doctor_id"],
    "complaint_text": ["category", "secondary_categories", "priority"],
    "category_override": ["category", "secondary_categories", "priority"],
}

USER_SLOTS = ["patient_id", "visit_date", "department_hint", "doctor_hint", "complaint_text",
              "category_override", "desired_resolution", "contact_pref"]

# Order in which missing information is requested.
REQUIRED_ORDER = ["patient_id", "visit_date", "visit_id", "complaint_text", "desired_resolution", "contact_pref"]


def dependents_of(slot: str) -> list[str]:
    """All slots transitively derived from `slot`."""
    out, stack = [], list(DEPENDENCIES.get(slot, []))
    while stack:
        s = stack.pop()
        if s not in out:
            out.append(s)
            stack.extend(DEPENDENCIES.get(s, []))
    return out


class SlotChange(BaseModel):
    slot: str
    old: Any = None
    new: Any = None

    @property
    def is_correction(self) -> bool:
        return self.old is not None and self.old != self.new


class DialogueState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    stage: Stage = Stage.COLLECTING
    frame: ComplaintFrame = Field(default_factory=ComplaintFrame)
    expected_slot: Optional[str] = None
    visit_options: list[str] = Field(default_factory=list)   # visit ids offered while CHOOSING_VISIT
    pending_ticket_id: Optional[str] = None                   # status check waiting for verification
    submitted_ticket_id: Optional[str] = None
    resume_stage: Optional[Stage] = None                      # where to return after a status check
    resume_expected: Optional[str] = None
    turn: int = 0
    last_bot_message: str = ""
    history: list[dict] = Field(default_factory=list)        # [{"role": "user"/"assistant", "text": ...}]

    # ------------------------------------------------------------------ updates
    def set_slot(self, slot: str, value: Any) -> Optional[SlotChange]:
        """Set a user slot; if the value changed, clear everything that depended on it."""
        old = getattr(self.frame, slot)
        if value is None or value == old:
            return None
        setattr(self.frame, slot, value)
        self._clear_dependents(slot)
        return SlotChange(slot=slot, old=old, new=value)

    def clear_slot(self, slot: str) -> None:
        setattr(self.frame, slot, None)
        self._clear_dependents(slot)

    def _clear_dependents(self, slot: str) -> None:
        for dep in dependents_of(slot):
            setattr(self.frame, dep, [] if dep == "secondary_categories" else None)

    def missing_slots(self) -> list[str]:
        return [s for s in REQUIRED_ORDER if getattr(self.frame, s) is None]

    def has_progress(self) -> bool:
        return any(getattr(self.frame, s) is not None for s in USER_SLOTS)

    def reset_complaint(self, keep_patient: bool = True) -> None:
        pid, name = self.frame.patient_id, self.frame.patient_name
        self.frame = ComplaintFrame()
        if keep_patient:
            self.frame.patient_id, self.frame.patient_name = pid, name
        self.stage = Stage.COLLECTING
        self.expected_slot = None
        self.visit_options = []
        self.submitted_ticket_id = None
        self.pending_ticket_id = None

    def frame_summary(self) -> dict:
        return {k: (v.isoformat() if isinstance(v, date) else v)
                for k, v in self.frame.model_dump().items() if v not in (None, [], False)}
