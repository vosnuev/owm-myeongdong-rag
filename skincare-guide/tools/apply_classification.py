"""Fill the ingredient sections of the installed app with every product we can place.

Reads public/index.html (appData), classifies products whose 노션 핵심 성분 is empty with
tools/ingredient_rules.py, rebuilds the 26 ingredient sections, tags the remaining products
with a 기타 group, and writes:

* public/index.html — updated appData
* content/ingredient_classification.json — per-product evidence for review

Usage:
    python3 tools/apply_classification.py            # write
    python3 tools/apply_classification.py --dry-run  # summary only
"""
import argparse
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingredient_rules as rules  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "public", "index.html")
REPORT = os.path.join(ROOT, "content", "ingredient_classification.json")

SECTION_KEYS = [  # the 26 guide ingredients, in guide order
    "히알루론산", "판테놀", "세라마이드", "엑토인", "스쿠알란",
    "병풀·시카(TECA)", "PDRN", "엑소좀", "사이토카인·EGF", "PDLLA",
    "나이아신아마이드", "비타민C", "글루타치온", "트라넥삼산", "알부틴", "히드로퀴논",
    "아데노신", "레티놀·레티날", "펩타이드", "콜라겐", "NMN·NAD",
    "AHA·BHA·PHA", "징크", "마이크로바이옴·발효",
    "무기자차", "다이어트 원료",
]


def load_appdata(html_path):
    src = open(html_path, encoding="utf-8").read()
    start = src.index("const appData = ") + len("const appData = ")
    end = src.index(";\n", start)
    return src, start, end, json.loads(src[start:end])


def sort_key(product):
    return f"{product.get('brand') or ''} {product.get('name') or ''}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    src, start, end, data = load_appdata(HTML)
    products = data["all_products"]

    inferred, others = {}, {}
    for product in products:
        if product.get("ingredients"):
            product.pop("ing_source", None) if product.get("ing_source") == "notion" else None
            continue
        result = rules.classify(product.get("name") or "", product.get("brand") or "",
                                product.get("category") or "")
        if result["ingredients"]:
            product["ingredients"] = result["ingredients"]
            product["ing_source"] = "inferred"
            product["ing_evidence"] = result["evidence"]
            inferred[product["id"]] = result
        else:
            product["gsub"] = result["group"]
            others[product["id"]] = result

    # rebuild the ingredient sections: keep curated order, then append the new matches
    added_per_section = {}
    for key in SECTION_KEYS:
        meta = data["ingredients"].get(key)
        if meta is None or meta.get("pin"):
            continue
        current = [p["id"] for p in meta.get("products", []) if key in (p.get("ingredients") or [])]
        seen = set(current)
        extra = [p for p in products
                 if p["id"] not in seen and key in (p.get("ingredients") or [])]
        extra.sort(key=sort_key)
        by_id = {p["id"]: p for p in products}
        keep = [by_id[pid] for pid in current if pid in by_id]
        meta["products"] = keep + [dict(p) for p in extra]
        meta["total_prods"] = len(meta["products"])
        added_per_section[key] = len(extra)

    def real(p):
        return bool(p.get("ingredients")) and p.get("ing_source") != "inferred"

    notion_count = sum(1 for p in products if real(p))
    inferred_count = sum(1 for p in products if p.get("ing_source") == "inferred")
    group_counts = Counter(p.get("gsub") for p in products if not p.get("ingredients"))
    unique_in_sections = {p["id"] for meta in data["ingredients"].values() for p in meta.get("products", [])}
    unique_other = {p["id"] for p in products if not p.get("ingredients")}

    summary = {
        "products_total": len(products),
        "notion_tagged": notion_count,
        "auto_classified": inferred_count,
        "unclassified": sum(group_counts.values()),
        "section_sizes": {k: data["ingredients"][k]["total_prods"] for k in SECTION_KEYS if k in data["ingredients"]},
        "section_added": added_per_section,
        "other_groups": dict(group_counts),
        "unique_ids_in_sections": len(unique_in_sections),
        "unique_ids_in_other": len(unique_other),
        "unique_ids_total": len(unique_in_sections | unique_other),
        "duplicate_or_missing": len(products) - len(unique_in_sections | unique_other),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))

    if args.dry_run:
        return

    payload = json.dumps(data, ensure_ascii=False)
    if "</script" in payload.lower():
        sys.exit("refusing to write: data contains a script terminator")
    open(HTML, "w", encoding="utf-8").write(src[:start] + payload + src[end:])

    report = {
        "summary": summary,
        "by_ingredient": {
            key: [{"id": p["id"], "name": p.get("name"), "evidence": p.get("ing_evidence")}
                  for p in data["ingredients"].get(key, {}).get("products", [])
                  if p.get("ing_source") == "inferred"]
            for key in SECTION_KEYS if key in data["ingredients"]
        },
        "products": [
            {
                "id": p["id"], "name": p.get("name"), "brand": p.get("brand") or "",
                "ingredients": p.get("ingredients") or [], "source": p.get("ing_source") or "",
                "evidence": p.get("ing_evidence") or "", "group": p.get("gsub") or "",
            }
            for p in products
        ],
    }
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
