"""File and web ingestion: parse sources and push them into a KnowledgeBase."""

import ipaddress
import os
import socket
import tempfile
from pathlib import PurePath
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from docx import Document
from pypdf import PdfReader

from . import config
from .knowledge_base import KnowledgeBase


def _ingest_pdf(f, name: str, kb: KnowledgeBase) -> None:
    text = "\n".join(page.extract_text() or "" for page in PdfReader(f).pages)
    kb.add_text(text, name)


def _ingest_docx(f, name: str, kb: KnowledgeBase) -> None:
    text = "\n".join(p.text for p in Document(f).paragraphs if p.text.strip())
    kb.add_text(text, name)


def _ingest_plain(f, name: str, kb: KnowledgeBase) -> None:
    kb.add_text(f.read().decode("utf-8", errors="ignore"), name)


def _ingest_csv(f, name: str, kb: KnowledgeBase) -> None:
    kb.add_dataframe(pd.read_csv(f), PurePath(name).stem)


def _ingest_excel(f, name: str, kb: KnowledgeBase) -> None:
    for sheet, df in pd.read_excel(f, sheet_name=None).items():
        kb.add_dataframe(df, f"{PurePath(name).stem}_{sheet}")


def _ingest_sqlite(f, name: str, kb: KnowledgeBase) -> None:
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp.write(f.getbuffer())
    try:
        kb.merge_sqlite_file(tmp.name)
    finally:
        os.unlink(tmp.name)


_HANDLERS = {
    "pdf": _ingest_pdf,
    "docx": _ingest_docx,
    "txt": _ingest_plain,
    "md": _ingest_plain,
    "csv": _ingest_csv,
    "xlsx": _ingest_excel,
    "xls": _ingest_excel,
    "db": _ingest_sqlite,
    "sqlite": _ingest_sqlite,
}


def ingest_pdf_path(path, kb: KnowledgeBase) -> None:
    """Index one PDF from disk. `path` is a filesystem path."""
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    kb.add_text(text, PurePath(path).name)


def load_shared_pdfs(kb: KnowledgeBase, directory=None) -> list[str]:
    """Index every PDF in the shared folder. Returns the filenames loaded this call."""
    folder = directory or config.SHARED_DIR
    if not folder.is_dir():
        return []
    loaded = []
    for path in sorted(folder.glob("*.pdf")):
        ingest_pdf_path(path, kb)
        loaded.append(path.name)
    return loaded


def ingest_file(uploaded_file, kb: KnowledgeBase) -> None:
    ext = uploaded_file.name.rsplit(".", 1)[-1].lower()
    handler = _HANDLERS.get(ext)
    if handler is None:
        raise ValueError(f"Unsupported file type: .{ext}")
    handler(uploaded_file, uploaded_file.name, kb)


def _assert_public_url(url: str) -> None:
    """Basic SSRF guard: http(s) only, and the host must not resolve to a private address."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only http(s) URLs are allowed.")
    for info in socket.getaddrinfo(parsed.hostname, None):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("URL resolves to a non-public address.")


def ingest_website(url: str, kb: KnowledgeBase) -> None:
    _assert_public_url(url)
    resp = requests.get(
        url, timeout=config.SCRAPE_TIMEOUT_S, headers={"User-Agent": config.SCRAPE_USER_AGENT}
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(list(config.SCRAPE_STRIP_TAGS)):
        tag.decompose()
    kb.add_text(" ".join(soup.stripped_strings), url)
