"""State persistence (one JSON file per session) and per-turn JSONL logs used as test/demo evidence."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .dialogue.manager import TurnResult
from .dialogue.state import DialogueState


class SessionStore:
    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, session_id: str) -> Path:
        safe = "".join(c for c in session_id if c.isalnum() or c in "-_")
        return self.dir / f"{safe}.json"

    def save(self, state: DialogueState) -> None:
        self._path(state.session_id).write_text(state.model_dump_json(indent=2), encoding="utf-8")

    def load(self, session_id: str) -> Optional[DialogueState]:
        p = self._path(session_id)
        return DialogueState.model_validate_json(p.read_text(encoding="utf-8")) if p.exists() else None


class TurnLogger:
    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def log(self, state: DialogueState, user_text: str, result: TurnResult) -> None:
        record = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "session": state.session_id,
            "turn": state.turn,
            "user": user_text,
            "guard": result.guard,
            "nlu": result.nlu.model_dump(mode="json") if result.nlu else None,
            "actions": result.actions,
            "events": result.events,
            "stage": result.stage,
            "reply": result.reply,
            "latency_ms": result.latency_ms,
        }
        with open(self.dir / f"{state.session_id}.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, default=str) + "\n")
