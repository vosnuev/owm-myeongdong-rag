"""화장품 성분 미확인 제품 중 웹에서 전성분을 확인한 제품을 appData 에 반영한다.

입력: content/ingredient_evidence.json
  {"items": [{"id": "<노션 페이지 id>", "name": "...", "actives": ["히알루론산", ...],
              "category": "세럼·앰플", "evidence": "공식몰 전성분: ...", "source": "https://...",
              "image_url": "https://..."(선택)}]}

하는 일
1. all_products 의 해당 제품에 ingredients/ing_source="evidence"/ing_evidence 를 넣는다.
2. 성분 섹션(28대 성분)을 다시 맞춘다 (apply_classification.py 와 같은 규칙).
3. image_url 이 있으면 public/img/{id}.webp (800×800) 로 저장한다.

사용:
    python3 tools/apply_evidence.py            # 반영 + 이미지
    python3 tools/apply_evidence.py --dry-run
"""
import argparse
import io
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingredient_rules as rules  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "public", "index.html")
IMG_DIR = os.path.join(ROOT, "public", "img")
EVIDENCE = os.path.join(ROOT, "content", "ingredient_evidence.json")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

SECTION_ORDER = ["히알루론산", "판테놀", "세라마이드", "엑토인", "스쿠알란",
                 "병풀·시카(TECA)", "PDRN", "엑소좀", "사이토카인·EGF", "PDLLA",
                 "줄기세포·인체세포배양액",
                 "나이아신아마이드", "비타민C", "글루타치온", "트라넥삼산", "알부틴", "히드로퀴논",
                 "아데노신", "레티놀·레티날", "펩타이드", "콜라겐", "NMN·NAD",
                 "AHA·BHA·PHA", "세바식", "석시닉", "징크", "마이크로바이옴·발효",
                 "무기자차", "다이어트 원료"]


def load_appdata(path):
    src = open(path, encoding="utf-8").read()
    start = src.index("const appData = ") + len("const appData = ")
    end = src.index("\n    // Derived sections")
    raw = src[start:end].strip()
    if raw.endswith(";"):
        raw = raw[:-1]
    return src, start, end, json.loads(raw)


def og_image(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR"})
    with urllib.request.urlopen(req, timeout=25) as r:
        html = r.read().decode(r.headers.get_content_charset() or "utf-8", errors="replace")
    for pat in (r'property=["\']og:image["\'][^>]*content=["\']([^"\']+)',
                r'content=["\']([^"\']+)["\'][^>]*property=["\']og:image',
                r'name=["\']twitter:image["\'][^>]*content=["\']([^"\']+)'):
        m = re.search(pat, html, re.I)
        if m:
            return m.group(1).replace("&amp;", "&")
    return None


def save_image(url, out, referer=None):
    from PIL import Image
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=40) as r:
        data = r.read()
    im = Image.open(io.BytesIO(data)).convert("RGB")
    side = max(im.size)
    canvas = Image.new("RGB", (side, side), (255, 255, 255))
    canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    canvas = canvas.resize((800, 800), Image.LANCZOS)
    canvas.save(out, "WEBP", quality=88, method=6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-image", action="store_true")
    args = ap.parse_args()

    src, start, end, data = load_appdata(HTML)
    products = data["all_products"]
    by_id = {p["id"]: p for p in products}
    ev = json.load(open(EVIDENCE, encoding="utf-8"))

    applied, cats = 0, 0
    missing = []
    for item in ev["items"]:
        p = by_id.get(item["id"])
        if p is None:
            missing.append(item["name"])
            continue
        actives = [a for a in SECTION_ORDER if a in item["actives"]]
        actives += [a for a in item["actives"] if a not in actives]
        if p.get("ingredients") != actives:
            p["ingredients"] = actives
        p["ing_source"] = "evidence"
        p["ing_evidence"] = item["evidence"]
        for extra_key in ("card_fx", "card_who"):
            if item.get(extra_key):
                p[extra_key] = item[extra_key]
        # 사진이 이미 있거나 받을 예정이면 카드 사진 경로를 연결한다.
        if item.get("image_url") or os.path.exists(os.path.join(IMG_DIR, item["id"] + ".webp")):
            p["image"] = "/img/" + item["id"] + ".webp"
        p.pop("gsub", None)
        if item.get("category") and p.get("category") in (None, "", "미분류", "기타"):
            p["category"] = item["category"]
            cats += 1
        applied += 1

    # rebuild ingredient sections exactly as apply_classification does
    for key, meta in data["ingredients"].items():
        if meta.get("pin"):
            continue
        current = [q["id"] for q in meta.get("products", []) if key in (q.get("ingredients") or [])]
        keep, seen = [], set()
        for pid in current:
            if pid in by_id and pid not in seen:
                keep.append(pid)
                seen.add(pid)
        extra = [q for q in products if q["id"] not in seen and key in (q.get("ingredients") or [])]
        extra.sort(key=lambda q: f"{q.get('brand') or ''} {q.get('name') or ''}")
        meta["products"] = [dict(by_id[pid]) for pid in keep] + [dict(q) for q in extra]
        meta["total_prods"] = len(meta["products"])

    summary = {
        "evidence_items": len(ev["items"]),
        "applied": applied,
        "missing_ids": missing,
        "categories_filled": cats,
        "sections": {k: data["ingredients"][k]["total_prods"] for k in SECTION_ORDER if k in data["ingredients"]},
        "unclassified_beauty": sum(1 for q in products if q.get("gsub") == "beauty"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if args.dry_run:
        return

    payload = json.dumps(data, ensure_ascii=False)
    if "</script" in payload.lower():
        sys.exit("refusing to write: data contains a script terminator")
    open(HTML, "w", encoding="utf-8").write(src[:start] + payload + src[end:])

    os.makedirs(IMG_DIR, exist_ok=True)
    if not args.no_image:
        done = 0
        for item in ev["items"]:
            out = os.path.join(IMG_DIR, item["id"] + ".webp")
            if os.path.exists(out):
                continue
            url = item.get("image_url")
            referer = None
            if not url and item.get("source"):
                try:
                    url = og_image(item["source"])
                    referer = item["source"]
                except Exception as e:
                    print("og ERR", item["name"][:30], type(e).__name__)
                    continue
            if not url:
                continue
            try:
                save_image(url, out, referer)
                done += 1
                print("img", item["id"][:8], item["name"][:30])
            except Exception as e:
                print("img ERR", item["name"][:30], type(e).__name__, str(e)[:60])
        print("images saved", done)


if __name__ == "__main__":
    main()
