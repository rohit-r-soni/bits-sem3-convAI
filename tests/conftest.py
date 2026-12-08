from datetime import date
from pathlib import Path

import pytest

from complaint_assistant.assistant import ComplaintAssistant
from complaint_assistant.config import PROJECT_ROOT, Settings
from complaint_assistant.nlu import ComplaintClassifier, Lexicon, NLUContext, RuleBasedNLU
from complaint_assistant.services import ComplaintPolicy, HospitalRecordsService, PolicyKnowledgeBase

TODAY = date(2026, 12, 8)  # a Tuesday; all synthetic visits are relative to this date
DATA = PROJECT_ROOT / "data"


@pytest.fixture
def records():
    return HospitalRecordsService(DATA / "hospital.json")


@pytest.fixture
def policy():
    return ComplaintPolicy(DATA / "complaint_policy.json")


@pytest.fixture
def classifier(policy):
    return ComplaintClassifier(policy)


@pytest.fixture
def nlu(records, policy, classifier):
    return RuleBasedNLU(records, Lexicon(records, policy), classifier, PolicyKnowledgeBase(policy))


@pytest.fixture
def ctx():
    def make(expected=None, stage="collecting"):
        return NLUContext(today=TODAY, expected_slot=expected, stage=stage)
    return make


@pytest.fixture
def bot(tmp_path: Path):
    return ComplaintAssistant(Settings(nlu_backend="rule", runtime_dir=tmp_path, fixed_today=TODAY))
