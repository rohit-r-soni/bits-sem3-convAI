"""Held-out NLU evaluation: per-field accuracy of a backend on scenarios/nlu_eval.json.

    python scripts/eval_nlu.py                # rule backend
    python scripts/eval_nlu.py --nlu llm      # Claude backend (needs credentials)

Fields scored: intent, each slot listed in a case, is_correction, has_complaint (complaint_text present)
and category (the policy classifier applied to the extracted complaint text).
Writes docs/nlu_eval_<backend>.md.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from complaint_assistant.assistant import ComplaintAssistant  # noqa: E402
from complaint_assistant.config import Settings  # noqa: E402
from complaint_assistant.nlu.base import NLUContext  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nlu", default="rule", choices=["rule", "llm"])
    args = ap.parse_args()

    data = json.loads((ROOT / "scenarios" / "nlu_eval.json").read_text(encoding="utf-8"))
    today = date.fromisoformat(data["today"])
    bot = ComplaintAssistant(Settings(nlu_backend=args.nlu, fixed_today=today))

    per_field = defaultdict(lambda: [0, 0])
    rows, latencies = [], []
    for i, case in enumerate(data["cases"], 1):
        ctx = NLUContext(today=today, expected_slot=case["expected_slot"])
        t0 = time.perf_counter()
        r = bot.nlu.parse(case["text"], ctx)
        latencies.append((time.perf_counter() - t0) * 1000)
        actual = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in r.slots.model_dump().items()}
        actual.update(intent=r.intent.value, is_correction=r.is_correction, has_complaint=bool(r.slots.complaint_text),
                      category=bot.classifier.classify(r.slots.complaint_text).category if r.slots.complaint_text else None)
        misses = []
        for field, exp in case["expect"].items():
            got = actual.get(field)
            ok = (str(got).lower() == str(exp).lower()) if field == "doctor_name" and got else got == exp
            per_field[field][0] += ok
            per_field[field][1] += 1
            if not ok:
                misses.append(f"{field}: expected `{exp}`, got `{got}`")
        rows.append((i, case["text"], r.source, misses))

    total_ok = sum(v[0] for v in per_field.values())
    total = sum(v[1] for v in per_field.values())
    exact = sum(1 for r in rows if not r[3])
    out = [f"# Held-out NLU evaluation: `{args.nlu}` backend", "",
           f"Cases: {len(rows)} | field accuracy: {total_ok}/{total} = {100 * total_ok / total:.1f}% | "
           f"cases fully correct: {exact}/{len(rows)} | mean NLU latency {statistics.mean(latencies):.1f} ms", "",
           "| Field | Correct | Accuracy |", "|---|---|---|"]
    for f, (ok, n) in sorted(per_field.items()):
        out.append(f"| {f} | {ok}/{n} | {100 * ok / n:.0f}% |")
    out += ["", "## Errors", "", "| # | Input | Source | Errors |", "|---|---|---|---|"]
    out += [f"| {i} | {text} | {src} | {'; '.join(m)} |" for i, text, src, m in rows if m]
    (ROOT / "docs" / f"nlu_eval_{args.nlu}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[:4 + len(per_field) + 2]))
    for i, text, _, m in rows:
        if m:
            print(f"  #{i} {text!r}: {'; '.join(m)}")


if __name__ == "__main__":
    main()
