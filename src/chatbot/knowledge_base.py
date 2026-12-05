"""In-memory knowledge store: text chunks + SQLite tables. No Streamlit imports."""

import re
import sqlite3
from dataclasses import dataclass, field

import pandas as pd

from . import config


@dataclass
class Chunk:
    source: str
    text: str


def chunk_text(
    text: str,
    source: str,
    chunk_size: int = config.CHUNK_SIZE,
    overlap: int = config.CHUNK_OVERLAP,
) -> list[Chunk]:
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")
    step = chunk_size - overlap
    return [
        Chunk(source, text[i : i + chunk_size])
        for i in range(0, len(text), step)
        if text[i : i + chunk_size].strip()
    ]


def sanitize_table_name(raw: str) -> str:
    name = re.sub(r"\W", "_", raw).lower()
    return f"t_{name}" if not name or name[0].isdigit() else name


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}


def _read_only_authorizer(action, *_args) -> int:
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


@dataclass
class KnowledgeBase:
    chunks: list[Chunk] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    conn: sqlite3.Connection = field(
        default_factory=lambda: sqlite3.connect(":memory:", check_same_thread=False)
    )

    # --- Ingestion -------------------------------------------------------
    def add_text(self, text: str, source: str) -> None:
        # Re-processing the same source replaces its chunks instead of duplicating.
        self.chunks = [c for c in self.chunks if c.source != source]
        self.chunks.extend(chunk_text(text, source))

    def add_dataframe(self, df: pd.DataFrame, raw_name: str) -> str:
        table = sanitize_table_name(raw_name)
        df.to_sql(table, self.conn, if_exists="replace", index=False)
        if table not in self.tables:
            self.tables.append(table)
        return table

    def merge_sqlite_file(self, path: str) -> list[str]:
        """Copy every table from an on-disk DB without wiping existing tables."""
        src = sqlite3.connect(path)
        try:
            names = [r[0] for r in src.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )]
            for name in names:
                df = pd.read_sql_query(f"SELECT * FROM {_quote(name)}", src)
                self.add_dataframe(df, name)
            return names
        finally:
            src.close()

    # --- Retrieval -------------------------------------------------------
    def pdf_chunks(self) -> list[Chunk]:
        return [c for c in self.chunks if c.source.lower().endswith(".pdf")]

    def pdf_sources(self) -> list[str]:
        return sorted({c.source for c in self.pdf_chunks()})

    def pdf_passages(self, query: str, max_chars: int = config.PDF_CONTEXT_CHARS) -> str:
        """PDF text only. Relevant chunks come first; the rest of the file fills the budget."""
        chunks = self.pdf_chunks()
        if not chunks:
            return ""
        keywords = [w.lower() for w in re.findall(r"\w+", query) if len(w) >= config.MIN_KEYWORD_LEN]

        def score(chunk: Chunk) -> int:
            lowered = chunk.text.lower()
            return sum(lowered.count(word) for word in keywords)

        positives = [c for c in chunks if score(c)]
        positives.sort(key=score, reverse=True)
        ordered = positives + [c for c in chunks if c not in positives]
        chosen: list[Chunk] = []
        used = 0
        for chunk in ordered:
            if used >= max_chars:
                break
            chosen.append(chunk)
            used += len(chunk.text)
        return "\n\n".join(f"Source: {c.source}\n{c.text}" for c in chosen)

    def search(self, query: str) -> str:
        if not self.chunks:
            return config.NO_DOCUMENTS
        keywords = [w.lower() for w in re.findall(r"\w+", query) if len(w) >= config.MIN_KEYWORD_LEN]
        scored = []
        for chunk in self.chunks:
            lowered = chunk.text.lower()
            score = sum(lowered.count(k) for k in keywords)
            if score:
                scored.append((score, chunk))
        scored.sort(key=lambda s: s[0], reverse=True)
        top = [c for _, c in scored[: config.TOP_K_CHUNKS]] or self.chunks[: config.FALLBACK_CHUNKS]
        return "\n\n".join(f"Source: {c.source}\n{c.text}" for c in top)

    def query_sql(self, sql: str) -> str:
        if not self.tables:
            return config.NO_TABLES
        if not re.match(r"^\s*(select|with)\b", sql, re.IGNORECASE):
            return "ERROR: Only SELECT queries are permitted."
        self.conn.set_authorizer(_read_only_authorizer)
        try:
            df = pd.read_sql_query(sql, self.conn)
        except Exception as exc:  # surfaced to the model so it can fix its query
            return f"SQL_ERROR: {exc}"
        finally:
            self.conn.set_authorizer(None)
        if df.empty:
            return config.ZERO_ROWS
        return df.head(config.SQL_MAX_ROWS).to_markdown(index=False)

    def schema_summary(self) -> str:
        if not self.tables:
            return "No SQL tables loaded."
        lines = []
        for table in self.tables:
            cols = [f"{r[1]} ({r[2]})" for r in self.conn.execute(f"PRAGMA table_info({_quote(table)})")]
            lines.append(f"- Table `{table}`: {', '.join(cols)}")
        return "\n".join(lines)

    def clear(self) -> None:
        self.conn.close()
        self.chunks = []
        self.tables = []
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
