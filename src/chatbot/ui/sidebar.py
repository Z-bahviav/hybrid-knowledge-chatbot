"""Sidebar: settings, data ingestion, status. Returns the user's settings."""

from dataclasses import dataclass

import streamlit as st

from .. import config
from ..escalation import TwilioConfig
from ..ingestion import ingest_file, ingest_website
from ..state import get_kb


@dataclass
class Settings:
    api_key: str
    model: str
    phone: str
    twilio: TwilioConfig


def _render_settings() -> Settings:
    st.header("1. API & Support Setup")
    api_key = st.text_input("Gemini API Key", type="password", value=config.DEFAULT_API_KEY)
    model = st.selectbox("Model", config.MODEL_OPTIONS, index=0)
    phone = st.text_input("Customer Care Phone Number", value=config.DEFAULT_SUPPORT_PHONE)

    with st.expander("Optional: Twilio Auto-Call Credentials"):
        auto_call = st.checkbox(
            "Allow the assistant to place real calls",
            value=False,
            help="Off by default: a model (or injected web content) could otherwise trigger calls.",
        )
        twilio = TwilioConfig(
            sid=st.text_input("Twilio Account SID", type="password"),
            token=st.text_input("Twilio Auth Token", type="password"),
            from_number=st.text_input("Twilio From Number (e.g. +1234567890)"),
            auto_call_enabled=auto_call,
        )
    return Settings(api_key, model, phone, twilio)


def _render_ingestion() -> None:
    kb = get_kb()
    st.header("2. Feed Your Data")
    files = st.file_uploader(
        "Upload PDF, Word, Excel, CSV, TXT, or SQLite DB",
        type=config.UPLOAD_TYPES,
        accept_multiple_files=True,
    )
    if st.button("Process Uploaded Files") and files:
        loaded = 0
        for f in files:
            try:
                ingest_file(f, kb)
                loaded += 1
            except Exception as exc:
                st.error(f"{f.name}: {exc}")
        if loaded:
            st.success(f"Loaded {loaded} file(s)!")

    url = st.text_input("Or Add Website / Wiki URL", placeholder="https://example.com/docs")
    if st.button("Fetch Website") and url:
        try:
            ingest_website(url, kb)
            st.success("Website indexed!")
        except Exception as exc:
            st.error(f"Could not fetch URL: {exc}")


def _render_status() -> None:
    kb = get_kb()
    pdfs = kb.pdf_sources()
    st.markdown(f"**Shared PDFs:** `{', '.join(pdfs) or 'None'}`")
    st.caption("Answers use these PDFs only. Other uploads stay in the index but are not used.")
    st.markdown(f"**Indexed Text Chunks:** `{len(kb.chunks)}`")
    st.markdown(f"**SQL Tables Ready:** `{', '.join(kb.tables) or 'None'}`")
    if st.button("Clear All Data & Chat"):
        kb.clear()
        st.session_state.messages = []
        st.session_state.pending_web = None
        st.session_state.shared_pdfs_loaded = False
        st.rerun()


def render_sidebar() -> Settings:
    with st.sidebar:
        settings = _render_settings()
        st.divider()
        _render_ingestion()
        st.divider()
        _render_status()
    return settings
