"""Composition root: builds every component from Settings and exposes a simple chat API.

    assistant = ComplaintAssistant()
    state = assistant.new_session()
    result = assistant.respond(state, "I want to complain about my visit")
"""
from __future__ import annotations

from typing import Optional

from .config import Settings, get_settings
from .dialogue.manager import DialogueManager, TurnResult
from .dialogue.state import DialogueState
from .nlu.classifier import ComplaintClassifier
from .nlu.lexicon import Lexicon
from .nlu.rule_nlu import RuleBasedNLU
from .services.policy import ComplaintPolicy, PolicyKnowledgeBase
from .services.records import HospitalRecordsService
from .services.tickets import TicketService
from .session import SessionStore, TurnLogger


class ComplaintAssistant:
    def __init__(self, settings: Optional[Settings] = None, nlu_backend: Optional[str] = None):
        self.settings = s = settings or get_settings()
        self.records = HospitalRecordsService(s.data_dir / "hospital.json")
        self.policy = ComplaintPolicy(s.data_dir / "complaint_policy.json")
        self.kb = PolicyKnowledgeBase(self.policy)
        self.tickets = TicketService(s.runtime_dir / "tickets.json", seed_file=s.data_dir / "seed_tickets.json")
        self.lexicon = Lexicon(self.records, self.policy)
        self.classifier = ComplaintClassifier(self.policy)
        self.rule_nlu = RuleBasedNLU(self.records, self.lexicon, self.classifier, self.kb)
        self.nlu = self._build_nlu(nlu_backend or s.nlu_backend)
        self.manager = DialogueManager(self.nlu, self.records, self.tickets, self.policy, self.kb,
                                       self.classifier, today_fn=s.today)
        self.sessions = SessionStore(s.runtime_dir / "sessions")
        self.logger = TurnLogger(s.runtime_dir / "logs")

    def _build_nlu(self, backend: str):
        if backend == "llm":
            from .nlu.llm_nlu import ClaudeNLU

            return ClaudeNLU(self.lexicon, fallback=self.rule_nlu, model=self.settings.llm_model,
                             effort=self.settings.llm_effort, departments=self.records.departments)
        if backend != "rule":
            raise ValueError(f"Unknown NLU_BACKEND '{backend}' (use 'rule' or 'llm')")
        return self.rule_nlu

    def new_session(self, session_id: Optional[str] = None) -> DialogueState:
        return DialogueState(session_id=session_id) if session_id else DialogueState()

    def load_or_new(self, session_id: str) -> DialogueState:
        return self.sessions.load(session_id) or self.new_session(session_id)

    def respond(self, state: DialogueState, text: str, persist: bool = True) -> TurnResult:
        result = self.manager.handle(state, text)
        if persist:
            self.sessions.save(state)
            self.logger.log(state, text, result)
        return result
