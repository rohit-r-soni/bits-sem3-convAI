from datetime import date

from complaint_assistant.models import Intent


def test_multi_slot_message(nlu, ctx):
    r = nlu.parse("Hi, my patient ID is P1002. I visited orthopaedics on 5 Dec and Dr. Gupta was very rude. "
                  "I want a formal investigation. Contact me by email.", ctx())
    s = r.slots
    assert r.intent == Intent.FILE_COMPLAINT
    assert (s.patient_id, s.visit_date, s.department, s.doctor_name) == ("P1002", date(2026, 12, 5), "orthopaedics", "Gupta")
    assert (s.desired_resolution, s.contact_pref) == ("investigation", "email")
    assert "rude" in s.complaint_text and "investigation" not in s.complaint_text.lower()
    assert "P1002" not in s.complaint_text


def test_short_answers_use_expected_slot(nlu, ctx):
    assert nlu.parse("1005", ctx("patient_id")).slots.patient_id == "P1005"
    assert nlu.parse("email", ctx("contact_pref")).slots.contact_pref == "email"
    assert nlu.parse("a refund please", ctx("desired_resolution")).slots.desired_resolution == "refund"
    assert nlu.parse("the second one", ctx("visit_choice")).slots.visit_choice == "2"
    # without the context, a bare word is not over-interpreted
    assert nlu.parse("email", ctx()).slots.contact_pref is None


def test_correction_detected(nlu, ctx):
    r = nlu.parse("Actually it was Friday the 4th, not the 6th", ctx())
    assert r.is_correction and r.slots.visit_date == date(2026, 12, 4)
    r = nlu.parse("no, change contact to email", ctx(stage="review"))
    assert r.is_correction and r.slots.contact_pref == "email"


def test_intents(nlu, ctx):
    assert nlu.parse("yes", ctx()).intent == Intent.CONFIRM
    assert nlu.parse("start over", ctx()).intent == Intent.RESTART
    assert nlu.parse("what's the status of CMP-20261130-0001?", ctx()).intent == Intent.CHECK_STATUS
    assert nlu.parse("How long does it take to resolve a complaint?", ctx()).intent == Intent.POLICY_QUESTION
    assert nlu.parse("book an appointment with cardiology", ctx()).intent == Intent.OUT_OF_SCOPE
    assert nlu.parse("asdfgh", ctx()).intent == Intent.UNCLEAR
    assert nlu.parse("", ctx()).intent == Intent.UNCLEAR


def test_out_of_stock_is_a_complaint_not_out_of_scope(nlu, ctx):
    r = nlu.parse("the medicine was out of stock at the pharmacy", ctx())
    assert r.intent == Intent.FILE_COMPLAINT


def test_classifier(classifier):
    c = classifier.classify("Dr. Rao was very rude and I waited 3 hours")
    assert c.category == "wait_time" and c.secondary == ["staff_behaviour"] and c.priority == "medium"
    c = classifier.classify("They gave me the wrong medicine and I had an allergic reaction")
    assert c.category == "care_quality" and c.priority == "high"
    assert classifier.classify("I feel the parking signage is confusing").category == "other"  # 'feel' must not match 'fee'
