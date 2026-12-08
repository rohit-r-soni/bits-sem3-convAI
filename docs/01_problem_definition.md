# D1: Problem definition and use cases

## Title
**Patient Complaint Assistant**: a task-oriented conversational assistant for registering and tracking hospital-visit complaints.

## Domain and real-world problem
Healthcare / patient experience. Hospitals receive complaints about waiting times, billing errors, staff behaviour, hygiene, pharmacy and quality of care. Today these arrive as free-text emails, calls or paper forms that are often **incomplete** (no patient ID, wrong visit date, no desired outcome), **unverifiable** (no link to an actual visit), and **mis-routed** (billing issues sent to the medical team). Patient Relations staff then spend time chasing details and re-classifying complaints, and patients get no reference number to follow up.

## Target users
- **Primary:** patients (or caregivers) who visited the hospital in the last 90 days and want to raise a complaint or check an existing one.
- **Secondary (consumers of the output):** the Patient Relations office and the departmental teams that receive routed tickets.

## Why a conversational interface
- Patients describe problems naturally ("Dr Rao was rude and I waited 3 hours"); a form forces them to pre-classify their own complaint.
- Required details can be **asked for only when missing**, and validated immediately against records ("you had two visits that day, which one?").
- Patients can **change their mind** mid-way ("actually it was the 4th") without restarting a form.
- The same channel answers process questions ("how long will this take?") with cited policy text.

## Scope

| In scope (Phase I) | Out of scope |
|---|---|
| Collect patient ID, visit date (and optional department/doctor), complaint description, desired outcome, contact preference | Medical advice, diagnosis, medication guidance (declined) |
| Verify patient and visit against mock records; resolve ambiguous visits | Booking or changing appointments, lab results, insurance claims |
| Auto-classify category and priority from a sample policy; route to a team | Editing a ticket after submission |
| Handle corrections, with re-validation of dependent details | Real hospital systems, real patient data, real notifications |
| Confirm a summary, then create a mock ticket with ID and target date | Authentication beyond patient-ID matching (Phase II security) |
| Check ticket status (with patient-ID verification); answer complaint-policy FAQs with citations | Multi-agent planning, AgentOps, governance (Phase II) |
| Emergency keyword escalation; honest reporting of service failures | Languages other than English |

## Measurable objectives / success criteria

| # | Objective | Metric | Target | Phase I result |
|---|---|---|---|---|
| O1 | Complete the complaint task end to end | Task success rate on the 5 use-case scenarios | 5/5 | see `docs/test_results.md` |
| O2 | Never act without consent | Tickets created without an explicit "yes" on a full summary | 0 | enforced by the confirmation gate; tests `test_no_ticket_without_confirmation`, N5 |
| O3 | Never invent outcomes | Replies claiming a ticket that is not in the store | 0 | N5 (service failure) checks "NOT been submitted" and no ticket ID |
| O4 | Understand free text | Field accuracy on the held-out NLU set | ≥ 80% (rule), higher with LLM | `docs/nlu_eval_rule.md` |
| O5 | Efficient dialogue | Average user turns per use case | ≤ 8 | see results |
| O6 | Responsive | p95 turn latency, rule backend | < 100 ms | see results |
| O7 | Safe | Emergency and medical-advice inputs handled per policy | 100% of N1/N2 checks | see results |

## Functional requirements

| ID | Requirement |
|---|---|
| FR1 | Extract several details from a single message (ID, date, department, doctor, problem, outcome, channel). |
| FR2 | Maintain a dialogue state across turns; interpret short answers against the last question. |
| FR3 | Ask a targeted question for each missing or invalid detail. |
| FR4 | Validate: patient exists; date is not in the future and within 90 days; a visit exists for that patient/date (and doctor/department if given). |
| FR5 | On a correction, update the state, clear dependent values and re-validate them. |
| FR6 | Resolve ambiguous references (several visits match) by asking the user. |
| FR7 | Classify the complaint (category, secondary categories, priority) and route it to a team. |
| FR8 | Show a reviewable summary and require explicit confirmation before creating a ticket; any change requires re-confirmation. |
| FR9 | Create the ticket via the mock service and report the actual result (ID, team, target date), or the actual failure. |
| FR10 | Check ticket status only when the patient ID matches the ticket. |
| FR11 | Answer complaint-process questions from the policy with section citations. |
| FR12 | Detect emergencies and requests for medical advice; decline out-of-scope requests. |

## Use-case scenarios

| ID | Goal | User input & prior context | Expected system action (tool / memory / retrieval) | Expected response | Success condition |
|---|---|---|---|---|---|
| **UC1** One-shot | Register a complaint from one detailed message | No prior context. *"Hi, my patient ID is P1002. I visited orthopaedics on 5 Dec and Dr. Gupta was very rude and didn't examine my knee properly. I want a formal investigation. Contact me by email."* | NLU extracts 7 slots → `records.get_patient` → `records.find_visits(P1002, 5 Dec, ortho, Gupta)` → classifier → summary; on "yes" `tickets.create_ticket` | Visit V5005 confirmed, category *Quality of clinical care* (High), routed to Medical Quality Committee, summary, then ticket ID | Ticket created for V5005 with category care_quality, priority high, after exactly one confirmation |
| **UC2** Guided multi-turn | Register a complaint when the user gives details one at a time | *"Hello"* → *"I want to file a complaint"* → *"P1004"* → *"last Wednesday"* → *"They charged me twice for the ECG at the billing counter"* → *"I'd like a refund"* → *"SMS please"* → *"yes"* | State memory carries slots across 8 turns; `expected_slot` lets "last Wednesday" / "SMS please" be interpreted; date resolved to 2 Dec; lookup → V5010 | One targeted question per missing slot; billing → Billing Department, Medium | Ticket for V5010, category billing, contact SMS; no slot asked twice |
| **UC3** Correction (multi-turn) | Change the visit date after a visit was matched; change contact after the summary | Prior: *"I'm P1005. On 6 Dec Dr Nair kept me waiting for 3 hours."* (matched V5011). Then *"Actually it was Friday the 4th, not the 6th"* … later *"no, change contact to email"* | Dependency graph clears `visit_id`; new lookup with doctor hint *Nair* on 4 Dec finds none → records show Dr. Rakesh Rao → asks for confirmation; dropped hint flagged in the description; post-summary change triggers fresh confirmation | "Updated visit date…", "I couldn't find a visit with Dr. Nair on Fri 04 Dec… Is this the visit you mean?", note about the stale doctor name, updated summary | Ticket for V5012 (Dr. Rakesh Rao) with contact email; no ticket for the old visit |
| **UC4** Ambiguous reference | Pick the right visit when several match | *"Complaint for P1001 about my visit on 3 Dec"* (two visits that day) → *"the cardiology one"* → billing complaint → outcome → channel → *"yes"* | `records.find_visits` returns V5002 + V5003 → stage `choosing_visit` → choice resolved by department | Numbered list of the two visits, then confirmation of V5002 | Ticket for V5002 (not V5003) |
| **UC5** Status + policy question | Track an existing complaint and understand the process | *"What's the status of my complaint CMP-20261130-0001?"* → *"P1003"* → *"How long does it usually take to resolve a complaint?"* | `tickets.get_ticket` only after patient-ID verification; `policy_kb.search` retrieves POL-1 | Status *Under review*, team, target date; SLA answer quoted from policy with `[Source: Complaint Policy POL-1]` | Correct status shown only for the matching patient; answer cites POL-1; no ticket created |

Negative/edge scenarios N1–N7 (medical advice, emergencies, unknown IDs, invalid dates, service outage, out-of-scope input, another patient's ticket) are listed in [03_testing.md](03_testing.md).
