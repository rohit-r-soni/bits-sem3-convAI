from datetime import date

import pytest

from complaint_assistant.services import PolicyKnowledgeBase, ServiceError, TicketService
from complaint_assistant.services.tickets import add_working_days

from .conftest import DATA, TODAY


def test_find_visits_filters(records):
    assert [v.id for v in records.find_visits("P1001", date(2026, 12, 3))] == ["V5003", "V5002"]
    assert [v.id for v in records.find_visits("P1001", date(2026, 12, 3), department="cardiology")] == ["V5002"]
    assert [v.id for v in records.find_visits("P1001", date(2026, 12, 3), doctor_name="Rao")] == ["V5002"]
    assert records.find_visits("P1001", date(2026, 12, 1)) == []
    assert records.get_patient("P9999") is None


def test_doctor_name_matching(records):
    assert {d.id for d in records.find_doctors("Rao")} == {"D01", "D05"}   # ambiguous surname
    assert [d.id for d in records.find_doctors("Rakesh Rao")] == ["D05"]


def test_records_failure_injection(records):
    records.fail_next = 1
    with pytest.raises(ServiceError):
        records.get_patient("P1001")
    assert records.get_patient("P1001").name == "Asha Verma"   # next call works again


def test_service_error_metadata(records):
    records.inject_failures()
    with pytest.raises(ServiceError) as exc:
        records.get_patient("P1001")
    assert (exc.value.service, exc.value.status_code, exc.value.retryable) == ("records", 503, True)


def _fields():
    return dict(patient_id="P1001", visit_id="V5002", visit_date=date(2026, 12, 3), department="cardiology",
                department_name="Cardiology", doctor_id="D01", doctor_name="Dr. Anil Rao", complaint_text="Long wait",
                category="wait_time", category_label="Waiting time / delays", priority="low",
                assigned_team="OPD Operations", desired_resolution="apology", contact_pref="email")


def test_ticket_create_persist_and_ids(tmp_path):
    svc = TicketService(tmp_path / "t.json", seed_file=DATA / "seed_tickets.json")
    assert svc.get_ticket("CMP-20261130-0001").patient_id == "P1003"       # seeded
    t1 = svc.create_ticket(_fields(), TODAY, sla_days=10)
    t2 = svc.create_ticket(_fields(), TODAY, sla_days=10)
    assert (t1.ticket_id, t2.ticket_id) == ("CMP-20261208-0001", "CMP-20261208-0002")
    reloaded = TicketService(tmp_path / "t.json")                             # persisted to disk
    assert reloaded.get_ticket(t2.ticket_id).complaint_text == "Long wait"


def test_ticket_failure_writes_nothing(tmp_path):
    svc = TicketService(tmp_path / "t.json")
    svc.fail_next = 1
    with pytest.raises(ServiceError):
        svc.create_ticket(_fields(), TODAY, sla_days=10)
    assert svc.list_tickets() == []


def test_update_status_persists_and_validates(tmp_path):
    svc = TicketService(tmp_path / "t.json")
    t = svc.create_ticket(_fields(), TODAY, sla_days=10)
    assert svc.update_status(t.ticket_id, "Under review").status == "Under review"
    reloaded = TicketService(tmp_path / "t.json")                             # persisted to disk
    assert reloaded.get_ticket(t.ticket_id).status == "Under review"
    with pytest.raises(ValueError):
        svc.update_status(t.ticket_id, "Done")                                # not a lifecycle status


def test_update_status_failure_and_missing_ticket(tmp_path):
    svc = TicketService(tmp_path / "t.json")
    t = svc.create_ticket(_fields(), TODAY, sla_days=10)
    svc.inject_failures()
    with pytest.raises(ServiceError):
        svc.update_status(t.ticket_id, "Resolved")
    assert svc.get_ticket(t.ticket_id).status == "Registered"                 # failure wrote nothing
    with pytest.raises(ServiceError) as exc:
        svc.update_status("CMP-20261208-9999", "Resolved")
    assert exc.value.status_code == 404 and not exc.value.retryable


def test_sla_counts_working_days():
    assert add_working_days(date(2026, 12, 8), 2) == date(2026, 12, 10)   # Tue -> Thu
    assert add_working_days(date(2026, 12, 11), 1) == date(2026, 12, 14)  # Fri -> Mon


def test_policy_retrieval_with_citation(policy):
    kb = PolicyKnowledgeBase(policy)
    assert kb.search("how long will my complaint take?")[0].id == "POL-1"
    assert kb.search("can I escalate if I'm not satisfied")[0].id == "POL-6"
    assert kb.search("what is the capital of France") == []
