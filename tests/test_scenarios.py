"""End-to-end scenario tests: the five use cases and the negative/edge cases from scenarios/scenarios.json."""
from datetime import date

import pytest

from complaint_assistant.scenario_runner import load_scenarios, run_scenario

DATA = load_scenarios()
TODAY = date.fromisoformat(DATA["today"])


@pytest.mark.parametrize("scenario", DATA["scenarios"], ids=[s["id"] for s in DATA["scenarios"]])
def test_scenario(scenario, tmp_path):
    run = run_scenario(scenario, TODAY, nlu_backend="rule", runtime_dir=tmp_path)
    failures = [
        f"turn {i + 1} '{t.user}': {c.name} expected={c.expected!r} actual={c.actual!r}\n  reply: {t.reply}"
        for i, t in enumerate(run.turns) for c in t.checks if not c.passed
    ] + [f"final: {c.name} expected={c.expected!r} actual={c.actual!r}" for c in run.final_checks if not c.passed]
    assert not failures, "\n".join(failures)
