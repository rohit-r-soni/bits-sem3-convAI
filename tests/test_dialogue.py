from datetime import date

from complaint_assistant import guardrails
from complaint_assistant.dialogue.state import DialogueState, Stage, dependents_of
from complaint_assistant.guardrails import GuardKind


def test_dependency_graph():
    assert set(dependents_of("visit_date")) == {"visit_id", "visit_department", "visit_doctor_id"}
    assert set(dependents_of("complaint_text")) == {"category", "secondary_categories", "priority"}


def test_set_slot_invalidates_dependents():
    st = DialogueState()
    st.set_slot("visit_date", date(2026, 12, 6))
    st.frame.visit_id, st.frame.visit_doctor_id = "V5011", "D04"
    change = st.set_slot("visit_date", date(2026, 12, 4))
    assert change.is_correction
    assert st.frame.visit_id is None and st.frame.visit_doctor_id is None
    assert st.set_slot("visit_date", date(2026, 12, 4)) is None   # same value: no change, nothing cleared


def test_no_ticket_without_confirmation(bot):
    st = bot.new_session()
    bot.respond(st, "P1002, ortho visit on 5 Dec: Dr Gupta was rude. I want an apology, contact me by phone.", persist=False)
    assert st.stage == Stage.REVIEW
    assert len(bot.tickets.list_tickets()) == 1                     # only the seeded ticket
    bot.respond(st, "no", persist=False)
    assert st.submitted_ticket_id is None and len(bot.tickets.list_tickets()) == 1


def test_change_after_summary_requires_new_confirmation(bot):
    st = bot.new_session()
    bot.respond(st, "P1002, ortho visit on 5 Dec: Dr Gupta was rude. I want an apology, contact me by phone.", persist=False)
    r = bot.respond(st, "change contact to sms", persist=False)
    assert st.stage == Stage.REVIEW and "Contact by: SMS" in r.reply
    assert any("fresh confirmation" in e for e in r.events)


def test_records_outage_during_lookup(bot):
    st = bot.new_session()
    bot.records.fail_next = 1
    r = bot.respond(st, "P1002", persist=False)
    assert "couldn't reach the hospital records system" in r.reply
    assert r.actions[0]["result"] == {"error": "Hospital records service is temporarily unavailable."}
    r = bot.respond(st, "P1002", persist=False)                   # service back: same input now works
    assert st.frame.patient_name == "Rahul Mehta"


def test_restart_clears_state(bot):
    st = bot.new_session()
    bot.respond(st, "P1002 on 5 Dec", persist=False)
    bot.respond(st, "start over", persist=False)
    assert not st.has_progress()


def test_state_persists_across_restarts(bot):
    st = bot.new_session("persist-test")
    bot.respond(st, "P1004, my visit was last Wednesday")
    restored = bot.sessions.load("persist-test")
    assert restored.frame.visit_id == "V5010" and restored.turn == 1


def test_guardrails():
    assert guardrails.check("I can't breathe, please help").kind == GuardKind.EMERGENCY
    assert guardrails.check("I came with chest pain on Monday and waited 3 hours").kind == GuardKind.EMERGENCY_NOTE
    assert guardrails.check("should I stop taking my BP tablets?").kind == GuardKind.MEDICAL_ADVICE
    assert guardrails.check("The doctor gave me the wrong medicine") is None   # a complaint, not a request for advice
