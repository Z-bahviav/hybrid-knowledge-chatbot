# Hybrid Knowledge Chatbot

Streamlit + Gemini assistant that answers from your files, tables and websites first,
falls back to labeled general AI knowledge, and escalates to customer care.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY=...        # optional, can also be typed in the sidebar
streamlit run app.py
pytest
```

## Layout

| Path | Responsibility |
|---|---|
| `app.py` | Entry point, page config |
| `src/chatbot/config.py` | Constants |
| `src/chatbot/knowledge_base.py` | Chunks + SQLite store, search, read-only SQL (no Streamlit) |
| `src/chatbot/ingestion.py` | File / website parsing into the knowledge base |
| `src/chatbot/escalation.py` | Customer-care log + optional Twilio call |
| `src/chatbot/llm.py` | System prompt, tool binding, Gemini call |
| `src/chatbot/state.py` | Session-state bootstrap |
| `src/chatbot/ui/` | Sidebar and chat rendering |
