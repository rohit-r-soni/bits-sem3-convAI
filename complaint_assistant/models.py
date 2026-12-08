"""Shared data contracts between modules (NLU -> Dialogue Manager -> Services).

Keeping these in one place is what lets the four modules be developed independently.
"""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- NLU output
class Intent(str, Enum):
    FILE_COMPLAINT = "file_complaint"     # user wants to raise / describe a complaint
    PROVIDE_INFO = "provide_info"         # user supplies or corrects details
    CONFIRM = "confirm"                   # yes / go ahead
    DENY = "deny"                         # no / not yet
    CHECK_STATUS = "check_status"         # status of an existing ticket
    POLICY_QUESTION = "policy_question"   # question about the complaint process
    RESTART = "restart"                   # start over / cancel
    GREET = "greet"
    HELP = "help"
    GOODBYE = "goodbye"
    OUT_OF_SCOPE = "out_of_scope"
    UNCLEAR = "unclear"


class ExtractedSlots(BaseModel):
    """Values found in ONE user message. None = not mentioned in this message."""

    patient_id: Optional[str] = None
    visit_date: Optional[date] = None
    department: Optional[str] = None          # canonical department id, e.g. "cardiology"
    doctor_name: Optional[str] = None         # surname or full name as typed, e.g. "Rao"
    visit_choice: Optional[str] = None        # disambiguation answer: visit id or ordinal "1", "2"
    complaint_text: Optional[str] = None      # the user's own words describing the problem
    category: Optional[str] = None            # only when the user explicitly names a category
    desired_resolution: Optional[str] = None  # apology | refund | callback | investigation
    contact_pref: Optional[str] = None        # phone | email | sms
    ticket_id: Optional[str] = None

    def filled(self) -> dict:
        return {k: v for k, v in self.model_dump().items() if v is not None}


class NLUResult(BaseModel):
    intent: Intent
    slots: ExtractedSlots = Field(default_factory=ExtractedSlots)
    is_correction: bool = False
    unparsed_date: Optional[str] = None  # a date-like phrase we could not turn into a valid date
    source: str = "rule"                 # which backend produced this result


# --------------------------------------------------------------------------- Domain records
class Patient(BaseModel):
    id: str
    name: str
    phone: str
    email: str


class Doctor(BaseModel):
    id: str
    name: str
    department: str


class Visit(BaseModel):
    id: str
    patient_id: str
    date: date
    department: str
    doctor_id: Optional[str] = None
    type: str


class Ticket(BaseModel):
    ticket_id: str
    patient_id: str
    visit_id: str
    visit_date: date
    department: str
    department_name: str
    doctor_id: Optional[str] = None
    doctor_name: Optional[str] = None
    complaint_text: str
    category: str
    category_label: str
    secondary_categories: list[str] = Field(default_factory=list)
    priority: str
    assigned_team: str
    desired_resolution: str
    contact_pref: str
    status: str = "Registered"
    created_at: str
    target_response_by: date
