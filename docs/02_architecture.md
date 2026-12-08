# D2: Architecture and design

## 1. High-level architecture

```mermaid
flowchart LR
    U([Patient]) -->|message| UI[Interface<br/>Streamlit app.py / CLI]
    UI --> A[ComplaintAssistant<br/>assistant.py]
    A --> DM[Dialogue Manager<br/>dialogue/manager.py]
    DM -->|1. check| G[Guardrails<br/>guardrails.py]
    DM -->|2. parse| NLU{{NLU backend}}
    NLU --- RN[Rule NLU<br/>rule_nlu.py + dates + lexicon]
    NLU --- LN[Claude NLU<br/>llm_nlu.py<br/>structured outputs]
    LN -.fallback on error.-> RN
    DM -->|3. update| ST[(Dialogue state<br/>frame + stage<br/>dialogue/state.py)]
    DM -->|4. lookup| REC[(Mock records<br/>services/records.py)]
    DM -->|4. classify| CLF[Classifier<br/>nlu/classifier.py]
    DM -->|4. retrieve| KB[(Policy KB<br/>services/policy.py)]
    DM -->|5. write after 'yes'| TIX[(Mock ticketing<br/>services/tickets.py)]
    DM -->|6. reply| RESP[Templates<br/>responses.py]
    A --> SS[(Session store +<br/>JSONL turn logs<br/>session.py)]
    RESP --> UI
```

**Annotations**
- The **LLM is confined to understanding** (text → schema-validated JSON). It never calls services, never chooses the next action and never writes the reply. That is the main defence against invented data and false claims of action.
- The **dialogue manager is deterministic Python**: validation, dialogue policy, confirmation gate and tool calls are testable code.
- **Mock services are the only source of facts**: visit details, doctor names, ticket IDs and statuses in replies all come from service return values.

## 2. User-to-response pipeline (one turn)

```mermaid
sequenceDiagram
    participant U as User
    participant DM as DialogueManager.handle()
    participant G as guardrails.check()
    participant N as NLU.parse()
    participant S as DialogueState
    participant R as Records / Classifier / KB
    participant T as TicketService
    U->>DM: "Actually it was Friday the 4th, not the 6th"
    DM->>G: check(text)
    G-->>DM: None (no emergency / medical advice)
    DM->>N: parse(text, NLUContext(today, expected_slot, stage, frame))
    N-->>DM: NLUResult(intent=provide_info, slots={visit_date: 2026-12-04}, is_correction=True)
    DM->>S: set_slot("visit_date") → clears visit_id, visit_department, visit_doctor_id
    DM->>R: find_visits(P1005, 2026-12-04, doctor="Nair")
    R-->>DM: [] (no match)
    DM->>R: find_visits(P1005, 2026-12-04)
    R-->>DM: [V5012 · Dr. Rakesh Rao]
    DM-->>U: "Updated visit date… I couldn't find a visit with Dr. Nair… Is this the visit you mean?"
    Note over DM,T: Later, only after the summary and an explicit "yes":
    DM->>T: create_ticket(fields)
    T-->>DM: Ticket(CMP-20261208-0001) or ServiceError
    DM-->>U: ticket ID or "NOT been submitted"
```

Processing steps inside `handle()`:

| Step | Component | What happens |
|---|---|---|
| Input preprocessing | `rule_nlu.parse` / `llm_nlu.parse` | whitespace/quote normalisation; IDs, dates, departments, doctor names normalised to canonical forms |
| Guardrails | `guardrails.check` | present-tense emergency → stop and escalate; past emergency → safety flag (high priority); medical advice → decline |
| Intent / slot handling | NLU backend | intent + slots + `is_correction`, interpreted against `expected_slot` |
| Application logic | `DialogueManager._route/_apply/_resolve/_next` | stage-aware routing, slot updates with dependency invalidation, validation, lookups, disambiguation, confirmation gate |
| Retrieval | `PolicyKnowledgeBase.search` | keyword + token-overlap ranking over 6 policy sections; answer quoted verbatim with a section citation |
| State persistence | `SessionStore`, `TurnLogger` | state JSON per session (`runtime/sessions/`), JSONL log per turn (`runtime/logs/`) |
| Response generation | `responses.Responder` | templates filled from state and service results only |

## 3. Component diagram and module interfaces

```mermaid
flowchart TB
    subgraph M1[Member 1: NLU]
      dates[dates.find_date]
      lex[Lexicon]
      clf[ComplaintClassifier]
      rule[RuleBasedNLU.parse]
      llm[ClaudeNLU.parse]
    end
    subgraph M2[Member 2: Dialogue management]
      state[DialogueState / ComplaintFrame<br/>set_slot · missing_slots · dependents_of]
      mgr[DialogueManager.handle]
    end
    subgraph M3[Member 3: Services & data]
      rec[HospitalRecordsService]
      tix[TicketService]
      pol[ComplaintPolicy / PolicyKnowledgeBase]
      data[(data/*.json)]
    end
    subgraph M4[Member 4: Interface, safety, evaluation]
      ui[app.py · cli.py]
      guard[guardrails.check]
      resp[Responder]
      sess[SessionStore · TurnLogger]
      eval[scenario_runner · scripts · tests]
    end
    ui --> mgr
    mgr --> guard & rule & llm & state & rec & tix & pol & clf & resp
    rule --> dates & lex & clf
    llm --> lex & dates
    rec & tix & pol --> data
```

| Module | Public interface | Input → output | Owner |
|---|---|---|---|
| `models.py` | `Intent`, `ExtractedSlots`, `NLUResult`, `Patient`, `Visit`, `Ticket` | shared Pydantic contracts | shared |
| `nlu/dates.py` | `find_date(text, today)` | text → `(date \| None, raw \| None)`; `(None, raw)` = date-like but invalid | M1 |
| `nlu/rule_nlu.py` | `RuleBasedNLU.parse(text, NLUContext)` | text + context → `NLUResult` | M1 |
| `nlu/llm_nlu.py` | `ClaudeNLU.parse(text, NLUContext)` | same contract; falls back to rule NLU on any failure | M1 |
| `nlu/classifier.py` | `ComplaintClassifier.classify(text)` | text → `Classification(category, secondary, priority, matched)` | M1 |
| `dialogue/state.py` | `DialogueState.set_slot(slot, value) → SlotChange`, `missing_slots()`, `dependents_of(slot)` | state mutation with invalidation | M2 |
| `dialogue/manager.py` | `DialogueManager.handle(state, text) → TurnResult` | one turn: reply, stage, NLU result, tool calls, events, latency | M2 |
| `services/records.py` | `get_patient`, `get_visit`, `find_visits(pid, date, dept, doctor)`, `find_doctors` | lookups; raises `ServiceError` when failure is injected | M3 |
| `services/tickets.py` | `create_ticket(fields, today, sla_days) → Ticket`, `get_ticket(id)`, `list_tickets()` | persisted JSON store, atomic writes, failure injection | M3 |
| `services/policy.py` | `ComplaintPolicy`, `PolicyKnowledgeBase.search(q) → [PolicyHit]` | policy config + cited retrieval | M3 |
| `guardrails.py` | `check(text) → GuardResult \| None` | emergency / emergency_note / medical_advice | M4 |
| `responses.py` | `Responder.summary/ticket_created/ticket_status/...` | templates | M4 |
| `assistant.py` | `ComplaintAssistant.respond(state, text) → TurnResult` | composition root + persistence | M4 |
| `app.py`, `cli.py` | UI entry points | | M4 |

## 4. Dialogue state and context design

**Frame (`ComplaintFrame`)**: user-provided slots and derived slots are kept apart:

| User slots | Derived slots (never typed by the user) |
|---|---|
| `patient_id`, `visit_date`, `department_hint`, `doctor_hint`, `complaint_text`, `category_override`, `desired_resolution`, `contact_pref` | `patient_name` (records), `visit_id`, `visit_department`, `visit_doctor_id` (records), `category`, `secondary_categories`, `priority` (classifier/policy), `safety_flag` (guardrail) |

**Dependency graph** (`state.DEPENDENCIES`): when a slot changes, all of its transitive dependents are cleared and re-derived on the same turn:

```mermaid
flowchart LR
  patient_id --> patient_name & visit_id
  visit_date --> visit_id
  department_hint --> visit_id
  doctor_hint --> visit_id
  visit_id --> visit_department & visit_doctor_id
  complaint_text --> category & secondary_categories & priority
  category_override --> category
```

**Stages (dialogue policy)**:

```mermaid
stateDiagram-v2
    [*] --> collecting
    collecting --> choosing_visit: several visits match / hint mismatch
    choosing_visit --> collecting: user picks / gives new date
    collecting --> review: all required slots valid
    review --> collecting: change makes a value invalid
    review --> review: change applied (fresh summary, re-confirm)
    review --> submitted: "yes" and create_ticket OK
    review --> review: "yes" but ServiceError (nothing written)
    collecting --> status_lookup: asks for ticket status
    status_lookup --> collecting: status shown / user moves on (complaint kept)
    submitted --> collecting: new complaint
```

**Context passed to the NLU** (`NLUContext`): today's date, `expected_slot` (the question just asked), stage, current frame, last bot message and offered visits. This lets short answers ("Friday", "email", "the second one") be interpreted, and lets the LLM detect corrections against the current frame.

**Required slots, in the order they are asked:** `patient_id → visit_date → (visit_id via lookup) → complaint_text → desired_resolution → contact_pref`. Slots already supplied are never re-asked.

## 5. Technology decision table

| Decision | Choice | Alternatives considered | Reason / trade-off |
|---|---|---|---|
| Language & runtime | Python 3.10+ | n/a | course requirement; rich NLP ecosystem |
| Dialogue control | Hand-written frame-based manager with dependency graph | LLM agent with tool calling (ReAct); Rasa | Deterministic confirmation and validation are hard requirements ("confirm before any change", "never claim an action not performed"). Code-level control is testable and explainable. Cost: more code, less flexible phrasing. |
| NLU (default) | Rule-based: regex, lexicons, date grammar | spaCy NER; fine-tuned classifier | Offline, zero-cost, deterministic (reproducible tests), ~0.1 ms/turn. Cost: brittle to unseen phrasing (80% field accuracy on the held-out set). |
| NLU (optional) | Claude via Anthropic SDK structured outputs (`client.beta.messages.parse(output_format=LLMExtraction)`), model `claude-opus-5-5`, effort `low` | Local model via Ollama; OpenAI-style JSON mode | Schema-constrained output gives valid JSON with enum-constrained fields. Better robustness to paraphrase and relative dates. Low effort keeps latency and cost down. Server-side refusal fallback enabled; rule NLU fallback on any error. Cost: network latency, API cost, non-determinism (so tests use the rule backend and a fake client). |
| Classification | Keyword rules from the policy file | ML classifier; LLM classification | Routing and SLA must be explainable and auditable ("matched: waited, hours"); no labelled training data exists. |
| Retrieval | Keyword + token-overlap over 6 policy sections, verbatim quote + citation | Embeddings + vector DB | Corpus is tiny; exact quoting avoids paraphrase hallucination. Vector retrieval is planned for Phase II as the policy grows. |
| Response generation | Templates | LLM generation | Guarantees that every fact in a reply comes from state or a service result. Cost: less natural wording. |
| Data / services | JSON files + Python service classes with failure injection | SQLite; FastAPI mocks | Simple, transparent, versionable; failure injection lets the error paths be tested. |
| State persistence | Pydantic model → JSON per session; JSONL turn logs | Redis; DB | Enough for Phase I; logs give per-turn evidence (NLU output, tool calls, latency). |
| UI | Streamlit (+ CLI) | Gradio; React | Fast to build; the sidebar shows state and tool calls live for the demo. |
| Tests | pytest + JSON scenario specs shared with the transcript generator | manual testing | Tests, transcripts and report tables come from one source, so they cannot disagree. |

## 6. Data flow

1. **Synthetic data** (`data/hospital.json`): 8 departments with synonyms, 8 doctors, 6 patients, 14 visits; `data/complaint_policy.json`: 8 categories with keywords and teams, priority rules, working-day SLA, outcome options, 6 FAQ sections; `data/seed_tickets.json`: 1 existing ticket.
2. **Runtime data** (`runtime/`, git-ignored): `tickets.json` (seeded on first run), `sessions/<id>.json`, `logs/<id>.jsonl`.
3. A complaint's data path: user text → NLU slots → frame (validated against `hospital.json`) → classifier (policy keywords) → summary → `tickets.json` record → confirmation reply quoting the stored ticket.
