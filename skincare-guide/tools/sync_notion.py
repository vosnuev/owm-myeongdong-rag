"""Sync the skincare guide's embedded product data with the Notion 제품 DB export.

Input: a JSON export of the Notion data source f6c5efb5-ffaa-4723-bff9-c4b55f7dfbc9
       (list of pages with `id` and `properties`), e.g. work/owm/notion_latest.json.

What it does
-----------
1. Updates every product already in `public/index.html` (appData) from Notion:
   제품명, 브랜드, 카테고리, 핵심 성분, 고민, 한 줄 특징.
   Empty Notion values never erase an existing guide value.
2. Adds Notion products that carry 핵심 성분 but are not in the guide yet.
3. Rebuilds each of the 26 ingredient sections so that a product appears in exactly the
   sections of its 핵심 성분 list (existing order kept, new products appended).
4. Rebuilds appData.all_products — every Notion row, ingredient or not — so the
   product index, search and admin settings can reach products without 핵심 성분.
   content/dedupe.json(중복·빈 행)과 content/excluded_sets.json(성분 미확인 세트·기획 상품)
   에 있는 행은 이 단계에서 빠진다.
5. Writes content/locations.json (every Notion row with a 진열 위치) and
   public/locations.js (window.productOverrides) from the same export.
6. Writes content/products_snapshot.json, the compact product snapshot used for review.

Usage
-----
    python3 tools/sync_notion.py --notion ../../work/owm/notion_latest.json
    python3 tools/sync_notion.py --notion ... --dry-run
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingredient_rules as rules  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "public", "index.html")
LOCATIONS_JSON = os.path.join(ROOT, "content", "locations.json")
LOCATIONS_JS = os.path.join(ROOT, "public", "locations.js")
SNAPSHOT = os.path.join(ROOT, "content", "products_snapshot.json")
IMG_DIR = os.path.join(ROOT, "public", "img")

FIELDS = ["제품명", "브랜드", "카테고리", "핵심 성분", "고민", "가격", "진열 위치", "한 줄 특징", "주의"]


def load_appdata(html_path):
    src = open(html_path, encoding="utf-8").read()
    start = src.index("const appData = ")
    body_start = start + len("const appData = ")
    end = src.index(";\n", body_start)
    data = json.loads(src[body_start:end])
    return src, body_start, end, data


def bracket_brand(name):
    m = re.match(r"\s*\[([^\]]+)\]", name or "")
    return m.group(1).strip() if m else ""


def fallback_feature(props):
    ings = props.get("핵심 성분") or []
    cons = props.get("고민") or []
    parts = []
    if ings:
        parts.append("핵심 성분 " + ", ".join(ings))
    if cons:
        parts.append("고민 " + "·".join(cons))
    return " · ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notion", required=True, help="Notion data source export JSON")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sun-type", action="append", default=[],
                    metavar="ID=TYPE",
                    help="pin a product's 자차 type (무기자차/유기자차/혼합자차) and add it to the 대표 선케어 카드 list")
    args = ap.parse_args()

    rows = json.load(open(args.notion, encoding="utf-8"))
    # 중복·빈 행(content/dedupe.json)은 사이트 데이터로 가져오지 않는다.
    dedupe_path = os.path.join(ROOT, "content", "dedupe.json")
    dropped = {}
    if os.path.exists(dedupe_path):
        dropped = {item["id"]: item for item in json.load(open(dedupe_path, encoding="utf-8"))["removed"]}
    rows = [r for r in rows if r["id"] not in dropped]
    # 성분 미확인 세트·기획(묶음) 상품(content/excluded_sets.json)도 사이트 데이터로 가져오지 않는다.
    excluded_path = os.path.join(ROOT, "content", "excluded_sets.json")
    if os.path.exists(excluded_path):
        excluded = {item["id"] for item in json.load(open(excluded_path, encoding="utf-8"))["removed"]}
        rows = [r for r in rows if r["id"] not in excluded]
    by_id = {r["id"]: r["properties"] for r in rows}

    src, body_start, end, data = load_appdata(HTML)
    images = {f[:-5] for f in os.listdir(IMG_DIR) if f.endswith(".webp")}

    # ---- master product map from every place a product currently lives ----
    master = {}
    order = []
    for meta in data["ingredients"].values():
        for p in meta.get("products", []):
            if p["id"] not in master:
                master[p["id"]] = dict(p)
                order.append(p["id"])
    for p in data.get("sun_products", []):
        if p["id"] not in master:
            master[p["id"]] = dict(p)
            order.append(p["id"])

    updated = {k: 0 for k in ("제품명", "브랜드", "카테고리", "핵심 성분", "고민", "한 줄 특징")}
    missing_rows = []

    def apply_notion(prod, props, is_new=False):
        changed = set()
        if props.get("제품명") and prod.get("name") != props["제품명"]:
            prod["name"] = props["제품명"]
            changed.add("제품명")
        brand = props.get("브랜드") or bracket_brand(prod.get("name"))
        if brand and prod.get("brand") != brand:
            prod["brand"] = brand
            changed.add("브랜드")
        if props.get("카테고리") and prod.get("category") != props["카테고리"]:
            prod["category"] = props["카테고리"]
            changed.add("카테고리")
        if props.get("핵심 성분") and prod.get("ingredients") != props["핵심 성분"]:
            prod["ingredients"] = list(props["핵심 성분"])
            changed.add("핵심 성분")
        if props.get("고민") and prod.get("concerns") != props["고민"]:
            prod["concerns"] = list(props["고민"])
            changed.add("고민")
        feature = props.get("한 줄 특징")
        if not feature and is_new:
            feature = fallback_feature(props)
        if feature and prod.get("feature") != feature:
            prod["feature"] = feature
            changed.add("한 줄 특징")
        prod.setdefault("concerns", [])
        prod.setdefault("ingredients", [])
        return changed

    for pid, prod in master.items():
        props = by_id.get(pid)
        if props is None:
            missing_rows.append(prod.get("name"))
            continue
        for key in apply_notion(prod, props):
            updated[key] += 1
        if pid in dropped:  # 남는 제품으로 값만 넘긴다(행 자체는 제외)
            target = master.get(dropped[pid].get("merge_into") or "")
            if target:
                for key in ("ingredients", "concerns"):
                    if prod.get(key) and not target.get(key):
                        target[key] = list(prod[key])
        if not prod.get("image") and pid in images:
            prod["image"] = f"/img/{pid}.webp"

    # ---- new products that have 핵심 성분 but are not in the guide ----
    known = set(master)
    added = []
    for r in rows:
        pid, props = r["id"], r["properties"]
        if pid in known or not props.get("핵심 성분"):
            continue
        prod = {"id": pid, "name": props.get("제품명") or "",
                "brand": props.get("브랜드") or bracket_brand(props.get("제품명"))}
        if props.get("카테고리"):
            prod["category"] = props["카테고리"]
        if pid in images:
            prod["image"] = f"/img/{pid}.webp"
        apply_notion(prod, props, is_new=True)
        prod.setdefault("feature", "")
        master[pid] = prod
        order.append(pid)
        known.add(pid)
        added.append(prod)

    # (ingredient sections are rebuilt further down, after every Notion row — including the
    #  products we can place by product name — is in appData.all_products)

    # ---- pinned sun types - the product lands in the 선케어 cards and the 유기/무기/혼합 sections ----
    for spec in args.sun_type:
        pid, _, sun_type = spec.partition("=")
        if pid not in master:
            sys.exit(f"unknown product id for --sun-type: {pid}")
        master[pid]["sun_type"] = sun_type
        for meta in data["ingredients"].values():
            for p in meta.get("products", []):
                if p["id"] == pid:
                    p["sun_type"] = sun_type

    # ---- sun products (representative sunscreen cards) refreshed from Notion ----
    sun_ids = [p["id"] for p in data.get("sun_products", [])]
    for pid, prod in master.items():
        if prod.get("sun_type") and pid not in sun_ids:
            sun_ids.append(pid)
    data["sun_products"] = [dict(master[pid]) for pid in sun_ids if pid in master]
    for p in data["sun_products"]:
        p.setdefault("sun_type", master[p["id"]].get("sun_type"))

    # ---- every Notion row, ingredient or not: the full product index ----
    # Products keep only the values Notion actually holds; nothing is invented.
    all_products = []
    for r in rows:
        pid, props = r["id"], r["properties"]
        base = master.get(pid)
        if base:
            prod = {k: base[k] for k in ("id", "name", "brand", "category", "feature", "concerns", "ingredients", "image", "sun_type") if base.get(k)}
            prod["id"] = pid
        else:
            prod = {"id": pid, "name": props.get("제품명") or "",
                    "brand": props.get("브랜드") or bracket_brand(props.get("제품명"))}
            if props.get("카테고리"):
                prod["category"] = props["카테고리"]
            if props.get("핵심 성분"):
                prod["ingredients"] = list(props["핵심 성분"])
            if props.get("고민"):
                prod["concerns"] = list(props["고민"])
            if props.get("한 줄 특징"):
                prod["feature"] = props["한 줄 특징"]
            if pid in images:
                prod["image"] = f"/img/{pid}.webp"
        prod.setdefault("category", "미분류")  # display grouping only
        if master.get(pid, {}).get("sun_type"):
            prod["sun_type"] = master[pid]["sun_type"]
        all_products.append(prod)
    data["all_products"] = all_products

    # ---- products without a Notion 핵심 성분: place what we can prove from the product name,
    #      everything else into a 기타 group (tools/ingredient_rules.py holds the rules) ----
    auto = {"placed": 0, "groups": {}}
    for prod in all_products:
        # 노션에 핵심 성분이 있는 행만 '노션 등록'으로 둔다. 없는 행은 규칙으로 다시 계산한다.
        if (by_id.get(prod["id"]) or {}).get("핵심 성분"):
            prod.pop("ing_source", None)
            prod.pop("ing_evidence", None)
            prod.pop("gsub", None)
            continue
        prod.pop("ingredients", None)
        result = rules.classify(prod.get("name") or "", prod.get("brand") or "", prod.get("category") or "")
        if result["ingredients"]:
            prod["ingredients"] = result["ingredients"]
            prod["ing_source"] = "inferred"
            prod["ing_evidence"] = result["evidence"]
            auto["placed"] += 1
        else:
            prod["gsub"] = result["group"]
            auto["groups"][result["group"]] = auto["groups"].get(result["group"], 0) + 1

    # ---- rebuild ingredient sections: curated order first, then new matches by brand/name ----
    prod_by_id = {p["id"]: p for p in all_products}
    section_added = 0
    for ing, meta in data["ingredients"].items():
        if meta.get("pin"):  # 손수 고른 섹션(예: 리투오 ECM)은 그대로 둔다
            meta["total_prods"] = len(meta.get("products", []))
            continue
        current = [p["id"] for p in meta.get("products", [])]
        keep = [pid for pid in current
                if pid in prod_by_id and ing in (prod_by_id[pid].get("ingredients") or [])]
        keep_set = set(keep)
        append = [p for p in all_products
                  if p["id"] not in keep_set and ing in (p.get("ingredients") or [])]
        append.sort(key=lambda p: f"{p.get('brand') or ''} {p.get('name') or ''}")
        section_added += len(append)
        meta["products"] = [dict(prod_by_id[pid]) for pid in keep] + [dict(p) for p in append]
        meta["total_prods"] = len(meta["products"])

    # ---- locations: every row with a 진열 위치 ----
    locations = {}
    for r in rows:
        loc = (r["properties"].get("진열 위치") or "").strip()
        if loc:
            locations[r["id"]] = {"location": loc}

    # ---- compact snapshot for review / diffs ----
    snapshot = []
    for r in rows:
        props = r["properties"]
        if not (props.get("핵심 성분") or props.get("카테고리")):
            continue
        snapshot.append({
            "id": r["id"],
            **{k: props.get(k) for k in ("제품명", "브랜드", "카테고리", "핵심 성분", "고민", "가격", "진열 위치", "한 줄 특징", "주의")},
        })

    summary = {
        "notion_rows": len(rows),
        "sun_products": len(data["sun_products"]),
        "guide_products": len(master),
        "all_products": len(all_products),
        "all_products_without_ingredient": sum(1 for p in all_products if not p.get("ingredients")),
        "products_in_sections": sum(len(m["products"]) for m in data["ingredients"].values()),
        "sections": len(data["ingredients"]),
        "auto_classified": auto["placed"],
        "other_groups": auto["groups"],
        "added_products": len(added),
        "added_product_names": [p["name"] for p in added],
        "field_updates": updated,
        "missing_notion_rows": missing_rows,
        "locations": len(locations),
        "images": len(images),
        "products_without_image": [p["name"] for p in master.values() if p["id"] not in images],
    }

    if args.dry_run:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        return

    new_json = json.dumps(data, ensure_ascii=False)
    if "</script" in new_json.lower():
        sys.exit("refusing to write: data contains a script terminator")
    out = src[:body_start] + new_json + src[end:]
    open(HTML, "w", encoding="utf-8").write(out)

    json.dump(locations, open(LOCATIONS_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(LOCATIONS_JS, "w", encoding="utf-8").write(
        '// Generated from Notion 제품 DB "진열 위치" (content/locations.json)\n'
        "window.productOverrides = " + json.dumps(locations, ensure_ascii=False) + ";\n")
    json.dump(snapshot, open(SNAPSHOT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
