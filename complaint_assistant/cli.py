"""Terminal chat interface.

    python -m complaint_assistant.cli                 # rule-based NLU (offline)
    python -m complaint_assistant.cli --nlu llm       # Claude NLU
    python -m complaint_assistant.cli --debug         # show NLU output, tool calls and state each turn

Commands: /state  /tickets  /fail-next [records|tickets]  /reset  /quit
"""
from __future__ import annotations

import argparse
import json

from .assistant import ComplaintAssistant
from .responses import GREETING


def main() -> None:
    ap = argparse.ArgumentParser(description="Patient Complaint Assistant (CLI)")
    ap.add_argument("--nlu", choices=["rule", "llm"], default=None, help="NLU backend (default: NLU_BACKEND env or 'rule')")
    ap.add_argument("--session", default=None, help="resume / name a session id")
    ap.add_argument("--debug", action="store_true", help="print NLU result, tool calls and events each turn")
    args = ap.parse_args()

    bot = ComplaintAssistant(nlu_backend=args.nlu)
    state = bot.load_or_new(args.session) if args.session else bot.new_session()
    print(f"[session {state.session_id} | NLU: {bot.nlu.name} | today: {bot.settings.today()}]")
    print(f"Bot: {GREETING}\n")

    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text in ("/quit", "/exit"):
            break
        if text == "/state":
            print(json.dumps(state.model_dump(mode="json", exclude={"history"}), indent=2))
            continue
        if text == "/tickets":
            for t in bot.tickets.list_tickets():
                print(f"  {t.ticket_id}  {t.patient_id}  {t.category:16} {t.priority:6} {t.status}")
            continue
        if text.startswith("/fail-next"):
            target = (text.split() + ["tickets"])[1]
            svc = bot.records if target == "records" else bot.tickets
            svc.fail_next += 1
            print(f"  [next {target} call will fail]")
            continue
        if text == "/reset":
            state = bot.new_session()
            print(f"  [new session {state.session_id}]")
            continue

        result = bot.respond(state, text)
        if args.debug:
            if result.nlu:
                print(f"  [nlu:{result.nlu.source}] intent={result.nlu.intent.value} correction={result.nlu.is_correction} "
                      f"slots={json.dumps(result.nlu.slots.filled(), default=str)}")
            for a in result.actions:
                print(f"  [tool] {a['tool']}({json.dumps(a['args'], default=str)}) -> {json.dumps(a['result'], default=str)}")
            for e in result.events:
                print(f"  [event] {e}")
            print(f"  [stage={result.stage} latency={result.latency_ms}ms]")
        print(f"Bot: {result.reply}\n")


if __name__ == "__main__":
    main()
