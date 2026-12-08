"""Run every scenario, write Markdown transcripts and a results table with evaluation metrics.

    python scripts/run_scenarios.py                 # rule NLU, 5 repetitions for latency
    python scripts/run_scenarios.py --nlu llm --repeat 1

Outputs:
    transcripts/<ID>.md         - full conversation incl. NLU output, tool calls and events per turn
    docs/test_results.md        - expected-vs-actual table + metrics (task success, slot accuracy, latency)
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from complaint_assistant.scenario_runner import ScenarioRun, run_all  # noqa: E402


def pkg(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "not installed"


def transcript(run: ScenarioRun, backend: str) -> str:
    out = [f"# {run.id}: {run.title}", "", f"**Goal:** {run.goal}  ", f"**NLU backend:** {backend}  ",
           f"**Result:** {'PASS' if run.passed else 'FAIL'} ({sum(c.passed for c in run.checks)}/{len(run.checks)} checks)", ""]
    for i, t in enumerate(run.turns, 1):
        out += [f"### Turn {i}", "", f"**User:** {t.user}", "", "**Assistant:**", "", "```text", t.reply, "```", ""]
        meta = [f"- intent: `{t.intent}` (source: {t.nlu_source})" if t.intent else f"- guardrail: `{t.guard}`"]
        if t.slots:
            meta.append(f"- extracted slots: `{json.dumps(t.slots)}`")
        for a in t.actions:
            meta.append(f"- tool call: `{a['tool']}({json.dumps(a['args'], default=str)})` -> `{json.dumps(a['result'], default=str)}`")
        meta += [f"- event: {e}" for e in t.events]
        meta.append(f"- stage after turn: `{t.stage}`; latency {t.latency_ms} ms")
        failed = [c for c in t.checks if not c.passed]
        meta.append(f"- checks: {len(t.checks) - len(failed)}/{len(t.checks)} passed"
                    + ("".join(f"\n  - FAILED {c.name}: expected {c.expected!r}, got {c.actual!r}" for c in failed)))
        out += meta + [""]
    if run.final_checks:
        out.append("### Final checks")
        out += [f"- {c.name}: expected `{c.expected}`, actual `{c.actual}`: {'PASS' if c.passed else 'FAIL'}" for c in run.final_checks]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nlu", default="rule", choices=["rule", "llm"])
    ap.add_argument("--repeat", type=int, default=5, help="repetitions for latency statistics")
    args = ap.parse_args()

    runs_per_rep = [run_all(args.nlu) for _ in range(max(1, args.repeat))]
    runs = runs_per_rep[0]
    (ROOT / "transcripts").mkdir(exist_ok=True)
    for r in runs:
        (ROOT / "transcripts" / f"{r.id}.md").write_text(transcript(r, args.nlu), encoding="utf-8")

    # ---------------- metrics
    use_cases = [r for r in runs if r.type == "use_case"]
    slot_checks = [c for r in runs for c in r.checks if c.name.startswith("state.") or c.name.startswith("ticket.")]
    intent_checks = [c for r in runs for c in r.checks if c.name == "intent"]
    action_checks = [c for r in runs for c in r.final_checks if c.name == "tickets created"]
    latencies = [t.latency_ms for rep in runs_per_rep for r in rep for t in r.turns]
    turns_uc = [len(r.turns) for r in use_cases]
    fallbacks = sum(1 for r in runs for t in r.turns if t.nlu_source == "rule-fallback")

    def pct(xs):
        return f"{100 * sum(c.passed for c in xs) / len(xs):.1f}% ({sum(c.passed for c in xs)}/{len(xs)})" if xs else "n/a"

    lines = [
        "# Test results (generated)", "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M} by `python scripts/run_scenarios.py --nlu {args.nlu} --repeat {args.repeat}`.",
        "Do not edit by hand; re-run the script.", "",
        "## Environment", "",
        f"- Python {platform.python_version()} on {platform.system()} {platform.machine()}",
        f"- pydantic {pkg('pydantic')}, anthropic {pkg('anthropic')}, streamlit {pkg('streamlit')}, pytest {pkg('pytest')}",
        f"- NLU backend: `{args.nlu}`" + (" (model from LLM_MODEL env, default claude-opus-5-5, effort LLM_EFFORT default low)" if args.nlu == "llm" else ""),
        "- Date resolution fixed to 2026-12-08 (scenarios.json `today`)", "",
        "## Metrics", "",
        "| Metric | Definition | Value |", "|---|---|---|",
        f"| Task success rate (use cases) | use-case scenarios where every check passed | {sum(r.passed for r in use_cases)}/{len(use_cases)} |",
        f"| Scenario pass rate (all) | all scenarios incl. negative/edge | {sum(r.passed for r in runs)}/{len(runs)} |",
        f"| Intent accuracy | turns whose detected intent matched the expected intent | {pct(intent_checks)} |",
        f"| Slot / state accuracy | expected state values (after NLU + validation) that matched | {pct(slot_checks)} |",
        f"| Action correctness | scenarios that created exactly the expected number of tickets | {pct(action_checks)} |",
        "| Hallucinated actions | tickets reported in a reply but not present in the store | 0 by construction (replies only template real service results; N5 checks the failure path) |",
        f"| Avg turns to complete a use case | user turns per use-case scenario | {statistics.mean(turns_uc):.1f} |",
        f"| Turn latency | end-to-end `DialogueManager.handle`, {len(latencies)} turns over {len(runs_per_rep)} runs | mean {statistics.mean(latencies):.2f} ms, median {statistics.median(latencies):.2f} ms, p95 {sorted(latencies)[int(0.95 * (len(latencies) - 1))]:.2f} ms, max {max(latencies):.2f} ms |",
        f"| LLM fallbacks | turns where the LLM failed and rule NLU was used | {fallbacks} |", "",
        "## Scenario results", "",
        "| ID | Type | Scenario | Turns | Checks passed | Result | Transcript |", "|---|---|---|---|---|---|---|",
    ]
    for r in runs:
        lines.append(f"| {r.id} | {r.type} | {r.title} | {len(r.turns)} | {sum(c.passed for c in r.checks)}/{len(r.checks)} | "
                     f"{'PASS' if r.passed else 'FAIL'} | [transcripts/{r.id}.md](../transcripts/{r.id}.md) |")
    lines += ["", "## Expected vs actual (per turn)", ""]
    for r in runs:
        lines += [f"### {r.id}: {r.title}", "", "| Turn | User input | Check | Expected | Actual | Pass |", "|---|---|---|---|---|---|"]
        for i, t in enumerate(r.turns, 1):
            for c in t.checks:
                user = t.user if len(t.user) < 60 else t.user[:57] + "..."
                lines.append(f"| {i} | {user} | {c.name} | `{c.expected}` | `{c.actual}` | {'Y' if c.passed else 'N'} |")
        for c in r.final_checks:
            lines.append(f"| end | - | {c.name} | `{c.expected}` | `{c.actual}` | {'Y' if c.passed else 'N'} |")
        lines.append("")
    (ROOT / "docs" / "test_results.md").write_text("\n".join(lines), encoding="utf-8")

    for r in runs:
        print(f"{r.id:4} {'PASS' if r.passed else 'FAIL'}  {sum(c.passed for c in r.checks):3}/{len(r.checks):<3} {r.title}")
    print(f"\nTranscripts -> transcripts/, results -> docs/test_results.md")


if __name__ == "__main__":
    main()
