# UC4: Ambiguous visit reference resolved by asking the user

**Goal:** Two visits match the date; the assistant lists them from the records and lets the user choose  
**NLU backend:** rule  
**Result:** PASS (17/17 checks)

### Turn 1

**User:** Complaint for P1001 about my visit on 3 Dec

**Assistant:**

```text
You had 2 visits on Thu 03 Dec 2026:
  1. Thu 03 Dec 2026: Radiology with Dr. Lata Menon (Diagnostics, V5003)
  2. Thu 03 Dec 2026: Cardiology with Dr. Anil Rao (OPD, V5002)
Which visit is the complaint about? (reply with the number)
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"patient_id": "P1001", "visit_date": "2026-12-03"}`
- tool call: `records.get_patient({"patient_id": "P1001"})` -> `{"found": true}`
- tool call: `records.find_visits({"patient_id": "P1001", "visit_date": "2026-12-03", "department": null, "doctor_name": null})` -> `{"visit_ids": ["V5003", "V5002"]}`
- event: ambiguous visit reference: ['V5003', 'V5002']
- stage after turn: `choosing_visit`; latency 0.2 ms
- checks: 5/5 passed

### Turn 2

**User:** the cardiology one

**Assistant:**

```text
Thanks, Asha. I found your visit: Thu 03 Dec 2026: Cardiology with Dr. Anil Rao (OPD, V5002).

Please describe what happened during the visit, in your own words.
```

- intent: `provide_info` (source: rule)
- event: visit chosen: V5002
- stage after turn: `collecting`; latency 0.1 ms
- checks: 4/4 passed

### Turn 3

**User:** The billing desk overcharged me for the consultation and the cashier was rude when I asked about it

**Assistant:**

```text
I've noted your complaint and classified it as 'Billing and charges' (medium priority).

What outcome would you like? You can choose: an apology, a refund / billing correction, a call back from Patient Relations, a formal investigation, or just record the complaint.
```

- intent: `file_complaint` (source: rule)
- extracted slots: `{"complaint_text": "The billing desk overcharged me for the consultation and the cashier was rude when I asked about it"}`
- tool call: `classifier.classify({"text": "The billing desk overcharged me for the consultation and the cashier was rude when I asked about it"})` -> `{"category": "billing", "secondary": ["staff_behaviour"], "priority": "medium", "matched": {"staff_behaviour": ["rude"], "billing": ["billing", "overcharged"]}}`
- stage after turn: `collecting`; latency 0.49 ms
- checks: 2/2 passed

### Turn 4

**User:** please correct the bill

**Assistant:**

```text
How should the Patient Relations team contact you: phone, email or SMS?
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"desired_resolution": "refund"}`
- stage after turn: `collecting`; latency 0.07 ms
- checks: 1/1 passed

### Turn 5

**User:** email

**Assistant:**

```text
Here is your complaint summary:
  - Patient: P1001 (Asha Verma)
  - Visit: V5002 on Thu 03 Dec 2026, Cardiology with Dr. Anil Rao
  - Complaint: "The billing desk overcharged me for the consultation and the cashier was rude when I asked about it"
  - Category: Billing and charges (auto-classified); also mentions: Staff behaviour
  - Priority: Medium (target response within 5 working days)
  - Routed to: Billing Department
  - Outcome requested: Refund / billing correction
  - Contact by: Email
Shall I submit this complaint? Reply 'yes' to submit, or tell me what to change.
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"contact_pref": "email"}`
- stage after turn: `review`; latency 0.04 ms
- checks: 1/1 passed

### Turn 6

**User:** yes

**Assistant:**

```text
Your complaint has been registered. Ticket ID: CMP-20261208-0001
  - Status: Registered
  - Assigned to: Billing Department
  - Priority: Medium; target response by Tue 15 Dec 2026
  - We will contact you by email.
Please keep the ticket ID for future reference. Is there anything else I can help with?
```

- intent: `confirm` (source: rule)
- tool call: `tickets.create_ticket({"patient_id": "P1001", "visit_id": "V5002"})` -> `{"ticket_id": "CMP-20261208-0001", "status": "Registered"}`
- stage after turn: `submitted`; latency 0.3 ms
- checks: 2/2 passed

### Final checks
- tickets created: expected `1`, actual `1`: PASS
- ticket.visit_id: expected `V5002`, actual `V5002`: PASS
