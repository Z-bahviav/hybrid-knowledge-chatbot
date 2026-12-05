"""Main chat area: PDF answers, then an explicit yes/no before internet search."""

import re

import streamlit as st

from ..escalation import EscalationService
from ..llm import NO_PDF, NOT_IN_PDF, answer_from_pdf, answer_from_web
from ..state import get_kb
from .sidebar import Settings

_YES = {"yes", "y", "yeah", "yep", "sure", "ok", "okay", "please", "search", "search the internet"}
_NO = {"no", "n", "nope", "dont", "don't", "no thanks", "pdf only"}


def _get_escalation(settings: Settings) -> EscalationService:
    """Keep escalation records across reruns while picking up current sidebar settings."""
    service = st.session_state.get("escalation")
    if service is None:
        service = EscalationService(phone=settings.phone)
        st.session_state.escalation = service
    service.phone = settings.phone
    service.twilio = settings.twilio
    return service


def _render_history() -> None:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])


def _render_escalation_banner(escalation: EscalationService) -> None:
    latest = escalation.latest
    if latest:
        st.warning(
            f"📞 **Customer Care Escalation Active** — Call **[{latest.phone}](tel:{latest.phone})** "
            f"| Status: `{latest.status}` | Topic: _{latest.question}_"
        )


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z'\s]", "", text.lower()).strip()


def _choice(text: str) -> str | None:
    cleaned = _normalize(text)
    if cleaned in _YES:
        return "yes"
    if cleaned in _NO:
        return "no"
    return None


def _offer(question: str, reply: str) -> None:
    st.session_state.pending_web = question
    st.session_state.messages.append({"role": "assistant", "content": reply})


def _ask_pdf(question: str, settings: Settings) -> None:
    kb = get_kb()
    try:
        reply = answer_from_pdf(settings.api_key, settings.model, question, kb)
    except Exception as exc:
        reply = f"⚠️ The model call failed: `{exc}`"
        st.session_state.pending_web = None
        st.session_state.messages.append({"role": "assistant", "content": reply})
        return

    if reply == NO_PDF:
        _offer(
            question,
            "No shared PDF is loaded. Add one in the sidebar, or drop a `.pdf` in the `shared` folder. "
            "Do you want me to search the internet for this instead?",
        )
        return
    if reply == NOT_IN_PDF:
        names = ", ".join(f"`{name}`" for name in kb.pdf_sources())
        _offer(
            question,
            f"I couldn't find that in {names}. Do you want me to search the internet for an answer?",
        )
        return

    st.session_state.pending_web = None
    st.session_state.messages.append({"role": "assistant", "content": reply})


def _search_web(question: str, settings: Settings) -> None:
    st.session_state.pending_web = None
    with st.spinner("Searching the internet..."):
        try:
            reply = answer_from_web(settings.api_key, settings.model, question)
        except Exception as exc:
            reply = f"⚠️ The internet search failed: `{exc}`"
    st.session_state.messages.append({"role": "assistant", "content": reply})


def _decline() -> None:
    st.session_state.pending_web = None
    reply = "Okay. I'll only answer from the shared PDF."
    st.session_state.messages.append({"role": "assistant", "content": reply})


def render_chat(settings: Settings) -> None:
    escalation = _get_escalation(settings)
    _render_history()
    _render_escalation_banner(escalation)

    pending = st.session_state.get("pending_web")
    if pending:
        st.info("That isn't in the shared PDF. Search the internet?")
        yes_col, no_col = st.columns(2)
        if yes_col.button("Yes, search the internet", key="web_yes"):
            _search_web(pending, settings)
            st.rerun()
        if no_col.button("No, PDF only", key="web_no"):
            _decline()
            st.rerun()

    prompt = st.chat_input("Ask about the shared PDF...")
    if not prompt:
        return
    if not settings.api_key:
        st.error("Please enter your Gemini API Key in the left sidebar first.")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    choice = _choice(prompt) if pending else None
    if choice == "yes":
        _search_web(pending, settings)
    elif choice == "no":
        _decline()
    else:
        st.session_state.pending_web = None
        with st.spinner("Checking the shared PDF..."):
            _ask_pdf(prompt, settings)
    st.rerun()
