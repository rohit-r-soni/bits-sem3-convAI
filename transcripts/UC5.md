# UC5: Check status of an existing complaint and ask a policy question

**Goal:** Look up a ticket (with patient-ID verification) and answer a process question from the policy with a citation  
**NLU backend:** rule  
**Result:** PASS (9/9 checks)

### Turn 1

**User:** What's the status of my complaint CMP-20261130-0001?

**Assistant:**

```text
For privacy, please confirm the patient ID linked to CMP-20261130-0001.
```

- intent: `check_status` (source: rule)
- extracted slots: `{"ticket_id": "CMP-20261130-0001"}`
- stage after turn: `status_lookup`; latency 0.14 ms
- checks: 2/2 passed

### Turn 2

**User:** P1003

**Assistant:**

```text
Ticket CMP-20261130-0001: status 'Under review'.
  - Visit: V5007 on Tue 01 Dec 2026, Paediatrics with Dr. Farah Khan
  - Category: Cleanliness and hygiene | Priority: Low | Team: Facilities Management
  - Target response by: Fri 11 Dec 2026
```

- intent: `provide_info` (source: rule)
- extracted slots: `{"patient_id": "P1003"}`
- tool call: `tickets.get_ticket({"ticket_id": "CMP-20261130-0001", "patient_id": "P1003"})` -> `{"found": true}`
- stage after turn: `collecting`; latency 0.08 ms
- checks: 3/3 passed

### Turn 3

**User:** How long does it usually take to resolve a complaint?

**Assistant:**

```text
Every complaint is acknowledged immediately with a ticket ID. The target response time depends on priority: high priority within 2 working days, medium within 5 working days and low within 10 working days. [Source: Complaint Policy POL-1, "How long does it take to resolve a complaint?"]
```

- intent: `policy_question` (source: rule)
- tool call: `policy_kb.search({"query": "How long does it usually take to resolve a complaint?"})` -> `{"hits": ["POL-1"]}`
- stage after turn: `collecting`; latency 0.28 ms
- checks: 3/3 passed

### Final checks
- tickets created: expected `0`, actual `0`: PASS
