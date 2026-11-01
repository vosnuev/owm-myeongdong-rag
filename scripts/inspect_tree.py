import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "data" / "raw"
blocks = json.loads((BASE / "blocks.json").read_text(encoding="utf-8"))
collections = json.loads((BASE / "collections.json").read_text(encoding="utf-8"))
collection_views = json.loads((BASE / "collection_views.json").read_text(encoding="utf-8"))


def title_of(block):
    props = block.get("properties", {})
    t = props.get("title")
    if not t:
        return "(no title)"
    return "".join(seg[0] for seg in t if seg)


SECTIONS = {
    "e03bb908-ea65-4ed7-935e-e88af7a8bce3": "포털 사용 설명서",
    "829d2ef4-050a-8091-9e1b-d31be9094b45": "판매를 도와주는 꿀팁",
    "fcf3cc92-0f1b-4503-97ad-56fc5fc4e93b": "제품자료",
    "981e47b4-88a2-4f31-a4c7-45794b96a154": "고민별 세트 추천",
    "5f727fe5-81c0-42a0-b298-be7aac0dbc09": "학술자료",
}


def print_tree(bid, depth=0, max_depth=3, limit=15):
    b = blocks.get(bid)
    if not b:
        print("  " * depth + f"[missing block {bid}]")
        return
    btype = b.get("type")
    label = title_of(b) if btype in ("page",) else btype
    print("  " * depth + f"- ({btype}) {label}  [{bid}]  collection_id={b.get('collection_id')}")
    if depth >= max_depth:
        return
    content = b.get("content", [])
    for i, cid in enumerate(content):
        if i >= limit:
            print("  " * (depth + 1) + f"... ({len(content) - limit} more)")
            break
        print_tree(cid, depth + 1, max_depth, limit)


for bid, name in SECTIONS.items():
    print(f"\n=== {name} ===")
    print_tree(bid, depth=0, max_depth=2, limit=10)

print("\n=== Collections ===")
for cid, c in collections.items():
    print(cid, title_of(c) if c.get("name") is None else c.get("name"), "| schema keys:", list(c.get("schema", {}).keys())[:20])

print("\n=== Collection views (sample) ===")
for i, (vid, v) in enumerate(collection_views.items()):
    if i >= 23:
        break
    print(vid, v.get("type"), v.get("name"), "filter:", json.dumps(v.get("format", {}).get("collection_group_by") or v.get("query2", {}), ensure_ascii=False)[:200])
