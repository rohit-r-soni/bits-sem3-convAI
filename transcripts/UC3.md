# UC3: Correction of the visit date after a visit was matched, plus a change after the summary

**Goal:** Changing the date re-runs the visit lookup and re-checks the doctor that depended on it; a change after the summary requires a fresh confirmation  
**NLU backend:** rule  
**Result:** PASS (33/33 checks)

### Turn 1

**User:** I'm P1005. On 6 Dec Dr Nair kept me waiting for 3 hours.

**Assistant:**

```text
Thanks, Neha. I found your visit: Sun 06 Dec 2026: General Medicine with Dr. Priya Nair (OPD, V5011).

I've noted your complaint and classified it as 'Waiting time / delays' (low priority).

What outcome would you like? You can choose: an apology, a refund / billing correction, a call back from Patient Relations, a formal investigation, or just record the complaint.
```

- intent: `file_complaint` (source: rule)
- extracted slots: `{"patient_id": "P1005", "visit_date": "2026-12-06", "doctor_name": "Nair", "complaint_text": "On 6 Dec Dr Nair kept me waiting for 3 hours."}`
- tool call: `records.get_patient({"patient_id": "P1005"})` -> `{"found": true}`
- tool call: `records.find_visits({"patient_id": "P1005", "visit_date": "2026-12-06", "department": null, "doctor_name": "Nair"})` -> `{"visit_ids": ["V5011"]}`
- tool call: `classifier.classify({"text": "On 6 Dec Dr Nair kept me waiting for 3 hours."})` -> `{"category": "wait_time", "secondary": [], "priority": "low", "matched": {"wait_time": ["waiting", "hours", "kept me waiting"]}}`
- stage after turn: `collecting`; latency 0.32 ms
- checks: 4/4 passed

### Turn 2

**User:** Actually it was Friday the 4th, not the 6th

**Assistant:**

```text
Updated visit date: Sun 06 Dec 2026 -> Fri 04 Dec 2026.

I couldn't find a visit with Dr. Nair on Fri 04 Dec 2026. Our records show this on that date:
  - Fri 04 Dec 2026: General Medicine with Dr. Rakesh Rao (OPD, V5012)
Is this the visit you mean? (reply 'yes', or correct the date or doctor)
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"visit_date": "2026-12-04"}`
- tool call: `records.find_visits({"patient_id": "P1005", "visit_date": "2026-12-04", "department": null, "doctor_name": "Nair"})` -> `{"visit_ids": []}`
- event: correction: visit_date 2026-12-06 -> 2026-12-04; re-checking dependents
- event: no visit matches Dr. Nair on 2026-12-04; offering visits from that date
- stage after turn: `choosing_visit`; latency 0.64 ms
- checks: 8/8 passed

### Turn 3

**User:** yes, that one

**Assistant:**

```text
Thanks, Neha. I found your visit: Fri 04 Dec 2026: General Medicine with Dr. Rakesh Rao (OPD, V5012).

Note: your description still mentions Dr. Nair. Tell me if you'd like to update it.

What outcome would you like? You can choose: an apology, a refund / billing correction, a call back from Patient Relations, a formal investigation, or just record the complaint.
```

- intent: `confirm` (source: rule)
- event: visit chosen: V5012
- event: doctor hint 'Nair' dropped: chosen visit is with Dr. Rakesh Rao
- stage after turn: `collecting`; latency 0.33 ms
- checks: 5/5 passed

### Turn 4

**User:** an apology

**Assistant:**

```text
How should the Patient Relations team contact you: phone, email or SMS?
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"desired_resolution": "apology"}`
- stage after turn: `collecting`; latency 0.05 ms
- checks: 2/2 passed

### Turn 5

**User:** phone

**Assistant:**

```text
Here is your complaint summary:
  - Patient: P1005 (Neha Kulkarni)
  - Visit: V5012 on Fri 04 Dec 2026, General Medicine with Dr. Rakesh Rao
  - Complaint: "On 6 Dec Dr Nair kept me waiting for 3 hours."
  - Category: Waiting time / delays (auto-classified)
  - Priority: Low (target response within 10 working days)
  - Routed to: OPD Operations
  - Outcome requested: A formal apology
  - Contact by: Phone
Shall I submit this complaint? Reply 'yes' to submit, or tell me what to change.
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"contact_pref": "phone"}`
- stage after turn: `review`; latency 0.04 ms
- checks: 2/2 passed

### Turn 6

**User:** no, change contact to email

**Assistant:**

```text
Updated contact preference: phone -> email.

Here is your complaint summary:
  - Patient: P1005 (Neha Kulkarni)
  - Visit: V5012 on Fri 04 Dec 2026, General Medicine with Dr. Rakesh Rao
  - Complaint: "On 6 Dec Dr Nair kept me waiting for 3 hours."
  - Category: Waiting time / delays (auto-classified)
  - Priority: Low (target response within 10 working days)
  - Routed to: OPD Operations
  - Outcome requested: A formal apology
  - Contact by: Email
Shall I submit this complaint? Reply 'yes' to submit, or tell me what to change.
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"contact_pref": "email"}`
- event: correction: contact_pref phone -> email; re-checking dependents
- event: details changed after summary: fresh confirmation required
- stage after turn: `review`; latency 0.12 ms
- checks: 5/5 passed

### Turn 7

**User:** yes

**Assistant:**

```text
Your complaint has been registered. Ticket ID: CMP-20261208-0001
  - Status: Registered
  - Assigned to: OPD Operations
  - Priority: Low; target response by Tue 22 Dec 2026
  - We will contact you by email.
Please keep the ticket ID for future reference. Is there anything else I can help with?
```

- intent: `confirm` (source: rule)
- tool call: `tickets.create_ticket({"patient_id": "P1005", "visit_id": "V5012"})` -> `{"ticket_id": "CMP-20261208-0001", "status": "Registered"}`
- stage after turn: `submitted`; latency 0.32 ms
- checks: 3/3 passed

### Final checks
- tickets created: expected `1`, actual `1`: PASS
- ticket.visit_id: expected `V5012`, actual `V5012`: PASS
- ticket.doctor_name: expected `Dr. Rakesh Rao`, actual `Dr. Rakesh Rao`: PASS
- ticket.contact_pref: expected `email`, actual `email`: PASS
