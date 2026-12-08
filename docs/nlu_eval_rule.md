# Held-out NLU evaluation: `rule` backend

Cases: 25 | field accuracy: 40/50 = 80.0% | cases fully correct: 18/25 | mean NLU latency 0.1 ms

| Field | Correct | Accuracy |
|---|---|---|
| category | 5/7 | 71% |
| contact_pref | 2/2 | 100% |
| department | 5/5 | 100% |
| desired_resolution | 3/3 | 100% |
| doctor_name | 1/2 | 50% |
| has_complaint | 6/7 | 86% |
| intent | 11/15 | 73% |
| is_correction | 1/2 | 50% |
| patient_id | 2/2 | 100% |
| ticket_id | 1/1 | 100% |
| visit_date | 3/4 | 75% |

## Errors

| # | Input | Source | Errors |
|---|---|---|---|
| 1 | Patient P1003 here, my kid's paediatric appointment on 1 December was a mess, we sat there for ages | rule | category: expected `wait_time`, got `appointment` |
| 5 | Tuesday last week | rule | visit_date: expected `2026-12-01`, got `2026-12-08` |
| 13 | oops, the doctor was Dr Iyer not Dr Rao | rule | doctor_name: expected `Iyer`, got `Rao`; is_correction: expected `True`, got `False` |
| 16 | Dr Shah barely looked at my rash and sent me off in two minutes | rule | intent: expected `file_complaint`, got `provide_info`; has_complaint: expected `True`, got `False`; category: expected `care_quality`, got `None` |
| 18 | hang on, don't submit yet | rule | intent: expected `deny`, got `unclear` |
| 20 | who gets to see my complaint? | rule | intent: expected `policy_question`, got `file_complaint` |
| 23 | let's start from scratch | rule | intent: expected `restart`, got `unclear` |
