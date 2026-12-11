"""성분 섹션 2개를 appData 에 추가한다 (2026-12-11).

1) 줄기세포·인체세포배양액 (Stem Cell / Conditioned Media) — 카테고리 2
2) 리투오 ECM (Re2O ECM) — 카테고리 2, 엘라비에 리투오 코스메틱 3종 고정(pin)

이미 있으면 내용만 갱신한다. 사용:
    python3 tools/add_stemcell_section.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "public", "index.html")
CAT2 = "2. 피부 진정 & 리페어 재생"

STEM = "줄기세포·인체세포배양액"
RE2O = "리투오 ECM"

# 인체줄기세포배양액·캘러스배양 근거가 있는 제품 (노션 상세/공식 표기)
STEM_PRODUCTS = {
    "414a1444-1ada-8194-ab3c-c15305b18a50": "인체줄기세포배양액 2% (노션 상세·예스스타일 전성분: Human Stem Cell Conditioned Media)",
    "414a1444-1ada-819a-bd0d-e4508473e6f3": "에델바이스캘러스배양추출물 (노션 상세 성분표)",
    "414a1444-1ada-8145-9904-f1ba2c68e8b5": "병풀캘러스세포외소포 50ppm (노션 상세·브랜드 표기)",
}
RE2O_IDS = [
    "42aa1444-1ada-818f-8145-fb7d39f6916c",  # 스킨핏 비비
    "42aa1444-1ada-81ca-ba0f-e19e130c07e5",  # 부스터 크림
    "42aa1444-1ada-81cc-8955-e94b69a5a6bd",  # 액티브 앰플
]


def clean_svg(steps):
    out = ['<svg viewBox="0 0 540 130" class="w-full h-auto">',
           '      <rect x="2" y="2" width="536" height="126" rx="8" fill="#FFFFFF" stroke="#E6E0D4" stroke-width="1"/>']
    x = 20
    for i, (ko, en) in enumerate(steps):
        out.append(f'''      <g transform="translate({x}, 20)">
        <circle cx="20" cy="24" r="14" fill="#EEF3EE" stroke="#A3B59D" stroke-width="1.2"/>
        <text x="20" y="28" text-anchor="middle" fill="#4E6B52" font-size="11" font-weight="bold">{i + 1:02d}</text>
        <text x="44" y="20" fill="#1E2420" font-size="11" font-weight="700">{en}</text>
        <text x="44" y="36" fill="#667068" font-size="10">{ko}</text>
      </g>''')
        if i < 2:
            out.append(f'      <path d="M {x + 155} 44 L {x + 175} 44" stroke="#A3B59D" stroke-width="1.5" stroke-dasharray="3 3"/>')
        x += 185
    out.append("    </svg>")
    return "\n".join(out)


def diagram_svg(title, a, b, c):
    return ('<svg viewBox="0 0 460 140" class="w-full h-auto">\n'
            '  <rect x="10" y="10" width="440" height="120" rx="12" fill="#0F172A" stroke="#059669" stroke-width="1.5"/>\n'
            f'  <text x="30" y="32" fill="#34D399" font-size="10" font-weight="bold">{title}</text>\n'
            '  <circle cx="60" cy="80" r="14" fill="#34D399"/>\n'
            '  <circle cx="90" cy="80" r="14" fill="#34D399"/>\n'
            '  <text x="75" y="112" text-anchor="middle" fill="#A7F3D0" font-size="8.5">CONDITIONED MEDIA</text>\n'
            '  <path d="M 125 80 L 190 80" stroke="#34D399" stroke-width="3"/>\n'
            '  <rect x="220" y="55" width="210" height="55" rx="8" fill="#1E293B" stroke="#059669"/>\n'
            f'  <text x="325" y="78" text-anchor="middle" fill="#34D399" font-size="11" font-weight="bold">{b}</text>\n'
            f'  <text x="325" y="96" text-anchor="middle" fill="#CBD5E1" font-size="9.5">{c}</text>\n'
            '</svg>')


def section(en, sub, concerns, title_en, title_ko, steps, effect, bullets, products, pin=False):
    effect_bullet = effect[0]
    meta = {
        "en": en, "sub": sub, "cat": CAT2, "theme": "emerald", "badge_color": "emerald",
        "concerns": concerns,
        "infographic": {
            "title_en": title_en, "title_ko": title_ko,
            "steps": [{"icon": icon, "en": e, "ko": k} for icon, (k, e) in zip(["🧬", "📨", "✨"], steps)],
            "diagram_svg": diagram_svg(title_en, title_ko, bullets["talk"][0], effect[0][:26]),
            "clean_svg": clean_svg(steps),
        },
        "bullets": [
            {"label": "바르는 순서 (Routine)", "val": bullets["routine"][0]},
            {"label": "찰떡 궁합 (Best Match)", "val": bullets["match"][0]},
            {"label": "주의 사항 (Caution)", "val": bullets["caution"][0]},
            {"label": "추천 대상 (Target)", "val": bullets["target"][0]},
            {"label": "상담 한마디 (Sales Talk)", "val": bullets["talk"][0]},
        ],
        "products": products, "total_prods": len(products),
        "easy": {
            "steps": [list(s) for s in steps],
            "effect": list(effect),
            "bullets": {k: list(v) for k, v in bullets.items()},
        },
    }
    if pin:
        meta["pin"] = True
    return meta


def main():
    src = open(HTML, encoding="utf-8").read()
    start = src.index("const appData = ") + len("const appData = ")
    end = src.index("\n    // Derived sections")
    raw = src[start:end].strip()
    data = json.loads(raw.rstrip(";"))
    by_id = {p["id"]: p for p in data["all_products"]}

    # 1) 줄기세포 성분 태그
    for pid, note in STEM_PRODUCTS.items():
        p = by_id[pid]
        ings = [i for i in (p.get("ingredients") or []) if i != STEM]
        ings.append(STEM)
        p["ingredients"] = ings
        p["ing_source"] = "evidence"
        p["ing_evidence"] = note
        p.pop("gsub", None)

    stem_products = [dict(by_id[pid]) for pid in STEM_PRODUCTS if pid in by_id]
    data["ingredients"][STEM] = section(
        en="Stem Cell / Conditioned Media",
        sub="인체줄기세포배양액 · 캘러스배양 — 세포가 만든 성장 인자로 재생 환경 만들기",
        concerns=["탄력·주름", "속건조·보습", "시술 후 회복"],
        title_en="CELL CULTURE SIGNAL",
        title_ko="세포 배양액의 재생 신호",
        steps=[
            ("배양액에 담긴 성장 인자", "Growth factors in conditioned media"),
            ("피부 세포에 회복 신호 전달", "Signals reach skin cells"),
            ("재생 환경을 만들어 탄력 회복", "Supports the skin's own repair"),
        ],
        effect=("세포 유래 성장 인자로 재생 환경을 돕는 고기능성 케어",
                "Cell-derived growth factors support the skin's repair environment"),
        bullets={
            "routine": ("세안 후 첫 단계(부스터·앰플) ➔ 크림으로 마무리",
                        "After cleansing: booster or ampoule ➔ cream"),
            "match": ("펩타이드·PDRN·콜라겐 제품과 함께 쓰면 재생 케어가 이어져요",
                      "Pairs with peptide, PDRN or collagen products"),
            "caution": ("인체 유래 원료는 제품 표기의 유래·함량을 확인하고, 민감 피부는 소량부터",
                        "Check the origin and amount on the label; start small on sensitive skin"),
            "target": ("시술 후 건조·탄력 저하가 오래가는 고객",
                       "Customers with lasting dryness or laxity after procedures"),
            "talk": ("줄기세포가 만든 성장 인자를 담아 피부가 스스로 회복할 환경을 만들어 줍니다.",
                     "It delivers growth factors from cultured cells to support the skin's own repair."),
        },
        products=stem_products,
    )

    re2o_products = [dict(by_id[pid]) for pid in RE2O_IDS if pid in by_id]
    data["ingredients"][RE2O] = section(
        en="Re2O ECM",
        sub="엘라비에 리투오 — 콜라겐·엘라스틴 ECM으로 진피 구조를 채우는 홈케어",
        concerns=["탄력·주름", "모공·피부결", "속건조·보습"],
        title_en="ECM STRUCTURE CARE",
        title_ko="ECM 구조 채우기",
        steps=[
            ("ECM(세포외기질) 성분 도포", "ECM ingredients applied"),
            ("진피 구조 성분을 직접 보충", "Replenishes dermal structure"),
            ("탄력·결·모공을 함께 케어", "Firms texture and pores"),
        ],
        effect=("콜라겐·엘라스틴 ECM으로 진피 구조를 채우는 리페어 라인",
                "A repair line that replenishes collagen and elastin ECM"),
        bullets={
            "routine": ("토너 다음 앰플 ➔ 부스터 크림 순서로 층층이",
                        "Toner ➔ ampoule ➔ booster cream, layered"),
            "match": ("리투오 이씨엠 라인끼리 같은 라인으로 사용하면 구조 케어가 이어져요",
                      "Use the Re2O ECM line together"),
            "caution": ("리투오(Re2O)는 인체조직 기반 스킨부스터로 시술용이며, 매장 판매는 코스메틱 라인(엘라비에)입니다",
                        "Re2O injectable is a clinic procedure; the store sells the Elravie cosmetic line"),
            "target": ("모공·잔주름·피부결이 한꺼번에 고민인 고객",
                       "Customers concerned with pores, fine lines and texture at once"),
            "talk": ("시술에 쓰는 ECM 원리를 홈케어로 옮긴 라인이에요. 콜라겐·엘라스틴으로 진피 구조를 채워 줍니다.",
                     "It brings the ECM concept used in procedures to home care, replenishing collagen and elastin."),
        },
        products=re2o_products,
        pin=True,
    )

    cat2 = next(c for c in data["categories"] if c["name"] == CAT2)
    for key in (STEM, RE2O):
        if key not in cat2["ingredients"]:
            cat2["ingredients"].append(key)

    payload = json.dumps(data, ensure_ascii=False)
    if "</script" in payload.lower():
        raise SystemExit("refusing to write")
    open(HTML, "w", encoding="utf-8").write(src[:start] + payload + src[end:])
    print(json.dumps({"stem": len(stem_products), "re2o": len(re2o_products),
                      "cat2": cat2["ingredients"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
