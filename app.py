"""Streamlit chat UI for the Patient Complaint Assistant.

    streamlit run app.py

The sidebar exposes the internals for demonstration: NLU backend, live dialogue state,
tool calls with their real results, and failure injection for the mock services.
"""
from __future__ import annotations

import json

import streamlit as st

from complaint_assistant.assistant import ComplaintAssistant
from complaint_assistant.responses import GREETING

st.set_page_config(page_title="Patient Complaint Assistant", page_icon="🏥", layout="wide")


@st.cache_resource
def get_bot(backend: str) -> ComplaintAssistant:
    return ComplaintAssistant(nlu_backend=backend)


with st.sidebar:
    st.header("Settings")
    backend = st.radio("NLU backend", ["rule", "llm"], horizontal=True,
                       help="rule = offline deterministic NLU; llm = Claude structured outputs (needs credentials)")
    bot = get_bot(backend)
    st.caption(f"Today (for date resolution): {bot.settings.today()}")
    if st.button("New conversation"):
        for k in ("state", "turns"):
            st.session_state.pop(k, None)

if "state" not in st.session_state:
    st.session_state.state = bot.new_session()
    st.session_state.turns = []  # (role, text, debug)
state = st.session_state.state

st.title("🏥 Patient Complaint Assistant")
st.caption("Synthetic data and mock services only. Try patient IDs P1001-P1006.")

with st.chat_message("assistant"):
    st.markdown(GREETING)
for role, text, debug in st.session_state.turns:
    with st.chat_message(role):
        st.text(text) if role == "assistant" else st.markdown(text)
        if debug:
            with st.expander("What happened this turn"):
                st.json(debug)

if prompt := st.chat_input("Type your message..."):
    st.session_state.turns.append(("user", prompt, None))
    result = bot.respond(state, prompt)
    debug = {
        "nlu": result.nlu.model_dump(mode="json") if result.nlu else None,
        "guardrail": result.guard,
        "tool_calls": result.actions,
        "events": result.events,
        "stage": result.stage,
        "latency_ms": result.latency_ms,
    }
    st.session_state.turns.append(("assistant", result.reply, debug))
    st.rerun()

with st.sidebar:
    st.header("Dialogue state")
    st.write(f"Session `{state.session_id}` | stage **{state.stage.value}** | expecting `{state.expected_slot}`")
    st.json(state.frame_summary())
    st.header("Failure injection")
    c1, c2 = st.columns(2)
    if c1.button("Fail next records call"):
        bot.records.fail_next += 1
    if c2.button("Fail next ticket call"):
        bot.tickets.fail_next += 1
    st.caption(f"pending failures: records={bot.records.fail_next}, tickets={bot.tickets.fail_next}")
    st.header("Ticket store")
    st.dataframe(
        [{"ticket": t.ticket_id, "patient": t.patient_id, "category": t.category, "priority": t.priority, "status": t.status}
         for t in bot.tickets.list_tickets()],
        hide_index=True,
    )
    with st.expander("Raw state JSON"):
        st.code(json.dumps(state.model_dump(mode="json", exclude={"history"}), indent=2), language="json")
