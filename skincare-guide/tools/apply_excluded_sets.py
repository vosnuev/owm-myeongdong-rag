"""성분 미확인 세트·기획(묶음) 상품 제외 (content/excluded_sets.json).

- removed 목록의 제품을 all_products · 성분 섹션 · 선케어 카드에서 뺀다.
- content/locations.json · public/locations.js 의 진열 위치와
  public/product-details.json 의 상세 설명도 같이 지운다.
- 노션 제품 DB 행은 건드리지 않는다(사이트 데이터만).

사용:
    python3 tools/apply_excluded_sets.py [--dry-run]
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "public", "index.html")
EXCLUDED = os.path.join(ROOT, "content", "excluded_sets.json")
LOCATIONS_JSON = os.path.join(ROOT, "content", "locations.json")
LOCATIONS_JS = os.path.join(ROOT, "public", "locations.js")
DETAILS = os.path.join(ROOT, "public", "product-details.json")


def load(path):
    src = open(path, encoding="utf-8").read()
    start = src.index("const appData = ") + len("const appData = ")
    end = src.index("\n    // Derived sections")
    return src, start, end, json.loads(src[start:end].strip().rstrip(";"))


def load_app(path):
    src = open(path, encoding="utf-8").read()
    start = src.index("const appData = ") + len("const appData = ")
    end = src.index(";\n", start)
    return src, start, end, json.loads(src[start:end])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    spec = json.load(open(EXCLUDED, encoding="utf-8"))
    removed = {item["id"]: item for item in spec["removed"]}
    src, start, end, data = load(HTML)
    before = len(data["all_products"])
    before_beauty = sum(1 for p in data["all_products"] if p.get("gsub") == "beauty")

    products = [p for p in data["all_products"] if p["id"] not in removed]
    data["all_products"] = products
    keep = {p["id"] for p in products}

    for meta in data["ingredients"].values():
        if meta.get("products"):
            meta["products"] = [p for p in meta["products"] if p["id"] in keep]
            meta["total_prods"] = len(meta["products"])
    if data.get("sun_products"):
        data["sun_products"] = [p for p in data["sun_products"] if p["id"] in keep]

    after_beauty = sum(1 for p in products if p.get("gsub") == "beauty")
    gone = [pid for pid in removed if pid not in keep]
    absent = [pid for pid in removed if pid in keep]

    summary = {
        "before": before, "after": len(products), "removed": before - len(products),
        "beauty_before": before_beauty, "beauty_after": after_beauty,
        "excluded_list": len(removed), "removed_ids_hit": len(gone),
        "excluded_not_in_site": [removed[pid]["name"] for pid in absent],
    }

    if args.dry_run:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        return

    # 진열 위치
    if os.path.exists(LOCATIONS_JSON):
        locations = json.load(open(LOCATIONS_JSON, encoding="utf-8"))
        n_before = len(locations)
        for pid in list(locations):
            if pid in removed:
                del locations[pid]
        if len(locations) != n_before:
            json.dump(locations, open(LOCATIONS_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            open(LOCATIONS_JS, "w", encoding="utf-8").write(
                '// Generated from Notion 제품 DB "진열 위치" (content/locations.json)\n'
                "window.productOverrides = " + json.dumps(locations, ensure_ascii=False) + ";\n")
            summary["locations_removed"] = n_before - len(locations)

    # 제품 상세 설명
    if os.path.exists(DETAILS):
        details = json.load(open(DETAILS, encoding="utf-8"))
        n_before = len(details)
        for pid in list(details):
            if pid in removed:
                del details[pid]
        json.dump(details, open(DETAILS, "w", encoding="utf-8"), ensure_ascii=False)
        summary["details_removed"] = n_before - len(details)

    payload = json.dumps(data, ensure_ascii=False)
    if "</script" in payload.lower():
        raise SystemExit("refusing to write")
    open(HTML, "w", encoding="utf-8").write(src[:start] + payload + src[end:])

    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
