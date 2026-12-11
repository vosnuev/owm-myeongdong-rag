"""웹에서 확인한 전성분을 근거 기록(JSONL)으로 남긴다.

입력(JSON 파일): [{"name": "<제품명 그대로>", "source": "<근거 URL>", "category": "선케어"(선택),
                   "actives": [...](선택, 생략하면 페이지에서 자동 추출), "evidence": "(선택)"}, ...]

동작
- 제품명으로 all_products 에서 id/브랜드를 찾는다.
- source 페이지에서 전성분을 뽑아 28대 성분으로 매핑한다(actives 를 주면 그대로 쓴다).
- 결과를 /workspace/work/tmp/ev.jsonl 에 덧붙인다.

사용:
    python3 tools/record_evidence.py /workspace/work/tmp/batch.json
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingredient_extract as ie  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "public", "index.html")
OUT = "/workspace/work/tmp/ev.jsonl"

CAT_RULES = [
    ("선케어", ["선크림", "선스틱", "선세럼", "선쿠션", "선 로션", "선로션", "선 에센스", "선이에스에스", "선이에스", "선케어", "선스프레이", "선패치"]),
    ("토너·미스트", ["토너", "미스트", "스킨"]),
    ("세럼·앰플", ["세럼", "앰플", "에센스", "부스터", "샷", "액티브"]),
    ("크림·로션", ["크림", "로션", "밤", "플루이드", "에멀전", "에멀젼", "젤"]),
    ("마스크·패치·패드", ["마스크", "팩", "패치", "패드"]),
    ("클렌저", ["클렌저", "클렌징", "워시", "폼", "필링", "오일"]),
    ("아이크림", ["아이크림", "아이 패치", "아이패치"]),
    ("립", ["립밤", "립 오일", "립오일", "립마스크", "립 세럼", "틴티드"]),
    ("두피·헤어", ["샴푸", "트리트먼트", "헤어", "스칼프", "두피", "컨디셔너"]),
    ("메이크업", ["쿠션", "비비", "파운데이션", "파우더", "아이섀도", "치크", "립스틱"]),
]


def load_products():
    src = open(HTML, encoding="utf-8").read()
    i = src.index("const appData = ") + len("const appData = ")
    return {p["name"]: p for p in json.loads(src[i:src.index("\n    // Derived sections")].strip().rstrip(";"))["all_products"]}


def guess_category(name, current):
    if current and current != "미분류":
        return current
    for cat, words in CAT_RULES:
        if any(w in name for w in words):
            return cat
    return "기타"


def main():
    items = json.load(open(sys.argv[1], encoding="utf-8"))
    products = load_products()
    rows = []
    for it in items:
        p = products.get(it["name"])
        if not p:
            print("MISSING", it["name"])
            continue
        actives = it.get("actives")
        count = None
        if not actives:
            html = ie.fetch(it["source"])
            names = ie.glowpick_ingredients(html) if "glowpick.com" in it["source"] else []
            if len(names) < 5:
                names = ie.text_ingredients(html)
            count = len(names)
            actives = ie.classify(names)
        if not actives:
            print("NO-ACTIVES", it["name"])
            continue
        evidence = it.get("evidence") or (
            f"{'글로우픽' if 'glowpick' in it['source'] else '제품 페이지'} 전성분 {count}개 기준: "
            + ", ".join(actives))
        rows.append({"id": p["id"], "name": it["name"], "brand": p.get("brand") or "",
                     "actives": actives, "category": guess_category(it["name"], it.get("category") or p.get("category")),
                     "evidence": evidence, "source": it["source"]})
        print("OK", it["name"][:40], "->", actives)
    with open(OUT, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("recorded", len(rows))


if __name__ == "__main__":
    main()
