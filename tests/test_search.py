"""
Sanity checks for the dependency-free bigram search fallback (used for
ingredient/glossary lookups that aren't covered by the always-on concern-set
system prompt).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from index import load_all_chunks, BigramSearch  # noqa: E402


def test_loads_nonempty_chunks():
    chunks = load_all_chunks()
    assert len(chunks) > 100
    sources = {c["source"] for c in chunks}
    assert {"products", "brands", "concern_sets", "academic", "glossary"} <= sources


def test_search_finds_relevant_ingredient_terms():
    chunks = load_all_chunks()
    search = BigramSearch(chunks)
    results = search.search("비타민C 미백 효과", top_k=5)
    assert results, "expected at least one result for a common ingredient query"
    joined = " ".join(r["text"] for r in results)
    assert "비타민" in joined or "비타민C" in joined


def test_search_handles_korean_compound_without_tokenizer():
    chunks = load_all_chunks()
    search = BigramSearch(chunks)
    # "여드름피부" (no space) should still surface 여드름 관련 results via bigram overlap
    results = search.search("여드름피부 트러블", top_k=5)
    assert results
