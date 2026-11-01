"""
Build a lightweight, dependency-free index over the processed corpus.

No embeddings/torch needed:
- Product lookup is by exact title (concern-set tables reference products by
  their exact bracketed title, e.g. "[루미잘] 아미노 폼 클렌저").
- Fallback full-text search (for ingredient/glossary lookups) uses a small
  character-bigram BM25-ish scorer, which handles Korean compound words
  without a morphological tokenizer.
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PROCESSED = BASE / "data" / "processed"


def product_title_from_filename(path: Path) -> str:
    # filenames are "<brand>__<product>.md"; the product title itself is the
    # part after "__", matching the bracketed title used inside concern_sets.
    stem = path.stem
    return stem.split("__", 1)[1] if "__" in stem else stem


def build_product_index():
    """title -> path, for every product markdown file."""
    index = {}
    for p in (PROCESSED / "products").glob("*.md"):
        title = product_title_from_filename(p)
        index[title] = p
    return index


TITLE_PATTERN = re.compile(r"\[([^\[\]]+\]\s*[^\n|]+?)\]\(|(\[[^\[\]]*\][^\n|]+)")


def extract_referenced_product_titles(markdown_text: str, known_titles):
    """Find which known product titles are mentioned in a chunk of markdown."""
    found = set()
    for title in known_titles:
        if title in markdown_text:
            found.add(title)
    return found


def bigrams(text: str):
    text = re.sub(r"\s+", "", text.lower())
    return {text[i:i + 2] for i in range(len(text) - 1)} if len(text) > 1 else {text}


def load_all_chunks(exclude_sources=()):
    """Return list of {source, path, text} for every processed doc, for BM25 fallback.

    `exclude_sources` lets a caller skip sources it already injects elsewhere
    (e.g. ask.py puts all of concern_sets + sales_tips into the always-on
    system prompt, so including them here too would waste retrieval slots on
    content the model already has).
    """
    chunks = []
    for sub in ("products", "brands", "concern_sets", "academic"):
        if sub in exclude_sources:
            continue
        for p in (PROCESSED / sub).glob("*.md"):
            chunks.append({"source": sub, "path": str(p), "text": p.read_text(encoding="utf-8")})
    sales_tips = PROCESSED / "sales_tips.md"
    if "sales_tips" not in exclude_sources and sales_tips.exists():
        chunks.append({"source": "sales_tips", "path": str(sales_tips), "text": sales_tips.read_text(encoding="utf-8")})
    glossary_path = PROCESSED / "glossary.jsonl"
    if "glossary" not in exclude_sources and glossary_path.exists():
        with glossary_path.open(encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                text = " | ".join(f"{k}: {v}" for k, v in rec.items() if k != "id" and v)
                chunks.append({"source": "glossary", "path": rec["id"], "text": text})
    return chunks


class BigramSearch:
    """Minimal BM25-ish ranking over character bigrams. No deps, Korean-friendly."""

    def __init__(self, chunks):
        self.chunks = chunks
        self.doc_bigrams = [bigrams(c["text"]) for c in chunks]
        df = {}
        for bg in self.doc_bigrams:
            for b in bg:
                df[b] = df.get(b, 0) + 1
        self.df = df
        self.n = len(chunks)

    def search(self, query: str, top_k: int = 5):
        qbg = bigrams(query)
        scores = []
        for i, dbg in enumerate(self.doc_bigrams):
            overlap = qbg & dbg
            if not overlap:
                continue
            raw_score = sum(1.0 / (self.df.get(b, 1)) for b in overlap)
            # Length-normalize: without this, a long brand/academic doc that
            # merely shares many common bigrams with the query consistently
            # outranks a short, precisely-matching product doc.
            score = raw_score / (len(dbg) ** 0.5)
            scores.append((score, i))
        scores.sort(reverse=True)
        return [self.chunks[i] for _, i in scores[:top_k]]


if __name__ == "__main__":
    idx = build_product_index()
    print(f"Indexed {len(idx)} product titles")
    chunks = load_all_chunks()
    print(f"Loaded {len(chunks)} chunks for fallback search "
          f"({sum(1 for c in chunks if c['source']=='glossary')} glossary, "
          f"{sum(1 for c in chunks if c['source']=='products')} products, "
          f"{sum(1 for c in chunks if c['source']=='brands')} brands, "
          f"{sum(1 for c in chunks if c['source']=='concern_sets')} concern_sets, "
          f"{sum(1 for c in chunks if c['source']=='academic')} academic)")
