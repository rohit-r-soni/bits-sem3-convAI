"""LLM NLU tests with a fake Anthropic client: no network, no API key, deterministic."""
from datetime import date
from types import SimpleNamespace

import pytest

pytest.importorskip("anthropic")

from complaint_assistant.models import Intent  # noqa: E402
from complaint_assistant.nlu import Lexicon  # noqa: E402
from complaint_assistant.nlu.llm_nlu import ClaudeNLU, LLMExtraction  # noqa: E402

EMPTY = dict(intent="provide_info", patient_id=None, visit_date=None, department=None, doctor_name=None,
             visit_choice=None, complaint_text=None, category=None, desired_resolution=None, contact_pref=None,
             ticket_id=None, is_correction=False)


class FakeMessages:
    def __init__(self, behaviour):
        self.behaviour = behaviour
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.behaviour, Exception):
            raise self.behaviour
        return self.behaviour


def make_nlu(records, policy, nlu, behaviour, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    llm = ClaudeNLU(Lexicon(records, policy), fallback=nlu, model="claude-opus-5-5", departments=records.departments)
    fake = FakeMessages(behaviour)
    llm.client = SimpleNamespace(beta=SimpleNamespace(messages=fake))
    return llm, fake


def test_llm_output_is_normalised(records, policy, nlu, ctx, monkeypatch):
    out = LLMExtraction(**{**EMPTY, "intent": "file_complaint", "patient_id": "p-1002", "visit_date": "2026-12-05",
                           "department": "Ortho", "doctor_name": "Dr. Gupta", "complaint_text": " He was rude ",
                           "is_correction": False})
    llm, fake = make_nlu(records, policy, nlu, SimpleNamespace(stop_reason="end_turn", parsed_output=out), monkeypatch)
    r = llm.parse("whatever the user said", ctx())
    assert r.intent == Intent.FILE_COMPLAINT and r.source == "llm:claude-opus-5-5"
    assert (r.slots.patient_id, r.slots.visit_date, r.slots.department, r.slots.doctor_name, r.slots.complaint_text) == \
           ("P1002", date(2026, 12, 5), "orthopaedics", "Gupta", "He was rude")
    call = fake.calls[0]
    assert call["output_format"] is LLMExtraction and call["model"] == "claude-opus-5-5"
    assert "<user_message>" in call["messages"][0]["content"]


def test_api_error_falls_back_to_rules(records, policy, nlu, ctx, monkeypatch):
    llm, _ = make_nlu(records, policy, nlu, ConnectionError("network down"), monkeypatch)
    r = llm.parse("P1004, my visit was last Wednesday", ctx())
    assert r.source == "rule-fallback" and r.slots.patient_id == "P1004" and "network down" in llm.last_error


def test_refusal_falls_back_to_rules(records, policy, nlu, ctx, monkeypatch):
    refused = SimpleNamespace(stop_reason="refusal", stop_details=SimpleNamespace(category=None), parsed_output=None)
    llm, _ = make_nlu(records, policy, nlu, refused, monkeypatch)
    assert llm.parse("P1004", ctx("patient_id")).source == "rule-fallback"
