"""Static configuration and constants."""

import os
from pathlib import Path


def _load_dotenv() -> None:
    """Load repo-root .env without overriding variables already in the environment."""
    env_path = Path(__file__).resolve().parents[2] / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip("'\""))


_load_dotenv()

APP_TITLE = "Hybrid Knowledge Chatbot"
APP_ICON = "🤖"
APP_CAPTION = (
    "Answers from the shared PDF only • "
    "Internet search only after you agree"
)

SHARED_DIR = Path(__file__).resolve().parents[2] / "shared"
PDF_CONTEXT_CHARS = 80000

# flash-lite answers with tools while the larger models are returning 503s.
MODEL_OPTIONS = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-hydrogen"]
DEFAULT_TEMPERATURE = 0.2

DEFAULT_API_KEY = os.getenv("GEMINI_API_KEY", "")
DEFAULT_SUPPORT_PHONE = os.getenv("SUPPORT_PHONE", "+1-800-555-0199")

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200
TOP_K_CHUNKS = 5
FALLBACK_CHUNKS = 3
MIN_KEYWORD_LEN = 3
SQL_MAX_ROWS = 50

SCRAPE_TIMEOUT_S = 10
SCRAPE_USER_AGENT = "Mozilla/5.0"
SCRAPE_STRIP_TAGS = ("script", "style", "nav", "footer")

TEXT_EXTENSIONS = ("txt", "md")
UPLOAD_TYPES = ["pdf", "docx", "xlsx", "xls", "csv", "txt", "md", "db", "sqlite"]

# Sentinel strings returned by tools (the system prompt relies on them).
NO_DOCUMENTS = "NO_DOCUMENTS_LOADED"
NO_TABLES = "NO_SQL_TABLES_LOADED"
ZERO_ROWS = "QUERY_RETURNED_0_ROWS"
