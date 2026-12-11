"""중복·빈 행 정리 (content/dedupe.json).

- removed 목록의 제품을 all_products·성분 섹션·선케어 카드·진열 위치에서 뺀다.
- merge_into 가 있으면 남는 제품에 성분·고민·한 줄 특징·진열 위치·사진 정보를 합친다.
- 사이트 데이터(public/index.html)와 content/locations.json · public/locations.js 를 고친다.

사용:
    python3 tools/apply_dedupe.py [--dry-run]
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "public", "index.html")
DEDUPE = os.path.join(ROOT, "content", "dedupe.json")
LOCATIONS_JSON = os.path.join(ROOT, "content", "locations.json")
LOCATIONS_JS = os.path.join(ROOT, "public", "locations.js")


def load(path):
    src = open(path, encoding="utf-8").read()
    start = src.index("const appData = ") + len("const appData = ")
    end = src.index("\n    // Derived sections")
    return src, start, end, json.loads(src[start:end].strip().rstrip(";"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    spec = json.load(open(DEDUPE, encoding="utf-8"))
    removed = {item["id"]: item for item in spec["removed"]}
    src, start, end, data = load(HTML)
    before = len(data["all_products"])
    by_id = {p["id"]: p for p in data["all_products"]}

    # 병합: 남는 제품이 비어 있는 값만 채운다.
    for item in spec["removed"]:
        target = by_id.get(item.get("merge_into") or "")
        source = by_id.get(item["id"])
        if not target or not source:
            continue
        for key in ("ingredients", "concerns"):
            if source.get(key) and not target.get(key):
                target[key] = list(source[key])
                if key == "ingredients":
                    target["ing_source"] = source.get("ing_source") or "evidence"
                    target["ing_evidence"] = source.get("ing_evidence") or ""
        for key in ("feature", "image", "sun_type", "category"):
            if source.get(key) and not target.get(key):
                target[key] = source[key]

    products = [p for p in data["all_products"] if p["id"] not in removed]
    for p in products:  # 성분이 있는 제품은 '기타' 묶음에 남기지 않는다
        if p.get("ingredients"):
            p.pop("gsub", None)
    data["all_products"] = products
    keep = {p["id"] for p in products}

    for meta in data["ingredients"].values():
        if meta.get("products"):
            meta["products"] = [p for p in meta["products"] if p["id"] in keep]
            meta["total_prods"] = len(meta["products"])
    if data.get("sun_products"):
        data["sun_products"] = [p for p in data["sun_products"] if p["id"] in keep]

    locations = {}
    if os.path.exists(LOCATIONS_JSON):
        locations = json.load(open(LOCATIONS_JSON, encoding="utf-8"))
        n_before = len(locations)
        for pid in list(locations):
            item = removed.get(pid)
            if item is None:
                continue
            target = item.get("merge_into")
            if target and target in locations and not locations[target]:
                locations[target] = locations[pid]
            del locations[pid]
        if len(locations) != n_before:
            open(LOCATIONS_JS, "w", encoding="utf-8").write(
                '// Generated from Notion 제품 DB "진열 위치" (content/locations.json)\n'
                "window.productOverrides = " + json.dumps(locations, ensure_ascii=False) + ";\n")
            json.dump(locations, open(LOCATIONS_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    summary = {"before": before, "after": len(products), "removed": before - len(products)}
    print(json.dumps(summary, ensure_ascii=False))
    if args.dry_run:
        return
    payload = json.dumps(data, ensure_ascii=False)
    if "</script" in payload.lower():
        raise SystemExit("refusing to write")
    open(HTML, "w", encoding="utf-8").write(src[:start] + payload + src[end:])


if __name__ == "__main__":
    main()
