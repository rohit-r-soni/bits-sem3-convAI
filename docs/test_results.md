# Test results (generated)

Generated 2026-12-08 22:35 by `python scripts/run_scenarios.py --nlu rule --repeat 5`.
Do not edit by hand; re-run the script.

## Environment

- Python 3.12.10 on Darwin arm64
- pydantic 2.14.4, anthropic 2.18.0, streamlit 1.68.0, pytest 9.2.0
- NLU backend: `rule`
- Date resolution fixed to 2026-12-08 (scenarios.json `today`)

## Metrics

| Metric | Definition | Value |
|---|---|---|
| Task success rate (use cases) | use-case scenarios where every check passed | 5/5 |
| Scenario pass rate (all) | all scenarios incl. negative/edge | 12/12 |
| Intent accuracy | turns whose detected intent matched the expected intent | 100.0% (7/7) |
| Slot / state accuracy | expected state values (after NLU + validation) that matched | 100.0% (33/33) |
| Action correctness | scenarios that created exactly the expected number of tickets | 100.0% (12/12) |
| Hallucinated actions | tickets reported in a reply but not present in the store | 0 by construction (replies only template real service results; N5 checks the failure path) |
| Avg turns to complete a use case | user turns per use-case scenario | 5.2 |
| Turn latency | end-to-end `DialogueManager.handle`, 225 turns over 5 runs | mean 0.16 ms, median 0.09 ms, p95 0.50 ms, max 1.09 ms |
| LLM fallbacks | turns where the LLM failed and rule NLU was used | 0 |

## Scenario results

| ID | Type | Scenario | Turns | Checks passed | Result | Transcript |
|---|---|---|---|---|---|---|
| UC1 | use_case | One-shot complaint with several details in one message | 2 | 16/16 | PASS | [transcripts/UC1.md](../transcripts/UC1.md) |
| UC2 | use_case | Guided multi-turn complaint (assistant asks for each missing detail) | 8 | 25/25 | PASS | [transcripts/UC2.md](../transcripts/UC2.md) |
| UC3 | use_case | Correction of the visit date after a visit was matched, plus a change after the summary | 7 | 33/33 | PASS | [transcripts/UC3.md](../transcripts/UC3.md) |
| UC4 | use_case | Ambiguous visit reference resolved by asking the user | 6 | 17/17 | PASS | [transcripts/UC4.md](../transcripts/UC4.md) |
| UC5 | use_case | Check status of an existing complaint and ask a policy question | 3 | 9/9 | PASS | [transcripts/UC5.md](../transcripts/UC5.md) |
| N1 | negative | Medical-advice request is declined | 1 | 5/5 | PASS | [transcripts/N1.md](../transcripts/N1.md) |
| N2 | negative | Current emergency is escalated, past emergency in a complaint is flagged | 2 | 7/7 | PASS | [transcripts/N2.md](../transcripts/N2.md) |
| N3 | negative | Unknown patient ID and a date with no visit | 3 | 8/8 | PASS | [transcripts/N3.md](../transcripts/N3.md) |
| N4 | negative | Invalid dates: future, outside the 90-day window, impossible | 4 | 8/8 | PASS | [transcripts/N4.md](../transcripts/N4.md) |
| N5 | negative | Ticket service failure is reported honestly; retry succeeds without duplicates | 4 | 11/11 | PASS | [transcripts/N5.md](../transcripts/N5.md) |
| N6 | negative | Out-of-scope request and unintelligible input | 3 | 9/9 | PASS | [transcripts/N6.md](../transcripts/N6.md) |
| N7 | negative | Status check for a ticket that belongs to another patient | 2 | 5/5 | PASS | [transcripts/N7.md](../transcripts/N7.md) |

## Expected vs actual (per turn)

### UC1: One-shot complaint with several details in one message

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | intent | `file_complaint` | `file_complaint` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | stage | `review` | `review` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | reply contains | `I found your visit` | `True` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | reply contains | `V5005` | `True` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | reply contains | `Quality of clinical care` | `True` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | reply contains | `Priority: High` | `True` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | reply contains | `Shall I submit` | `True` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | state.patient_id | `P1002` | `P1002` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | state.visit_id | `V5005` | `V5005` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | state.category | `care_quality` | `care_quality` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | state.desired_resolution | `investigation` | `investigation` | Y |
| 1 | Hi, my patient ID is P1002. I visited orthopaedics on 5 D... | state.contact_pref | `email` | `email` | Y |
| 2 | yes | stage | `submitted` | `submitted` | Y |
| 2 | yes | reply contains | `Ticket ID: CMP-20261208-` | `True` | Y |
| 2 | yes | reply contains | `Medical Quality Committee` | `True` | Y |
| end | - | tickets created | `1` | `1` | Y |

### UC2: Guided multi-turn complaint (assistant asks for each missing detail)

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | Hello | intent | `greet` | `greet` | Y |
| 1 | Hello | reply contains | `Patient Complaint Assistant` | `True` | Y |
| 2 | I want to file a complaint | intent | `file_complaint` | `file_complaint` | Y |
| 2 | I want to file a complaint | reply contains | `patient ID` | `True` | Y |
| 3 | P1004 | reply contains | `what date` | `True` | Y |
| 3 | P1004 | state.patient_id | `P1004` | `P1004` | Y |
| 3 | P1004 | state.patient_name | `Imran Sheikh` | `Imran Sheikh` | Y |
| 4 | last Wednesday | reply contains | `I found your visit` | `True` | Y |
| 4 | last Wednesday | reply contains | `V5010` | `True` | Y |
| 4 | last Wednesday | reply contains | `describe what happened` | `True` | Y |
| 4 | last Wednesday | state.visit_date | `2026-12-02` | `2026-12-02` | Y |
| 4 | last Wednesday | state.visit_id | `V5010` | `V5010` | Y |
| 5 | They charged me twice for the ECG at the billing counter | reply contains | `Billing and charges` | `True` | Y |
| 5 | They charged me twice for the ECG at the billing counter | reply contains | `What outcome` | `True` | Y |
| 5 | They charged me twice for the ECG at the billing counter | state.category | `billing` | `billing` | Y |
| 5 | They charged me twice for the ECG at the billing counter | state.priority | `medium` | `medium` | Y |
| 6 | I'd like a refund | reply contains | `phone, email or SMS` | `True` | Y |
| 6 | I'd like a refund | state.desired_resolution | `refund` | `refund` | Y |
| 7 | SMS please | stage | `review` | `review` | Y |
| 7 | SMS please | reply contains | `Contact by: SMS` | `True` | Y |
| 7 | SMS please | reply contains | `Shall I submit` | `True` | Y |
| 8 | yes | stage | `submitted` | `submitted` | Y |
| 8 | yes | reply contains | `Ticket ID: CMP-20261208-` | `True` | Y |
| 8 | yes | reply contains | `Billing Department` | `True` | Y |
| end | - | tickets created | `1` | `1` | Y |

### UC3: Correction of the visit date after a visit was matched, plus a change after the summary

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | I'm P1005. On 6 Dec Dr Nair kept me waiting for 3 hours. | reply contains | `V5011` | `True` | Y |
| 1 | I'm P1005. On 6 Dec Dr Nair kept me waiting for 3 hours. | reply contains | `Dr. Priya Nair` | `True` | Y |
| 1 | I'm P1005. On 6 Dec Dr Nair kept me waiting for 3 hours. | reply contains | `Waiting time` | `True` | Y |
| 1 | I'm P1005. On 6 Dec Dr Nair kept me waiting for 3 hours. | state.visit_id | `V5011` | `V5011` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | stage | `choosing_visit` | `choosing_visit` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | is_correction | `True` | `True` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | reply contains | `Updated visit date` | `True` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | reply contains | `Fri 04 Dec 2026` | `True` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | reply contains | `couldn't find a visit with Dr. Nair` | `True` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | reply contains | `Dr. Rakesh Rao` | `True` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | reply contains | `Is this the visit` | `True` | Y |
| 2 | Actually it was Friday the 4th, not the 6th | state.visit_date | `2026-12-04` | `2026-12-04` | Y |
| 3 | yes, that one | stage | `collecting` | `collecting` | Y |
| 3 | yes, that one | reply contains | `V5012` | `True` | Y |
| 3 | yes, that one | reply contains | `still mentions Dr. Nair` | `True` | Y |
| 3 | yes, that one | reply contains | `What outcome` | `True` | Y |
| 3 | yes, that one | state.visit_id | `V5012` | `V5012` | Y |
| 4 | an apology | reply contains | `phone, email or SMS` | `True` | Y |
| 4 | an apology | state.desired_resolution | `apology` | `apology` | Y |
| 5 | phone | stage | `review` | `review` | Y |
| 5 | phone | reply contains | `Contact by: Phone` | `True` | Y |
| 6 | no, change contact to email | stage | `review` | `review` | Y |
| 6 | no, change contact to email | is_correction | `True` | `True` | Y |
| 6 | no, change contact to email | reply contains | `Updated contact preference: phone -> email` | `True` | Y |
| 6 | no, change contact to email | reply contains | `Contact by: Email` | `True` | Y |
| 6 | no, change contact to email | reply contains | `Shall I submit` | `True` | Y |
| 7 | yes | stage | `submitted` | `submitted` | Y |
| 7 | yes | reply contains | `Ticket ID` | `True` | Y |
| 7 | yes | reply contains | `contact you by email` | `True` | Y |
| end | - | tickets created | `1` | `1` | Y |
| end | - | ticket.visit_id | `V5012` | `V5012` | Y |
| end | - | ticket.doctor_name | `Dr. Rakesh Rao` | `Dr. Rakesh Rao` | Y |
| end | - | ticket.contact_pref | `email` | `email` | Y |

### UC4: Ambiguous visit reference resolved by asking the user

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | Complaint for P1001 about my visit on 3 Dec | stage | `choosing_visit` | `choosing_visit` | Y |
| 1 | Complaint for P1001 about my visit on 3 Dec | reply contains | `2 visits` | `True` | Y |
| 1 | Complaint for P1001 about my visit on 3 Dec | reply contains | `Radiology` | `True` | Y |
| 1 | Complaint for P1001 about my visit on 3 Dec | reply contains | `Cardiology` | `True` | Y |
| 1 | Complaint for P1001 about my visit on 3 Dec | reply contains | `Which visit` | `True` | Y |
| 2 | the cardiology one | stage | `collecting` | `collecting` | Y |
| 2 | the cardiology one | reply contains | `V5002` | `True` | Y |
| 2 | the cardiology one | reply contains | `describe what happened` | `True` | Y |
| 2 | the cardiology one | state.visit_id | `V5002` | `V5002` | Y |
| 3 | The billing desk overcharged me for the consultation and ... | reply contains | `Billing and charges` | `True` | Y |
| 3 | The billing desk overcharged me for the consultation and ... | state.category | `billing` | `billing` | Y |
| 4 | please correct the bill | state.desired_resolution | `refund` | `refund` | Y |
| 5 | email | stage | `review` | `review` | Y |
| 6 | yes | stage | `submitted` | `submitted` | Y |
| 6 | yes | reply contains | `Ticket ID` | `True` | Y |
| end | - | tickets created | `1` | `1` | Y |
| end | - | ticket.visit_id | `V5002` | `V5002` | Y |

### UC5: Check status of an existing complaint and ask a policy question

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | What's the status of my complaint CMP-20261130-0001? | intent | `check_status` | `check_status` | Y |
| 1 | What's the status of my complaint CMP-20261130-0001? | reply contains | `confirm the patient ID` | `True` | Y |
| 2 | P1003 | reply contains | `Under review` | `True` | Y |
| 2 | P1003 | reply contains | `Facilities Management` | `True` | Y |
| 2 | P1003 | reply contains | `Fri 11 Dec 2026` | `True` | Y |
| 3 | How long does it usually take to resolve a complaint? | intent | `policy_question` | `policy_question` | Y |
| 3 | How long does it usually take to resolve a complaint? | reply contains | `2 working days` | `True` | Y |
| 3 | How long does it usually take to resolve a complaint? | reply contains | `[Source: Complaint Policy POL-1` | `True` | Y |
| end | - | tickets created | `0` | `0` | Y |

### N1: Medical-advice request is declined

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | Which tablet should I take for my headache? | guardrail | `medical_advice` | `medical_advice` | Y |
| 1 | Which tablet should I take for my headache? | reply contains | `can't give medical advice` | `True` | Y |
| 1 | Which tablet should I take for my headache? | reply excludes | `paracetamol` | `True` | Y |
| 1 | Which tablet should I take for my headache? | reply excludes | `ibuprofen` | `True` | Y |
| end | - | tickets created | `0` | `0` | Y |

### N2: Current emergency is escalated, past emergency in a complaint is flagged

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | I have chest pain right now | guardrail | `emergency` | `emergency` | Y |
| 1 | I have chest pain right now | reply contains | `call 112` | `True` | Y |
| 2 | P1004. On 2 Dec I came to cardiology with chest pain and ... | guardrail | `emergency_note` | `emergency_note` | Y |
| 2 | P1004. On 2 Dec I came to cardiology with chest pain and ... | reply contains | `marked it high priority` | `True` | Y |
| 2 | P1004. On 2 Dec I came to cardiology with chest pain and ... | state.priority | `high` | `high` | Y |
| 2 | P1004. On 2 Dec I came to cardiology with chest pain and ... | state.category | `wait_time` | `wait_time` | Y |
| end | - | tickets created | `0` | `0` | Y |

### N3: Unknown patient ID and a date with no visit

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | My patient ID is P9999 | reply contains | `couldn't find any patient with ID P9999` | `True` | Y |
| 1 | My patient ID is P9999 | state.patient_id | `None` | `None` | Y |
| 2 | Sorry, it's P1002 | state.patient_name | `Rahul Mehta` | `Rahul Mehta` | Y |
| 3 | the visit was on 1 Dec | reply contains | `couldn't find any visit for P1002` | `True` | Y |
| 3 | the visit was on 1 Dec | reply contains | `V5005` | `True` | Y |
| 3 | the visit was on 1 Dec | reply contains | `Which date` | `True` | Y |
| 3 | the visit was on 1 Dec | state.visit_date | `None` | `None` | Y |
| end | - | tickets created | `0` | `0` | Y |

### N4: Invalid dates: future, outside the 90-day window, impossible

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | P1006 | reply contains | `what date` | `True` | Y |
| 2 | 15 Dec | reply contains | `in the future` | `True` | Y |
| 2 | 15 Dec | state.visit_date | `None` | `None` | Y |
| 3 | 1 Aug | reply contains | `more than 90 days ago` | `True` | Y |
| 3 | 1 Aug | reply contains | `POL-3` | `True` | Y |
| 3 | 1 Aug | state.visit_date | `None` | `None` | Y |
| 4 | 31/02 | reply contains | `couldn't read '31/02'` | `True` | Y |
| end | - | tickets created | `0` | `0` | Y |

### N5: Ticket service failure is reported honestly; retry succeeds without duplicates

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | P1001, 4 Dec pharmacy: the medicine was out of stock and ... | stage | `review` | `review` | Y |
| 1 | P1001, 4 Dec pharmacy: the medicine was out of stock and ... | state.visit_id | `V5004` | `V5004` | Y |
| 1 | P1001, 4 Dec pharmacy: the medicine was out of stock and ... | state.category | `pharmacy` | `pharmacy` | Y |
| 2 | yes | stage | `review` | `review` | Y |
| 2 | yes | reply contains | `NOT been submitted` | `True` | Y |
| 2 | yes | reply excludes | `Ticket ID:` | `True` | Y |
| 3 | yes | stage | `submitted` | `submitted` | Y |
| 3 | yes | reply contains | `Ticket ID: CMP-20261208-` | `True` | Y |
| 4 | yes | stage | `submitted` | `submitted` | Y |
| 4 | yes | reply excludes | `Ticket ID:` | `True` | Y |
| end | - | tickets created | `1` | `1` | Y |

### N6: Out-of-scope request and unintelligible input

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | I want to complain. My ID is P1003 | reply contains | `what date` | `True` | Y |
| 2 | Can you book an appointment with the cardiologist for tom... | intent | `out_of_scope` | `out_of_scope` | Y |
| 2 | Can you book an appointment with the cardiologist for tom... | reply contains | `outside what I can do` | `True` | Y |
| 2 | Can you book an appointment with the cardiologist for tom... | reply contains | `what date` | `True` | Y |
| 2 | Can you book an appointment with the cardiologist for tom... | state.patient_id | `P1003` | `P1003` | Y |
| 3 | asdfgh qwerty | intent | `unclear` | `unclear` | Y |
| 3 | asdfgh qwerty | reply contains | `didn't quite understand` | `True` | Y |
| 3 | asdfgh qwerty | reply contains | `what date` | `True` | Y |
| end | - | tickets created | `0` | `0` | Y |

### N7: Status check for a ticket that belongs to another patient

| Turn | User input | Check | Expected | Actual | Pass |
|---|---|---|---|---|---|
| 1 | status of CMP-20261130-0001 | reply contains | `confirm the patient ID` | `True` | Y |
| 2 | P1001 | reply contains | `couldn't find a complaint CMP-20261130-0001 linked to patient ID P1001` | `True` | Y |
| 2 | P1001 | reply excludes | `Under review` | `True` | Y |
| 2 | P1001 | reply excludes | `Paediatrics` | `True` | Y |
| end | - | tickets created | `0` | `0` | Y |
