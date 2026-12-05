"""Streamlit session-state bootstrap. The only module (with ui/) that touches st."""

import streamlit as st

from .ingestion import load_shared_pdfs
from .knowledge_base import KnowledgeBase


def init_state() -> None:
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("kb", KnowledgeBase())
    st.session_state.setdefault("pending_web", None)
    if not st.session_state.get("shared_pdfs_loaded"):
        load_shared_pdfs(st.session_state.kb)
        st.session_state.shared_pdfs_loaded = True


def get_kb() -> KnowledgeBase:
    return st.session_state.kb
