# D5: Member-owned implementation & contribution matrix

Fill in names, registration numbers, commit links and video timestamps. **Each member must commit their own module from their own GitHub account**: the evaluator checks that the commit history, this table and the video agree.

## Module ownership

| Member | Module | Files / functions owned | Tests owned | Suggested technical challenge to present |
|---|---|---|---|---|
| Member 1 | **NLU**: intent & slot extraction, date normalisation, classifier, Claude NLU | `complaint_assistant/nlu/*` (`RuleBasedNLU.parse`, `extract_slots`, `_complaint_text`, `find_date`, `Lexicon`, `ComplaintClassifier`, `ClaudeNLU`) | `tests/test_dates.py`, `tests/test_nlu.py`, `tests/test_llm_nlu.py`, `scripts/eval_nlu.py` | Corrections like "the 4th, not the 6th" (replaced-value detection), or the held-out accuracy gap and the LLM backend |
| Member 2 | **Dialogue management**: state frame, dependency graph, turn policy, confirmation gate | `complaint_assistant/dialogue/state.py` (`set_slot`, `dependents_of`, `missing_slots`), `dialogue/manager.py` (`handle`, `_route`, `_apply`, `_resolve`, `_lookup_visit`, `_choose_visit`, `_next`, `_submit`) | `tests/test_dialogue.py` | Re-checking the doctor after a date correction (defect #4 in 03_testing.md) |
| Member 3 | **Back-end services & data**: records lookup, ticketing write, policy KB, synthetic data | `complaint_assistant/services/*` (`HospitalRecordsService.find_visits`, `TicketService.create_ticket`, `add_working_days`, `PolicyKnowledgeBase.search`), `data/*.json` | `tests/test_services.py` | Failure injection with honest error reporting and no duplicate tickets (N5); working-day SLA |
| Member 4 | **Interface, safety & evaluation**: UI, guardrails, responses, persistence, scenario harness | `app.py`, `complaint_assistant/cli.py`, `guardrails.py`, `responses.py`, `session.py`, `assistant.py`, `scenario_runner.py`, `scripts/run_scenarios.py`, `scenarios/scenarios.json` | `tests/test_scenarios.py` | Telling a current emergency from a past one in a complaint (`EMERGENCY_NOTE`) |

Shared: `models.py` (data contracts, agreed together), `docs/`, `README.md`.

## Contribution matrix (for the report)

| Member | Registration No. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| Member 1 | [Reg] | NLU module | [mm:ss–mm:ss] | Runs `pytest tests/test_nlu.py tests/test_dates.py` + `scripts/eval_nlu.py`; demo UC1 multi-slot extraction | [commit links] `complaint_assistant/nlu/` |
| Member 2 | [Reg] | Dialogue manager & state | [mm:ss–mm:ss] | Demo UC3 correction + UC4 ambiguity in Streamlit with state sidebar; runs `tests/test_dialogue.py` | [commit links] `complaint_assistant/dialogue/` |
| Member 3 | [Reg] | Mock services & data | [mm:ss–mm:ss] | Demo UC5 status + policy citation; N5 failure injection; runs `tests/test_services.py` | [commit links] `complaint_assistant/services/`, `data/` |
| Member 4 | [Reg] | UI, guardrails, evaluation | [mm:ss–mm:ss] | App start-up, UC2 guided flow, N1/N2 guardrails; runs `scripts/run_scenarios.py` | [commit links] `app.py`, `guardrails.py`, `scenario_runner.py` |

## Suggested 16-minute video plan

| Time | Who | Content |
|---|---|---|
| 00:00–01:00 | All | Introductions (each member names themselves), problem statement |
| 01:00–02:00 | Member 4 | Repo structure, `pip install`, `streamlit run app.py` start-up |
| 02:00–05:30 | Member 1 | NLU code walkthrough, design decision (rule default + LLM option), UC1 live, tests, challenge |
| 05:30–09:00 | Member 2 | State + dependency graph, UC3 live correction with sidebar, UC4, tests, challenge |
| 09:00–12:30 | Member 3 | Services/data, UC5 live, failure injection (N5), tests, challenge |
| 12:30–15:30 | Member 4 | Guardrails (N1/N2) live, UC2, scenario runner + results table, challenge |
| 15:30–16:00 | All | Limitations and Phase II plan |

## Suggested commit plan (so history reflects ownership)

1. Member 3: `data/` + `services/` + `tests/test_services.py`
2. Member 1: `nlu/` + `tests/test_dates.py`, `tests/test_nlu.py`
3. Member 2: `dialogue/` + `models.py` + `tests/test_dialogue.py`
4. Member 4: `guardrails.py`, `responses.py`, `session.py`, `assistant.py`, `cli.py`, `app.py`, `scenario_runner.py`, `scenarios/`, `scripts/`, `tests/test_scenarios.py`
5. Member 1: `nlu/llm_nlu.py` + `tests/test_llm_nlu.py`
6. All: docs, README; tag `assignment-1`
