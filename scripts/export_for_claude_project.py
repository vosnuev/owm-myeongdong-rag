"""
Consolidate data/processed/ into a small number of files suitable for
uploading to a Claude.ai Project's Knowledge section (Projects cap the
number of files, not total size, so ~300 individual product files need to
become a handful of combined documents instead).

Output: data/claude_project_export/
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PROCESSED = BASE / "data" / "processed"
OUT = BASE / "data" / "claude_project_export"

SCHEMA_DISPLAY_ORDER = ["단어", "영어", "중국어", "일본어", "구분", "상황", "팁", "추천제품", "성분 분류", "성분 태그"]


def combine_markdown_dir(dir_name, out_filename, title):
    files = sorted((PROCESSED / dir_name).glob("*.md"))
    parts = [f"# {title}\n"]
    for f in files:
        parts.append(f"\n\n<!-- ===== {f.stem} ===== -->\n\n" + f.read_text(encoding="utf-8"))
    text = "".join(parts)
    (OUT / out_filename).write_text(text, encoding="utf-8")
    print(f"{out_filename}: {len(files)} files combined, {len(text)} chars")


def combine_single(src_filename, out_filename, title):
    src = PROCESSED / src_filename
    text = f"# {title}\n\n" + src.read_text(encoding="utf-8")
    (OUT / out_filename).write_text(text, encoding="utf-8")
    print(f"{out_filename}: {len(text)} chars")


def build_glossary_markdown():
    rows = []
    with (PROCESSED / "glossary.jsonl").open(encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))

    by_category = {}
    for r in rows:
        cat = r.get("구분", "기타")
        by_category.setdefault(cat, []).append(r)

    parts = ["# 다국어 용어·표현 용어집 (한국어/영어/중국어/일본어)\n"]
    parts.append(
        "\n직원이 외국인 손님에게 성분·증상·시술·표현을 설명할 때 참고하는 용어집입니다. "
        "'단어' 앞에 *가 있으면 필수 암기, 🤰❌가 있으면 임산부 주의 표시입니다.\n"
    )
    for cat, items in sorted(by_category.items(), key=lambda kv: -len(kv[1])):
        parts.append(f"\n\n## {cat} ({len(items)}개)\n")
        for r in items:
            parts.append(f"\n### {r.get('단어', '(제목 없음)')}\n")
            for key in SCHEMA_DISPLAY_ORDER:
                if key in ("단어",):
                    continue
                val = r.get(key)
                if val:
                    parts.append(f"- **{key}**: {val}\n")
            for key, val in r.items():
                if key in SCHEMA_DISPLAY_ORDER or key == "id" or not val:
                    continue
                parts.append(f"- **{key}**: {val}\n")

    text = "".join(parts)
    (OUT / "06_용어집_다국어.md").write_text(text, encoding="utf-8")
    print(f"06_용어집_다국어.md: {len(rows)} rows, {len(text)} chars")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    combine_markdown_dir("concern_sets", "01_고민별_세트_추천.md", "고민별 세트 추천")
    combine_single("sales_tips.md", "02_판매_상담_꿀팁.md", "판매를 도와주는 꿀팁 (응대 흐름·연계 판매 공식)")
    combine_markdown_dir("products", "03_제품_상세정보.md", "제품 상세 정보 (브랜드별 전체 SKU)")
    combine_markdown_dir("brands", "04_브랜드_개요.md", "브랜드 개요 및 세트 구성")
    combine_markdown_dir("academic", "05_학술자료.md", "학술자료 (성분·배경 지식)")
    build_glossary_markdown()
    print("\nDone. Upload the files in data/claude_project_export/ to a Claude.ai Project's Knowledge section.")


if __name__ == "__main__":
    main()
