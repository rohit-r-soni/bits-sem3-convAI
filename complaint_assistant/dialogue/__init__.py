"""Dialogue management: state frame, dependency-aware corrections, and the turn policy."""
from .manager import DialogueManager, TurnResult
from .state import ComplaintFrame, DialogueState, Stage

__all__ = ["DialogueManager", "TurnResult", "ComplaintFrame", "DialogueState", "Stage"]
