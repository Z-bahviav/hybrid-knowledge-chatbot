"""Entry point: streamlit run app.py"""

import streamlit as st

from src.chatbot import config
from src.chatbot.state import init_state
from src.chatbot.ui.chat import render_chat
from src.chatbot.ui.sidebar import render_sidebar

st.set_page_config(page_title=config.APP_TITLE, page_icon=config.APP_ICON, layout="wide")
st.title(f"{config.APP_ICON} {config.APP_TITLE}")
st.caption(config.APP_CAPTION)

init_state()
render_chat(render_sidebar())
