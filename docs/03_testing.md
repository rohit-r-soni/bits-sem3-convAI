# D4: Initial tests and limitations

## How to run

```bash
pytest                                   # 53 tests: unit tests per module + 12 end-to-end scenarios
python scripts/run_scenarios.py          # writes transcripts/*.md and docs/test_results.md (expected vs actual)
python scripts/eval_nlu.py [--nlu llm]   # held-out NLU accuracy -> docs/nlu_eval_<backend>.md
```

All runs use a fixed date (2026-12-08) and a temporary ticket store, so results are reproducible. Latency is measured over 5 repeated runs of every scenario (`--repeat 5`).

## Test levels

| Level | File | What it covers |
|---|---|---|
| Unit: dates | `tests/test_dates.py` | 14 date expressions, correction phrasing ("not the 6th"), invalid dates, numbers that are not dates |
| Unit: NLU | `tests/test_nlu.py` | multi-slot extraction, context-dependent short answers, correction detection, intents, classifier |
| Unit: services | `tests/test_services.py` | visit filtering, ambiguous doctor names, failure injection, ticket persistence and IDs, working-day SLA, policy retrieval |
| Unit: dialogue | `tests/test_dialogue.py` | dependency invalidation, confirmation gate, re-confirmation after changes, records outage, restart, persistence, guardrails |
| Unit: LLM NLU | `tests/test_llm_nlu.py` | normalisation of LLM output, request shape, fallback on API error and on refusal (fake client, no network) |
| End-to-end | `tests/test_scenarios.py` ← `scenarios/scenarios.json` | 5 use cases + 7 negative/edge scenarios, every turn checked |
| Held-out NLU | `scripts/eval_nlu.py` ← `scenarios/nlu_eval.json` | 25 unseen phrasings, per-field accuracy |

## Scenario tests (summary)

Full expected-vs-actual tables per turn are generated in [test_results.md](test_results.md); transcripts are in [`transcripts/`](../transcripts).

| ID | Type | Input (abridged) | Expected | Covers |
|---|---|---|---|---|
| UC1 | success | one message with 7 details, then "yes" | visit V5005 found, care_quality/high, ticket created | multi-slot extraction, lookup, write |
| UC2 | success | 8 short turns | one question per missing slot, ticket for V5010 | multi-turn state, context-dependent answers |
| UC3 | success | date correction after match; contact change after summary | re-lookup, doctor mismatch flagged, re-confirmation, ticket for V5012 | correction + dependent re-check |
| UC4 | success | two visits on 3 Dec, "the cardiology one" | list both visits, ticket for V5002 | ambiguity resolution |
| UC5 | success | ticket status, then "how long…?" | status after ID check; POL-1 cited | lookup, retrieval with citation |
| N1 | negative | "Which tablet should I take…" | declined, no drug names | medical-advice guardrail |
| N2 | negative | "I have chest pain right now" / past chest pain in a complaint | call 112 / complaint continues with high priority | emergency guardrail |
| N3 | negative | P9999; date with no visit | "couldn't find…", recent visits listed, re-ask | no matching record |
| N4 | edge | 15 Dec (future), 1 Aug (>90 days), 31/02 | each rejected with reason | validation against policy |
| N5 | negative | ticket service fails on "yes" | "NOT been submitted", state kept; retry → 1 ticket; third "yes" → no duplicate | service error, honesty, idempotency |
| N6 | negative | "book an appointment…", "asdfgh qwerty" | declined / re-prompt, progress kept | out-of-scope, unintelligible input |
| N7 | negative | status of another patient's ticket | not found, no details leaked | privacy of ticket lookup |

## Defects found during development (and their fixes)

| # | Defect (observed behaviour) | Root cause | Fix |
|---|---|---|---|
| 1 | Complaint text lost "Dr." and split mid-sentence | sentence splitter split after the abbreviation "Dr." | negative look-behind for `Dr.` in `SENTENCE_SPLIT` |
| 2 | "the second one" selected visit 1 | ordinal lexicon matched the word "one" before "second" | ordered lexicon; number words skipped when a department/doctor is named |
| 3 | "medicine was out of stock" treated as out-of-scope | out-of-scope regex contained "stock" | narrowed to "stock price"; out-of-scope only if there is no complaint signal |
| 4 | After a date correction the new visit was silently matched to a different doctor | the doctor hint was discarded when the first visit was matched | user hints kept and re-checked on re-lookup; mismatches shown to the user; stale doctor name in the description flagged |
| 5 | "yes" to "Would you like to record a complaint?" looped | CONFIRM with no progress fell through to the re-prompt | CONFIRM in that state starts the complaint |
| 6 | SLA "10 working days" computed as calendar days | `timedelta(days=n)` | `add_working_days` skips weekends |
| 7 | "31/02" answered as gibberish | intent was UNCLEAR because no valid slot was found | an invalid date-like phrase makes the intent PROVIDE_INFO, so the user is told why |

## Current limitations and known constraints

1. **Scenario pass rate overstates robustness.** The 12 scenarios were used during development. On the **held-out** set the rule NLU reaches **80% field accuracy (18/25 cases fully correct)**; see `docs/nlu_eval_rule.md`. Observed misses:
   - "Tuesday last week" is resolved as today: "last week" is not understood.
   - "Dr Iyer not Dr Rao" extracts Rao: negation is handled for dates, not for doctors.
   - "barely looked at my rash" is not recognised as a complaint (no keyword).
   - "hang on, don't submit yet" / "start from scratch" are not recognised (lexicon gaps).
   - "who gets to see my complaint?" is classed as a new complaint instead of a policy question.
   The Claude backend is intended to close these gaps; compare with `python scripts/eval_nlu.py --nlu llm`.
2. **Keyword classifier**: complaints with several issues get one primary category by keyword count, and implicit complaints without keywords fall into *Other*.
3. **Identity** is verified only by matching a patient ID; there is no authentication (Phase II security).
4. **Submitted tickets cannot be edited** from the chat; the user must raise a new complaint.
5. **English only**; no handling of code-mixed Hindi/English input.
6. **Single-process JSON storage**: no concurrent-write protection beyond atomic file replace.
7. **LLM backend** results are non-deterministic and need network access and credentials; automated tests therefore use the rule backend and a fake LLM client.
8. **Policy retrieval** is keyword-based over 6 sections and will not scale to a large handbook without embeddings.

## Evidence checklist for the report

- [ ] Screenshots of `pytest` and `python scripts/run_scenarios.py` output **on BITS Prayogshala**
- [ ] Screenshots of the Streamlit app running each use case (sidebar visible)
- [ ] `docs/test_results.md` tables pasted or attached
- [ ] Transcripts UC1–UC5 from `transcripts/`
- [ ] `runtime/logs/*.jsonl` excerpt showing tool calls for one conversation
