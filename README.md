# Patient Complaint Assistant

**Conversational AI (S1-26_AIMLCZG521) · Assignment 1, Phase I · Group 149**

A task-oriented conversational assistant that helps hospital patients **register a complaint about a visit** and **track it**. It is written in Python, runs fully offline by default, and uses only synthetic data and mock back-end services.

> All patients, doctors, visits, policies and tickets in this repository are **fictitious**.

---

## 1. Problem

Hospitals receive complaints about waiting times, billing errors, staff behaviour, hygiene, pharmacy service and quality of care. These usually arrive as emails, phone calls or paper forms, and they tend to be:

- **incomplete**: no patient ID, no visit date, no stated outcome;
- **unverifiable**: not linked to a real visit;
- **mis-routed**: a billing issue sent to the medical team;
- **untrackable**: the patient gets no reference number.

**Goal:** a chat assistant that a patient can talk to in plain language. It should:
1. understand the complaint and pick out the needed details, even several in one message;
2. ask only for what is missing, and check every value against hospital records and policy;
3. let the patient change an earlier answer mid-conversation and re-check everything that depended on it;
4. show a summary and create a ticket **only after explicit confirmation**, then report the real result (ticket ID, team, target date) or the real failure;
5. never invent data, never claim an action that did not happen, and never give medical advice.

**Users:** patients and caregivers with a visit in the last 90 days (primary); the Patient Relations office and departmental teams that receive the routed tickets (secondary).

**In scope:** recording a complaint, checking a ticket's status, answering complaint-process questions with policy citations, escalating emergencies.
**Out of scope:** medical advice or diagnosis, booking appointments, lab results, editing a submitted ticket.

Full problem definition, objectives and use-case table: [docs/01_problem_definition.md](docs/01_problem_definition.md).

---

## 2. Approach

The core idea is that **the model only interprets; code decides and acts.**

| Concern | Who handles it | Why |
|---|---|---|
| Understanding free text (intent, details, corrections) | **NLU**: rule-based by default, or Claude with structured outputs | Turning messy language into structured data is where an LLM helps most |
| Deciding what to ask, validating values, confirming, calling services | **Deterministic dialogue manager** (Python) | "Confirm before acting" and "never claim an action you didn't take" must be guaranteed, not hoped for, and must be testable |
| Facts (visits, doctors, ticket IDs, statuses) | **Mock services only** | The assistant can only state what a service returned |
| Wording of replies | **Templates** filled with validated state and service results | No generated text can introduce an invented fact |

The main design elements:

- **Frame-based dialogue state with a dependency graph.** Each detail is a slot. Derived values (the matched visit, its doctor, the complaint category and priority) record what they depend on. When the user corrects a slot, everything downstream is cleared and re-derived on the same turn. For example, a new visit date forces a fresh visit lookup and a re-check of the doctor the patient named.
- **Context-aware understanding.** The NLU is told which question was just asked, so short answers like "Friday", "email" or "the second one" are understood.
- **Confirmation gate.** Tickets are created only on an explicit "yes" to a complete summary. Any change after the summary needs a new confirmation, and a second "yes" never creates a duplicate.
- **Guardrails before NLU.** Emergencies in the present tense stop the flow and point to emergency care. A past emergency described in a complaint raises it to high priority. Requests for medical advice are declined.
- **Policy-driven classification and retrieval.** Category, priority, routing team and working-day deadline come from a sample policy file, and policy answers are quoted verbatim with a section citation.

---

## 3. Solution

### Architecture

```mermaid
flowchart LR
    U([Patient]) --> UI[Streamlit app / CLI]
    UI --> DM[Dialogue Manager]
    DM -->|1. check| G[Guardrails]
    DM -->|2. parse| NLU{{NLU: rule-based or Claude}}
    DM -->|3. update| ST[(Dialogue state + dependency graph)]
    DM -->|4. lookup| REC[(Mock hospital records)]
    DM -->|4. classify| CLF[Policy classifier]
    DM -->|4. retrieve| KB[(Complaint policy FAQ)]
    DM -->|5. create ticket after 'yes'| TIX[(Mock ticketing system)]
    DM -->|6. reply| T[Templates]
    T --> UI
```

One turn goes **guardrails → NLU → update state (with invalidation) → validate and look up → ask the next question, show the summary, or act → templated reply**. Every turn is logged with the NLU output, the service calls and their real results, and the latency.

Detailed diagrams (sequence, component, state machine, dependency graph), module interfaces and the technology decision table: [docs/02_architecture.md](docs/02_architecture.md).

### Features

| Capability | Example |
|---|---|
| Several details from one message | *"I'm P1002, ortho on 5 Dec, Dr Gupta was rude. I want an investigation, email me."* fills 7 slots at once |
| Targeted questions for missing details | asks only for the outcome and the contact channel when those are missing |
| Validation against records and policy | unknown patient ID, future date, visit older than 90 days, no visit on that date (recent visits are listed) |
| Corrections with re-checking | *"Actually it was Friday the 4th, not the 6th"* → new lookup → "I couldn't find a visit with Dr. Nair on Fri 04 Dec… records show Dr. Rakesh Rao. Is this the visit?" |
| Ambiguity resolution | two visits on 3 Dec → numbered list → *"the cardiology one"* |
| Classification and routing | category, secondary categories, priority, team, target date in working days |
| Confirmation before acting | full summary → *"yes"* → ticket `CMP-20261208-0001` |
| Honest failure reporting | ticketing outage → "your complaint has NOT been submitted… reply 'yes' to retry"; no duplicates |
| Ticket status with privacy | status shown only if the patient ID matches the ticket |
| Policy questions with citations | "…high priority within 2 working days… [Source: Complaint Policy POL-1]" |
| Safety | "I have chest pain right now" → call 112; "which tablet should I take?" → declined |

### Example conversation (correction flow, real output)

```text
You: I'm P1005. On 6 Dec Dr Nair kept me waiting for 3 hours.
Bot: Thanks, Neha. I found your visit: Sun 06 Dec 2026: General Medicine with Dr. Priya Nair (OPD, V5011).
     I've noted your complaint and classified it as 'Waiting time / delays' (low priority).
     What outcome would you like? ...

You: Actually it was Friday the 4th, not the 6th
Bot: Updated visit date: Sun 06 Dec 2026 -> Fri 04 Dec 2026.
     I couldn't find a visit with Dr. Nair on Fri 04 Dec 2026. Our records show this on that date:
       - Fri 04 Dec 2026: General Medicine with Dr. Rakesh Rao (OPD, V5012)
     Is this the visit you mean? (reply 'yes', or correct the date or doctor)

You: yes, that one
Bot: Thanks, Neha. I found your visit: Fri 04 Dec 2026: General Medicine with Dr. Rakesh Rao (OPD, V5012).
     Note: your description still mentions Dr. Nair. Tell me if you'd like to update it.
     What outcome would you like? ...
```

All transcripts, including the tool calls made on each turn: [transcripts/](transcripts).

---

## 4. How to run

**Requirements:** Python 3.10 or newer. No API key is needed for the default mode.

```bash
git clone https://github.com/rohit-r-soni/bits-sem3-convAI.git
cd bits-sem3-convAI

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # optional; defaults work offline
```

> The synthetic visits are dated Nov–Dec 2026. `.env.example` sets `ASSISTANT_TODAY=2026-12-08`, so relative dates like "last Friday" and the 90-day window behave the same on any machine. Copy it to `.env` to use it.

### Web chat (recommended for demos)

```bash
streamlit run app.py
```

Open http://localhost:8501. The sidebar shows the live dialogue state, the ticket store, and buttons that make the next records or ticketing call fail. Each assistant message has a *"What happened this turn"* panel showing the NLU output, service calls and latency.

### Terminal chat

```bash
python -m complaint_assistant.cli --debug
```

`--debug` prints the NLU result, the service calls and the events for every turn. Commands: `/state`, `/tickets`, `/fail-next tickets` (or `records`), `/reset`, `/quit`.

### Optional: Claude NLU backend

```bash
ant auth login                       # or: export ANTHROPIC_API_KEY=...
NLU_BACKEND=llm streamlit run app.py # or: python -m complaint_assistant.cli --nlu llm
```

Model and effort are set with `LLM_MODEL` (default `claude-opus-5-5`) and `LLM_EFFORT` (default `low`). If the API call fails or the model declines, that turn falls back to the rule-based NLU automatically.

### Test data to try

| Patient ID | What it demonstrates |
|---|---|
| `P1001` | two visits on **3 Dec** (ambiguity); pharmacy visit on 4 Dec |
| `P1002` | orthopaedics visit with Dr. Gupta on 5 Dec (one-shot complaint) |
| `P1003` | owns existing ticket **`CMP-20261130-0001`** (status check) |
| `P1004` | cardiology visit on 2 Dec ("last Wednesday") |
| `P1005` | visits on 4 Dec (Dr. Rakesh Rao) and 6 Dec (Dr. Priya Nair): correction demo |
| `P1006` | visit on 1 Aug (outside the 90-day complaint window) |
| `P9999` | does not exist (no-record handling) |

---

## 5. How to test

```bash
pytest                               # 53 tests: unit tests per module + 12 end-to-end scenarios
python scripts/run_scenarios.py      # regenerates transcripts/*.md and docs/test_results.md
python scripts/eval_nlu.py           # held-out NLU accuracy -> docs/nlu_eval_rule.md
python scripts/eval_nlu.py --nlu llm # same set with the Claude backend (needs credentials)
```

| Test suite | Covers |
|---|---|
| `tests/test_dates.py` | 14 date expressions, "not the 6th" corrections, invalid dates, numbers that are not dates |
| `tests/test_nlu.py` | multi-slot extraction, context-dependent short answers, correction detection, intents, classifier |
| `tests/test_services.py` | visit filtering, ambiguous doctor names, failure injection, ticket persistence and IDs, working-day deadlines, policy retrieval |
| `tests/test_dialogue.py` | dependency invalidation, confirmation gate, re-confirmation after changes, records outage, restart, persistence, guardrails |
| `tests/test_llm_nlu.py` | Claude output normalisation and fallback on errors or refusals (fake client: no network, no key) |
| `tests/test_scenarios.py` | the 5 use cases and 7 negative/edge scenarios in [`scenarios/scenarios.json`](scenarios/scenarios.json), checked turn by turn |

The scenarios are defined once in `scenarios/scenarios.json` and used by both the tests and the transcript/report generator, so the tests, transcripts and results tables always agree.

### Results (rule-based NLU, date fixed to 2026-12-08)

| Metric | Result |
|---|---|
| Use-case task success | **5/5** |
| All scenarios, including negative/edge | **12/12** (153 turn-level checks) |
| Tickets created exactly as expected | 12/12 scenarios; no ticket without confirmation, no duplicate on retry |
| **Held-out NLU field accuracy** (25 unseen phrasings) | **80%** (18/25 cases fully correct) |
| Turn latency (225 turns, 5 runs) | mean 0.16 ms, p95 0.50 ms |

The scenario results come from scenarios that were used during development. The **held-out** figure is the honest estimate of how well the rule-based NLU handles new phrasing. Full tables: [docs/test_results.md](docs/test_results.md), [docs/nlu_eval_rule.md](docs/nlu_eval_rule.md).

### Known limitations

- The rule-based NLU misses some phrasings: "Tuesday last week", "Dr Iyer not Dr Rao", complaints with no keyword such as "barely looked at my rash", and casual commands like "start from scratch". The Claude backend is meant to close these gaps.
- The classifier is keyword-based, and identity is checked by patient ID only (no authentication).
- A submitted ticket cannot be edited from the chat. English only. Single-process JSON storage.

More detail, plus the defects found and fixed during development: [docs/03_testing.md](docs/03_testing.md).

---

## 6. Repository structure

```
complaint_assistant/
  guardrails.py          emergency / medical-advice detection (runs before NLU)
  nlu/
    dates.py             free-text date normalisation
    lexicon.py           department / outcome / contact-channel lexicons
    classifier.py        policy-driven category + priority classifier
    rule_nlu.py          deterministic intent + slot extraction (default)
    llm_nlu.py           Claude structured-output NLU with rule fallback
  dialogue/
    state.py             complaint frame, stages, slot dependency graph
    manager.py           turn policy: validate, look up, confirm, act, report
  services/
    records.py           mock hospital records (lookup)
    tickets.py           mock ticketing system (write, JSON persistence, failure injection)
    policy.py            complaint policy + FAQ retrieval with citations
  responses.py           reply templates
  session.py             session persistence + per-turn JSONL logs
  assistant.py           wires all components together
  cli.py                 terminal interface
  scenario_runner.py     runs scripted scenarios and checks expectations
app.py                   Streamlit web interface
data/                    synthetic hospital data, sample complaint policy, seed ticket
scenarios/               scenario specs (5 use cases + 7 negative) and held-out NLU set
scripts/                 transcript/result generation, NLU evaluation
tests/                   pytest suite
docs/                    problem definition, architecture, testing, contribution matrix, Phase II plan
transcripts/             generated conversation transcripts
runtime/                 created at run time (tickets, sessions, logs); git-ignored
```

## 7. Documentation

1. [Problem definition & use cases](docs/01_problem_definition.md)
2. [Architecture & design](docs/02_architecture.md)
3. [Testing, results & limitations](docs/03_testing.md) · [generated results](docs/test_results.md) · [held-out NLU evaluation](docs/nlu_eval_rule.md)
4. [Contribution matrix](docs/04_contribution_matrix.md)
5. [Phase II plan](docs/05_phase2_plan.md)

## AI assistance disclosure

Parts of this repository's initial scaffold were generated with an AI coding assistant (Claude). The team has reviewed, run, modified and tested the code; each member owns and can explain their module. Details are in the technical report.
