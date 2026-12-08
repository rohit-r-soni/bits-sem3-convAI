"""Runs scripted scenarios (scenarios/scenarios.json) against a fresh assistant and checks expectations.

Used by both the pytest suite and scripts/run_scenarios.py, so the test table in the report and the
automated tests can never disagree.
"""
from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Optional

from .assistant import ComplaintAssistant
from .config import PROJECT_ROOT, Settings

SCENARIO_FILE = PROJECT_ROOT / "scenarios" / "scenarios.json"


@dataclass
class Check:
    name: str
    expected: Any
    actual: Any
    passed: bool


@dataclass
class TurnRecord:
    user: str
    reply: str
    intent: Optional[str]
    nlu_source: Optional[str]
    slots: dict
    guard: Optional[str]
    actions: list
    events: list
    stage: str
    latency_ms: float
    checks: list[Check] = field(default_factory=list)


@dataclass
class ScenarioRun:
    id: str
    title: str
    type: str
    goal: str
    turns: list[TurnRecord]
    final_checks: list[Check]

    @property
    def checks(self) -> list[Check]:
        return [c for t in self.turns for c in t.checks] + self.final_checks

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)


def load_scenarios(path: Path = SCENARIO_FILE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _norm(v: Any) -> Any:
    return v.isoformat() if isinstance(v, date) else v


def run_scenario(scn: dict, today: date, nlu_backend: str = "rule", runtime_dir: Optional[Path] = None) -> ScenarioRun:
    tmp = None
    if runtime_dir is None:
        tmp = tempfile.TemporaryDirectory()
        runtime_dir = Path(tmp.name)
    try:
        bot = ComplaintAssistant(Settings(nlu_backend=nlu_backend, runtime_dir=Path(runtime_dir), fixed_today=today))
        state = bot.new_session(scn["id"].lower())
        before = len(bot.tickets.list_tickets())
        records: list[TurnRecord] = []

        for turn in scn["turns"]:
            if turn.get("fail_next") == "tickets":
                bot.tickets.fail_next += 1
            if turn.get("fail_next") == "records":
                bot.records.fail_next += 1
            res = bot.respond(state, turn["user"], persist=False)
            rec = TurnRecord(
                user=turn["user"], reply=res.reply,
                intent=res.nlu.intent.value if res.nlu else None,
                nlu_source=res.nlu.source if res.nlu else None,
                slots={k: _norm(v) for k, v in res.nlu.slots.filled().items()} if res.nlu else {},
                guard=res.guard, actions=res.actions, events=res.events, stage=res.stage, latency_ms=res.latency_ms,
            )
            exp = turn.get("expect", {})
            low = res.reply.lower()
            if "intent" in exp:
                rec.checks.append(Check("intent", exp["intent"], rec.intent, rec.intent == exp["intent"]))
            if "guard" in exp:
                rec.checks.append(Check("guardrail", exp["guard"], res.guard, res.guard == exp["guard"]))
            if "stage" in exp:
                rec.checks.append(Check("stage", exp["stage"], res.stage, res.stage == exp["stage"]))
            if "correction" in exp:
                actual = bool(res.nlu and res.nlu.is_correction)
                rec.checks.append(Check("is_correction", exp["correction"], actual, actual == exp["correction"]))
            for s in exp.get("reply_contains", []):
                rec.checks.append(Check("reply contains", s, s.lower() in low, s.lower() in low))
            for s in exp.get("reply_not_contains", []):
                rec.checks.append(Check("reply excludes", s, s.lower() not in low, s.lower() not in low))
            frame = state.frame.model_dump()
            for k, v in exp.get("frame", {}).items():
                actual = _norm(frame.get(k))
                rec.checks.append(Check(f"state.{k}", v, actual, actual == v))
            records.append(rec)

        final = scn.get("final", {})
        tickets = bot.tickets.list_tickets()
        new = tickets[before:]
        final_checks = []
        if "tickets_created" in final:
            final_checks.append(Check("tickets created", final["tickets_created"], len(new), len(new) == final["tickets_created"]))
        for k, v in final.get("ticket", {}).items():
            actual = _norm(getattr(new[-1], k)) if new else None
            final_checks.append(Check(f"ticket.{k}", v, actual, actual == v))
        return ScenarioRun(scn["id"], scn["title"], scn["type"], scn.get("goal", ""), records, final_checks)
    finally:
        if tmp:
            tmp.cleanup()


def run_all(nlu_backend: str = "rule", only: Optional[list[str]] = None) -> list[ScenarioRun]:
    data = load_scenarios()
    today = date.fromisoformat(data["today"])
    return [run_scenario(s, today, nlu_backend) for s in data["scenarios"] if not only or s["id"] in only]
