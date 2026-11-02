"""
Tests for scripts/rag.py's pure logic (provider detection, grounding checks,
prompt construction) — none of these touch the network or need an API key.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from rag import (  # noqa: E402
    detect_provider,
    unverified_product_mentions,
    build_anthropic_system_prompt,
    RULES_PROMPT,
)


def test_detect_provider_prefers_groq_when_both_present():
    assert detect_provider({"GROQ_API_KEY": "g", "ANTHROPIC_API_KEY": "a"}) == ("groq", "g")


def test_detect_provider_falls_back_to_anthropic():
    assert detect_provider({"ANTHROPIC_API_KEY": "a"}) == ("anthropic", "a")


def test_detect_provider_none_when_no_key():
    assert detect_provider({}) == (None, None)


def test_unverified_product_mentions_passes_known_titles():
    known = {"[루미잘] 아미노 폼 클렌저"}
    assert unverified_product_mentions("[루미잘] 아미노 폼 클렌저 추천해요", known) == []


def test_unverified_product_mentions_flags_unknown_bracket():
    known = {"[루미잘] 아미노 폼 클렌저"}
    flagged = unverified_product_mentions("[가짜브랜드] 없는제품 추천해요", known)
    assert flagged, "an unknown bracketed product reference should be flagged"


def test_anthropic_system_prompt_includes_concern_sets():
    sp = build_anthropic_system_prompt()
    assert "고민별 세트" in sp
    assert len(sp) > 10000  # all 18 concern_sets + sales_tips should be substantial


def test_groq_rules_prompt_is_lean():
    # The whole point of the Groq path is NOT embedding concern_sets inline
    # (see rag.py module docstring on the free tier's ~100K tokens/day cap).
    assert "고민별 세트 추천 (전체)" not in RULES_PROMPT
    assert len(RULES_PROMPT) < 2000
