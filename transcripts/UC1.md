# UC1: One-shot complaint with several details in one message

**Goal:** Register a complaint when the first message already contains ID, date, department, doctor, problem, outcome and channel  
**NLU backend:** rule  
**Result:** PASS (16/16 checks)

### Turn 1

**User:** Hi, my patient ID is P1002. I visited orthopaedics on 5 Dec and Dr. Gupta was very rude and didn't examine my knee properly. I want a formal investigation. Contact me by email.

**Assistant:**

```text
Thanks, Rahul. I found your visit: Sat 05 Dec 2026: Orthopaedics with Dr. Sanjay Gupta (OPD, V5005).

I've noted your complaint and classified it as 'Quality of clinical care' (high priority).

Here is your complaint summary:
  - Patient: P1002 (Rahul Mehta)
  - Visit: V5005 on Sat 05 Dec 2026, Orthopaedics with Dr. Sanjay Gupta
  - Complaint: "I visited orthopaedics on 5 Dec and Dr. Gupta was very rude and didn't examine my knee properly."
  - Category: Quality of clinical care (auto-classified); also mentions: Staff behaviour
  - Priority: High (target response within 2 working days)
  - Routed to: Medical Quality Committee
  - Outcome requested: A formal investigation
  - Contact by: Email
Shall I submit this complaint? Reply 'yes' to submit, or tell me what to change.
```

- intent: `file_complaint` (source: rule)
- extracted slots: `{"patient_id": "P1002", "visit_date": "2026-12-05", "department": "orthopaedics", "doctor_name": "Gupta", "complaint_text": "I visited orthopaedics on 5 Dec and Dr. Gupta was very rude and didn't examine my knee properly.", "desired_resolution": "investigation", "contact_pref": "email"}`
- tool call: `records.get_patient({"patient_id": "P1002"})` -> `{"found": true}`
- tool call: `records.find_visits({"patient_id": "P1002", "visit_date": "2026-12-05", "department": "orthopaedics", "doctor_name": "Gupta"})` -> `{"visit_ids": ["V5005"]}`
- tool call: `classifier.classify({"text": "I visited orthopaedics on 5 Dec and Dr. Gupta was very rude and didn't examine my knee properly."})` -> `{"category": "care_quality", "secondary": ["staff_behaviour"], "priority": "high", "matched": {"staff_behaviour": ["rude"], "care_quality": ["didn't examine"]}}`
- stage after turn: `review`; latency 1.09 ms
- checks: 12/12 passed

### Turn 2

**User:** yes

**Assistant:**

```text
Your complaint has been registered. Ticket ID: CMP-20261208-0001
  - Status: Registered
  - Assigned to: Medical Quality Committee
  - Priority: High; target response by Thu 10 Dec 2026
  - We will contact you by email.
Please keep the ticket ID for future reference. Is there anything else I can help with?
```

- intent: `confirm` (source: rule)
- tool call: `tickets.create_ticket({"patient_id": "P1002", "visit_id": "V5005"})` -> `{"ticket_id": "CMP-20261208-0001", "status": "Registered"}`
- stage after turn: `submitted`; latency 0.35 ms
- checks: 3/3 passed

### Final checks
- tickets created: expected `1`, actual `1`: PASS
