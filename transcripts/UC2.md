# UC2: Guided multi-turn complaint (assistant asks for each missing detail)

**Goal:** User starts vaguely; assistant asks targeted questions one at a time and validates each answer  
**NLU backend:** rule  
**Result:** PASS (25/25 checks)

### Turn 1

**User:** Hello

**Assistant:**

```text
Hello! I'm the Patient Complaint Assistant. I can record a complaint about a hospital visit, check the status of an existing complaint, or explain how complaints are handled. What would you like to do?
```

- intent: `greet` (source: rule)
- stage after turn: `collecting`; latency 0.05 ms
- checks: 2/2 passed

### Turn 2

**User:** I want to file a complaint

**Assistant:**

```text
Could you share your patient ID? It starts with P followed by 4 digits (for example P1234) and is printed on your OPD card.
```

- intent: `file_complaint` (source: rule)
- stage after turn: `collecting`; latency 0.12 ms
- checks: 2/2 passed

### Turn 3

**User:** P1004

**Assistant:**

```text
On what date was the visit you want to complain about? (e.g. '3 Dec' or 'last Friday')
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"patient_id": "P1004"}`
- tool call: `records.get_patient({"patient_id": "P1004"})` -> `{"found": true}`
- stage after turn: `collecting`; latency 0.05 ms
- checks: 3/3 passed

### Turn 4

**User:** last Wednesday

**Assistant:**

```text
Thanks, Imran. I found your visit: Wed 02 Dec 2026: Cardiology with Dr. Meera Iyer (OPD, V5010).

Please describe what happened during the visit, in your own words.
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"visit_date": "2026-12-02"}`
- tool call: `records.find_visits({"patient_id": "P1004", "visit_date": "2026-12-02", "department": null, "doctor_name": null})` -> `{"visit_ids": ["V5010"]}`
- stage after turn: `collecting`; latency 0.08 ms
- checks: 5/5 passed

### Turn 5

**User:** They charged me twice for the ECG at the billing counter

**Assistant:**

```text
I've noted your complaint and classified it as 'Billing and charges' (medium priority).

What outcome would you like? You can choose: an apology, a refund / billing correction, a call back from Patient Relations, a formal investigation, or just record the complaint.
```

- intent: `file_complaint` (source: rule)
- extracted slots: `{"complaint_text": "They charged me twice for the ECG at the billing counter"}`
- tool call: `classifier.classify({"text": "They charged me twice for the ECG at the billing counter"})` -> `{"category": "billing", "secondary": [], "priority": "medium", "matched": {"billing": ["billing", "charged"]}}`
- stage after turn: `collecting`; latency 0.27 ms
- checks: 4/4 passed

### Turn 6

**User:** I'd like a refund

**Assistant:**

```text
How should the Patient Relations team contact you: phone, email or SMS?
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"desired_resolution": "refund"}`
- stage after turn: `collecting`; latency 0.06 ms
- checks: 2/2 passed

### Turn 7

**User:** SMS please

**Assistant:**

```text
Here is your complaint summary:
  - Patient: P1004 (Imran Sheikh)
  - Visit: V5010 on Wed 02 Dec 2026, Cardiology with Dr. Meera Iyer
  - Complaint: "They charged me twice for the ECG at the billing counter"
  - Category: Billing and charges (auto-classified)
  - Priority: Medium (target response within 5 working days)
  - Routed to: Billing Department
  - Outcome requested: Refund / billing correction
  - Contact by: SMS
Shall I submit this complaint? Reply 'yes' to submit, or tell me what to change.
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"contact_pref": "sms"}`
- stage after turn: `review`; latency 0.05 ms
- checks: 3/3 passed

### Turn 8

**User:** yes

**Assistant:**

```text
Your complaint has been registered. Ticket ID: CMP-20261208-0001
  - Status: Registered
  - Assigned to: Billing Department
  - Priority: Medium; target response by Tue 15 Dec 2026
  - We will contact you by SMS.
Please keep the ticket ID for future reference. Is there anything else I can help with?
```

- intent: `confirm` (source: rule)
- tool call: `tickets.create_ticket({"patient_id": "P1004", "visit_id": "V5010"})` -> `{"ticket_id": "CMP-20261208-0001", "status": "Registered"}`
- stage after turn: `submitted`; latency 0.3 ms
- checks: 3/3 passed

### Final checks
- tickets created: expected `1`, actual `1`: PASS
