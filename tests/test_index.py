"""
TDD red/green for the product index: every product mentioned by title inside
a concern-set recommendation ("고민별 세트 추천") must resolve to an actual
product detail file. If this breaks, the RAG agent would recommend a product
and then be unable to look up its ingredients/usage when asked a follow-up.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from index import build_product_index, PROCESSED  # noqa: E402

BRACKET_PATTERN = re.compile(r"\[[^\[\]]+\]")


def unresolved_bracket_lines(text: str, known_titles):
    """Lines that look like a product reference ("[brand] ...") but don't
    contain any known product title as a substring.

    We check containment rather than trying to regex out an exact candidate
    title, because a line can hold trailing description text after the title
    ("... — 피지·모공 정돈용 ...") or two alternatives separated by " / ",
    both of which break naive "extract-then-exact-match" parsing.
    """
    unresolved = []
    for line in text.splitlines():
        if not BRACKET_PATTERN.search(line):
            continue
        if line.strip().startswith(("[collection view:", "[file:")):
            continue  # renderer placeholders for embedded DB views/attachments, not product refs
        if any(title in line for title in known_titles):
            continue
        unresolved.append(line.strip())
    return unresolved


def test_product_index_not_empty():
    index = build_product_index()
    assert len(index) > 0, "product index should not be empty"


def test_concern_set_product_references_resolve():
    known_titles = set(build_product_index().keys())
    missing = []
    for path in (PROCESSED / "concern_sets").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        for line in unresolved_bracket_lines(text, known_titles):
            missing.append((path.name, line))
    assert not missing, f"concern_sets reference products missing from index: {missing[:20]}"


def test_sales_tips_product_references_resolve():
    known_titles = set(build_product_index().keys())
    text = (PROCESSED / "sales_tips.md").read_text(encoding="utf-8")
    missing = unresolved_bracket_lines(text, known_titles)
    assert not missing, f"sales_tips.md references products missing from index: {missing[:20]}"
