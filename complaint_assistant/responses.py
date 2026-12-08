"""Response generation: deterministic templates filled ONLY with validated state and real service results.

Templates (rather than free LLM generation) guarantee the assistant never states a fact, ticket ID
or outcome that did not come from the state or a service call.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from .dialogue.state import ComplaintFrame
from .models import Ticket, Visit
from .services.policy import ComplaintPolicy, PolicyHit
from .services.records import HospitalRecordsService

QUESTIONS = {
    "patient_id": "Could you share your patient ID? It starts with P followed by 4 digits (for example P1234) and is printed on your OPD card.",
    "visit_date": "On what date was the visit you want to complain about? (e.g. '3 Dec' or 'last Friday')",
    "complaint_text": "Please describe what happened during the visit, in your own words.",
    "desired_resolution": ("What outcome would you like? You can choose: an apology, a refund / billing correction, "
                           "a call back from Patient Relations, a formal investigation, or just record the complaint."),
    "contact_pref": "How should the Patient Relations team contact you: phone, email or SMS?",
    "ticket_id": "Please share the complaint ticket ID (it looks like CMP-20261130-0001).",
}

EMERGENCY = ("This sounds like it may be a medical emergency. Please call 112 or go to the nearest Emergency department "
             "right now; do not wait for this chat. I can help with your complaint once you are safe.")
EMERGENCY_NOTE = ("Note: if you are experiencing '{kw}' right now, please call 112 or go to the Emergency department "
                  "immediately. I've continued recording your complaint and marked it high priority.")
MEDICAL_ADVICE = ("I'm sorry, I can't give medical advice, diagnoses or medication guidance. Please speak to your doctor "
                  "or call the hospital helpline for that. I can help you record a complaint about your visit.")
OUT_OF_SCOPE = ("Sorry, that's outside what I can do. I only handle complaints about hospital visits: recording a new "
                "complaint, checking a complaint's status, or explaining the complaint process.")
UNCLEAR = "Sorry, I didn't quite understand that."
GREETING = ("Hello! I'm the Patient Complaint Assistant. I can record a complaint about a hospital visit, check the status "
            "of an existing complaint, or explain how complaints are handled. What would you like to do?")
HELP = ("I can: (1) record a complaint about a visit: I'll need your patient ID, the visit date, what happened, the outcome "
        "you want and how to contact you; (2) check a complaint's status with its ticket ID; (3) answer questions about the "
        "complaint process. You can correct any detail at any time, e.g. 'actually it was the 4th'.")
RESTARTED = "No problem, I've cleared the complaint in progress. Nothing was submitted. What would you like to do?"


def fmt_date(d: Optional[date]) -> str:
    return d.strftime("%a %d %b %Y") if d else "-"


class Responder:
    def __init__(self, records: HospitalRecordsService, policy: ComplaintPolicy):
        self.records = records
        self.policy = policy

    @staticmethod
    def channel(pref: Optional[str]) -> str:
        return {"sms": "SMS", "email": "email", "phone": "phone"}.get(pref or "", pref or "-")

    def ask(self, slot: str) -> str:
        return QUESTIONS[slot]

    def visit_line(self, v: Visit) -> str:
        return self.records.describe_visit(v)

    def visit_choices(self, visits: list[Visit], intro: str) -> str:
        lines = [f"  {i}. {self.visit_line(v)}" for i, v in enumerate(visits, 1)]
        return intro + "\n" + "\n".join(lines) + "\nWhich visit is the complaint about? (reply with the number)"

    def summary(self, f: ComplaintFrame) -> str:
        doctor = self.records.doctor_name(f.visit_doctor_id)
        visit = f"{f.visit_id} on {fmt_date(f.visit_date)}, {self.records.department_name(f.visit_department)}"
        if doctor:
            visit += f" with {doctor}"
        cat = self.policy.category_label(f.category)
        cat += " (as you specified)" if f.category_override else " (auto-classified)"
        if f.secondary_categories:
            cat += "; also mentions: " + ", ".join(self.policy.category_label(c) for c in f.secondary_categories)
        sla = self.policy.sla_days[f.priority]
        return "\n".join([
            "Here is your complaint summary:",
            f"  - Patient: {f.patient_id} ({f.patient_name})",
            f"  - Visit: {visit}",
            f"  - Complaint: \"{f.complaint_text}\"",
            f"  - Category: {cat}",
            f"  - Priority: {f.priority.title()} (target response within {sla} working days)",
            f"  - Routed to: {self.policy.team_for(f.category)}",
            f"  - Outcome requested: {self.policy.resolution_label(f.desired_resolution)}",
            f"  - Contact by: {self.channel(f.contact_pref).capitalize() if f.contact_pref != 'sms' else 'SMS'}",
            "Shall I submit this complaint? Reply 'yes' to submit, or tell me what to change.",
        ])

    def ticket_created(self, t: Ticket) -> str:
        return (f"Your complaint has been registered. Ticket ID: {t.ticket_id}\n"
                f"  - Status: {t.status}\n"
                f"  - Assigned to: {t.assigned_team}\n"
                f"  - Priority: {t.priority.title()}; target response by {fmt_date(t.target_response_by)}\n"
                f"  - We will contact you by {self.channel(t.contact_pref)}.\n"
                "Please keep the ticket ID for future reference. Is there anything else I can help with?")

    def ticket_status(self, t: Ticket) -> str:
        return (f"Ticket {t.ticket_id}: status '{t.status}'.\n"
                f"  - Visit: {t.visit_id} on {fmt_date(t.visit_date)}, {t.department_name}"
                + (f" with {t.doctor_name}" if t.doctor_name else "") + "\n"
                f"  - Category: {t.category_label} | Priority: {t.priority.title()} | Team: {t.assigned_team}\n"
                f"  - Target response by: {fmt_date(t.target_response_by)}")

    @staticmethod
    def policy_answer(hit: PolicyHit) -> str:
        return f"{hit.text} [Source: Complaint Policy {hit.id}, \"{hit.title}\"]"

    def closing(self, ticket_id: Optional[str]) -> str:
        if ticket_id:
            return f"Thank you. Your complaint {ticket_id} is registered and the team will be in touch. Take care!"
        return "Thank you for reaching out. Take care!"
