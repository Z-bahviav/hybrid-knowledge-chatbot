import pandas as pd
import pytest

from src.chatbot import config
from src.chatbot.knowledge_base import KnowledgeBase, chunk_text, sanitize_table_name


def test_chunk_text_rejects_bad_overlap():
    with pytest.raises(ValueError):
        chunk_text("abc", "s", chunk_size=10, overlap=10)


def test_sanitize_table_name_handles_leading_digit():
    assert sanitize_table_name("2024 Sales.v1") == "t_2024_sales_v1"


def test_add_text_replaces_same_source():
    kb = KnowledgeBase()
    kb.add_text("hello world", "a.txt")
    kb.add_text("hello again", "a.txt")
    assert len(kb.chunks) == 1


def test_pdf_passages_ignore_other_sources_and_keep_pdf_text():
    kb = KnowledgeBase()
    kb.add_text("The office wifi password is lantern-42.", "wifi.txt")
    kb.add_text("The shared vault code is violet-17.", "policy.pdf")
    assert kb.pdf_sources() == ["policy.pdf"]
    passages = kb.pdf_passages("vault code")
    assert "violet-17" in passages
    assert "lantern-42" not in passages
    # Unrelated questions still see the PDF, so a paraphrase is not treated as missing.
    assert "violet-17" in kb.pdf_passages("anything")


def test_search_empty_and_hit():
    kb = KnowledgeBase()
    assert kb.search("x") == config.NO_DOCUMENTS
    kb.add_text("refund policy is thirty days", "policy.txt")
    assert "policy.txt" in kb.search("refund policy")


def test_sql_select_and_write_blocked():
    kb = KnowledgeBase()
    kb.add_dataframe(pd.DataFrame({"a": [1, 2]}), "nums")
    assert "1" in kb.query_sql("SELECT * FROM nums")
    assert kb.query_sql("DROP TABLE nums").startswith("ERROR")
    assert kb.query_sql("WITH x AS (DELETE FROM nums) SELECT 1").startswith("SQL_ERROR")
    assert "nums" in kb.tables
