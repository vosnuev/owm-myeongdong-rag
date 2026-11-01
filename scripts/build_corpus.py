"""
Build the RAG corpus from crawled Notion blocks.

Output layout under data/processed/:
  products/<brand>__<product>.md   - one file per individual SKU (full detail)
  brands/<brand>.md                - brand overview + line summaries + set bundles
  concern_sets/<concern>.md        - "고민별 세트 추천" per-concern recommendation page
  academic/<topic>.md              - 학술자료 background/ingredient science docs
  glossary.jsonl                   - 꿀팁 데이터베이스 rows (multilingual phrases/terms)
"""
import json
import re
from pathlib import Path

from render import load_raw, render_page_to_markdown, title_of, rich_text

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "data" / "processed"

PRODUCT_INFO_ROOT = "fcf3cc92-0f1b-4503-97ad-56fc5fc4e93b"
CONCERN_SET_ROOT = "981e47b4-88a2-4f31-a4c7-45794b96a154"
ACADEMIC_ROOT = "5f727fe5-81c0-42a0-b298-be7aac0dbc09"
SALES_TIPS_ROOT = "829d2ef4-050a-83ae-9897-81a4109c49f4"
GLOSSARY_COLLECTION_ID = "747d2ef4-050a-83ea-adde-875882530f23"

SCHEMA_NAMES = {
    ";x?=": "추천제품", ">k||": "일본어", "^RQN": "중국어", "cat1": "성분 분류",
    "d|PD": "영어", "h?am": "성분 태그", "sitn": "상황", "vsXN": "구분",
    "whAP": "팁", "title": "단어",
}
# Legacy/removed columns (no longer in the live schema, but rows still carry data).
# Keep the content under a generic label instead of a raw Notion property code.
LEGACY_NAMES = {
    "?YNg": "비고1", "`?GS": "비고2", "grD1": "비고3", "piL1": "비고4",
    "rcI1": "비고5", "tpBk": "추가 설명", "x@BI": "비고6", "iaxx": "비고7",
}


def safe_filename(name):
    name = re.sub(r"[\\/:*?\"<>|\n\r\t]", " ", name).strip()
    name = re.sub(r"\s+", " ", name)
    return name[:120] if name else "untitled"


def direct_page_children(block_id, blocks, _seen=None):
    """Collect page-type blocks nested (not via alias) under block_id, depth-first,
    stopping recursion at each page boundary (so nested pages-within-pages aren't
    flattened into one giant list)."""
    if _seen is None:
        _seen = set()
    b = blocks.get(block_id)
    if not b:
        return []
    out = []
    for cid in b.get("content", []) or []:
        cb = blocks.get(cid)
        if not cb:
            continue
        if cb.get("type") == "page":
            if cid not in _seen:
                _seen.add(cid)
                out.append(cid)
            continue
        out.extend(direct_page_children(cid, blocks, _seen))
    return out


def collect_alias_targets(block_id, blocks, _seen=None):
    """Collect alias-pointer targets anywhere under block_id (these are the
    individual SKU detail pages linked from a brand/line page)."""
    if _seen is None:
        _seen = set()
    b = blocks.get(block_id)
    if not b:
        return []
    out = []
    for cid in b.get("content", []) or []:
        cb = blocks.get(cid)
        if not cb:
            continue
        if cb.get("type") == "alias":
            target = (cb.get("format", {}) or {}).get("alias_pointer", {}).get("id")
            if target and target not in _seen:
                _seen.add(target)
                out.append(target)
        elif cb.get("type") != "page":
            out.extend(collect_alias_targets(cid, blocks, _seen))
    return out


def build_products_and_brands(blocks):
    (OUT / "brands").mkdir(parents=True, exist_ok=True)
    (OUT / "products").mkdir(parents=True, exist_ok=True)
    brand_ids = direct_page_children(PRODUCT_INFO_ROOT, blocks)
    print(f"Brands found: {len(brand_ids)}")
    if not brand_ids:
        raise RuntimeError(
            "No brand pages found under PRODUCT_INFO_ROOT. The Notion page was "
            "likely restructured/moved (root block id is stale) — refusing to "
            "overwrite data/processed/products with an empty result."
        )
    written_products = 0
    for bid in brand_ids:
        brand_title = title_of(blocks[bid])
        brand_md = render_page_to_markdown(bid, blocks)
        fn = OUT / "brands" / f"{safe_filename(brand_title)}.md"
        fn.write_text(brand_md, encoding="utf-8")

        sku_ids = collect_alias_targets(bid, blocks)
        for sid in sku_ids:
            if sid not in blocks:
                continue
            sku_title = title_of(blocks[sid])
            sku_md = render_page_to_markdown(sid, blocks)
            header = f"<!-- brand: {brand_title} -->\n"
            fn2 = OUT / "products" / f"{safe_filename(brand_title)}__{safe_filename(sku_title)}.md"
            fn2.write_text(header + sku_md, encoding="utf-8")
            written_products += 1
    print(f"Products written: {written_products}")


def build_concern_sets(blocks):
    out_dir = OUT / "concern_sets"
    out_dir.mkdir(parents=True, exist_ok=True)
    concern_ids = direct_page_children(CONCERN_SET_ROOT, blocks)
    print(f"Concern-set pages found: {len(concern_ids)}")
    if not concern_ids:
        raise RuntimeError("No concern-set pages found — CONCERN_SET_ROOT id is likely stale.")
    for cid in concern_ids:
        title = title_of(blocks[cid])
        md = render_page_to_markdown(cid, blocks)
        (out_dir / f"{safe_filename(title)}.md").write_text(md, encoding="utf-8")


def build_academic(blocks):
    out_dir = OUT / "academic"
    out_dir.mkdir(parents=True, exist_ok=True)
    topic_ids = direct_page_children(ACADEMIC_ROOT, blocks)
    print(f"Academic topic pages found: {len(topic_ids)}")
    if not topic_ids:
        raise RuntimeError("No academic pages found — ACADEMIC_ROOT id is likely stale.")
    for tid in topic_ids:
        title = title_of(blocks[tid])
        md = render_page_to_markdown(tid, blocks)
        (out_dir / f"{safe_filename(title)}.md").write_text(md, encoding="utf-8")


def build_sales_tips(blocks):
    md = render_page_to_markdown(SALES_TIPS_ROOT, blocks)
    if len(md) < 100:
        raise RuntimeError("sales_tips.md came back nearly empty — SALES_TIPS_ROOT id is likely stale.")
    (OUT / "sales_tips.md").write_text(md, encoding="utf-8")
    print(f"Sales tips page written ({len(md)} chars)")


def build_glossary(blocks):
    rows = [b for b in blocks.values() if b.get("type") == "page" and b.get("parent_id") == GLOSSARY_COLLECTION_ID]
    print(f"Glossary rows found: {len(rows)}")
    if not rows:
        raise RuntimeError("No glossary rows found — GLOSSARY_COLLECTION_ID is likely stale.")
    out_path = OUT / "glossary.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for r in rows:
            props = r.get("properties", {}) or {}
            rec = {"id": r["id"]}
            for key, val in props.items():
                name = SCHEMA_NAMES.get(key) or LEGACY_NAMES.get(key, key)
                rec[name] = rich_text(val)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main():
    blocks, collections, views = load_raw()
    OUT.mkdir(parents=True, exist_ok=True)
    build_products_and_brands(blocks)
    build_concern_sets(blocks)
    build_academic(blocks)
    build_sales_tips(blocks)
    build_glossary(blocks)


if __name__ == "__main__":
    main()
