# Proposed Phase II extensions (planned only, not implemented in Phase I)

| Area | Extension | Builds on |
|---|---|---|
| NLU quality | Use the LLM backend by default with the rule NLU as a verifier; extend the held-out set to 100+ cases and report the comparison of the two backends | `nlu/llm_nlu.py`, `scripts/eval_nlu.py` |
| Retrieval / RAG | Larger complaint handbook chunked and embedded in a vector store; cited answers with re-ranking | `services/policy.py` |
| Planning / agents | Multi-step resolution workflows (e.g. billing complaint → fetch invoice → propose a correction), with human approval checkpoints | `dialogue/manager.py` |
| Security | Patient authentication (OTP to the registered phone, mock), prompt-injection tests on free-text fields, PII redaction in logs, rate limiting | `guardrails.py`, `session.py` |
| Evaluation | LLM-as-judge for response quality, simulated-user regression tests, cost and latency dashboards | `scenario_runner.py` |
| AgentOps | Structured tracing of each turn (OpenTelemetry), monitoring of fallback rate and refusal rate, versioned prompts | `session.TurnLogger` |
| Governance | Audit trail of ticket changes, retention policy for conversation logs, bias review of complaint categorisation | `services/tickets.py` |
| UX | Ticket amendment after submission, Hindi/English code-mixed input, voice input | `responses.py`, NLU |
