#!/usr/bin/env python3
"""
OWM 명동플래그십 판매 상담 RAG CLI.

Usage:
    infisical run --env=dev -- python3 ask.py "40대 여성, 건조하고 홍조 있음"
    python3 ask.py              (interactive loop; reads ANTHROPIC_API_KEY from env)

Answers are grounded ONLY in data/processed/ (crawled from the staff Notion).
No product, price, or claim is invented outside that corpus.
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))


def load_dotenv(path):
    """Tiny .env loader (KEY=VALUE per line) — avoids adding a dependency just for this."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv(Path(__file__).resolve().parent / ".env")

from index import build_product_index, load_all_chunks, BigramSearch, PROCESSED  # noqa: E402

SYSTEM_PROMPT_HEADER = """당신은 명동 OWM 플래그십 약국 직원이 손님(주로 외국인 관광객) 응대를 위해 참고하는 판매 상담 보조 에이전트입니다.

## 절대 규칙
1. 아래에 주어진 "참고 자료"에 있는 내용만 근거로 답하세요. 자료에 없는 효능·성분·가격·재고는 절대 지어내지 마세요.
2. 자료에서 답을 찾을 수 없으면 "제공된 자료에는 없는 내용입니다"라고 명확히 말하세요.
3. 의약품 성분, 부작용, 임신·소아·복용약 관련 질문은 반드시 "약사에게 연결하세요"라고 안내하세요.
4. 효능은 확정적으로 말하지 말고 "도움을 줄 수 있습니다", "개인차가 있을 수 있습니다" 같은 표현을 쓰세요 (자료의 안내 방침).
5. 외국인 손님 응대용이면, 한국어 설명 + 영어(또는 요청된 언어) 상담 멘트를 함께 제시하세요. 자료에 이미 영어 표현이 있으면 그걸 그대로 쓰세요.

## 답변 형식
- 추천 제품 (브랜드+제품명, 가격, 핵심 성분/효능)
- 추천 이유 (손님 특징과 매칭되는 포인트)
- 상담 멘트 (바로 손님에게 할 수 있는 말, 한국어+영어)
- 주의사항 (있다면)

## 참고 자료: 고민별 세트 추천 (전체)
"""


def load_concern_sets_block():
    parts = []
    for path in sorted((PROCESSED / "concern_sets").glob("*.md")):
        parts.append(path.read_text(encoding="utf-8"))
    return "\n\n---\n\n".join(parts)


def load_sales_tips_block():
    p = PROCESSED / "sales_tips.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def build_system_prompt():
    return (
        SYSTEM_PROMPT_HEADER
        + load_concern_sets_block()
        + "\n\n## 참고 자료: 판매를 도와주는 꿀팁 (응대 흐름, 연계 판매 공식)\n"
        + load_sales_tips_block()
    )


def retrieve_extra_context(query, search_index, top_k=6):
    """Pull in product-detail pages / glossary rows relevant to this query,
    beyond what's already in the always-on system prompt (concern sets + sales tips)."""
    results = search_index.search(query, top_k=top_k)
    blocks = []
    for r in results:
        blocks.append(f"### [{r['source']}] {Path(r['path']).stem}\n{r['text'][:2000]}")
    return "\n\n".join(blocks)


BRACKET_PATTERN = re.compile(r"\[[^\[\]]+\]")


def unverified_product_mentions(answer_text, known_titles):
    """Flag lines in the model's answer that look like a product reference
    ("[brand] ...") but don't contain any title we actually indexed — a cheap
    signal that the model may be inventing or misremembering a product name."""
    flagged = []
    for line in answer_text.splitlines():
        if not BRACKET_PATTERN.search(line):
            continue
        if any(title in line for title in known_titles):
            continue
        flagged.append(line.strip())
    return flagged


def main():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ANTHROPIC_API_KEY 환경변수가 없습니다. 예:")
        print("  infisical run --env=dev -- python3 ask.py \"...\"")
        sys.exit(1)

    try:
        import anthropic
    except ImportError:
        print("anthropic 패키지가 필요합니다: .venv/bin/pip install anthropic")
        sys.exit(1)

    print("코퍼스 로딩 중...", file=sys.stderr)
    product_index = build_product_index()
    known_titles = set(product_index.keys())
    # concern_sets/sales_tips are already injected into the system prompt below,
    # so excluding them here keeps the top_k retrieval slots for product/
    # glossary detail that isn't already in context.
    chunks = load_all_chunks(exclude_sources={"concern_sets", "sales_tips"})
    search_index = BigramSearch(chunks)
    system_prompt = build_system_prompt()
    print(f"로딩 완료 (제품 {len(product_index)}개, 검색 청크 {len(chunks)}개, "
          f"시스템 프롬프트 {len(system_prompt)}자)", file=sys.stderr)

    client = anthropic.Anthropic(api_key=api_key)

    queries = [" ".join(sys.argv[1:])] if len(sys.argv) > 1 else None

    def answer(query):
        extra = retrieve_extra_context(query, search_index)
        user_content = f"[추가 참고자료: 관련 제품/용어 상세]\n{extra}\n\n[손님 특징/질문]\n{query}"
        try:
            resp = client.messages.create(
                model="claude-sonnet-5-5",
                max_tokens=1500,
                system=[{"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user_content}],
            )
        except anthropic.APIError as e:
            return f"[API 오류: {e}. 잠시 후 다시 시도해주세요.]"

        text = "".join(block.text for block in resp.content if block.type == "text")
        if resp.stop_reason == "max_tokens":
            text += "\n\n[⚠️ 답변이 길이 제한으로 잘렸을 수 있어요. 필요하면 더 구체적으로 다시 물어보세요.]"

        flagged = unverified_product_mentions(text, known_titles)
        if flagged:
            print(f"[참고: 자료에서 정확히 확인되지 않은 제품명 언급 — 직접 확인 필요: {flagged}]", file=sys.stderr)

        return text

    if queries:
        print(answer(queries[0]))
        return

    print("손님 특징을 입력하세요 (종료: Ctrl+D)")
    while True:
        try:
            query = input("\n> ")
        except EOFError:
            break
        if not query.strip():
            continue
        print(answer(query))


if __name__ == "__main__":
    main()
