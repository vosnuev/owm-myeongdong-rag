#!/usr/bin/env python3
"""
OWM 명동플래그십 판매 상담 RAG CLI.

Usage:
    python3 ask.py "40대 여성, 건조하고 홍조 있음"
    python3 ask.py              (interactive loop; reads ANTHROPIC_API_KEY from .env or env)

Answers are grounded ONLY in data/processed/ (crawled from the staff Notion).
No product, price, or claim is invented outside that corpus.
"""
import os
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

from rag import RagEngine, detect_provider  # noqa: E402


def main():
    provider, api_key = detect_provider(os.environ)
    if not api_key:
        print("GROQ_API_KEY 또는 ANTHROPIC_API_KEY 환경변수가 없습니다. .env 파일을 만들거나 환경변수로 설정하세요.")
        sys.exit(1)

    try:
        if provider == "groq":
            import groq  # noqa: F401
        else:
            import anthropic  # noqa: F401
    except ImportError:
        pkg = "groq" if provider == "groq" else "anthropic"
        print(f"{pkg} 패키지가 필요합니다: .venv/bin/pip install {pkg}")
        sys.exit(1)

    print(f"코퍼스 로딩 중... (provider={provider})", file=sys.stderr)
    engine = RagEngine(api_key, provider=provider)
    print(f"로딩 완료 (제품 {len(engine.product_index)}개, 검색 청크 {len(engine.chunks)}개, "
          f"시스템 프롬프트 {len(engine.system_prompt)}자)", file=sys.stderr)

    def ask_and_print(query):
        result = engine.answer(query)
        if result["error"]:
            print(f"[API 오류: {result['error']}. 잠시 후 다시 시도해주세요.]")
            return
        text = result["text"]
        if result["truncated"]:
            text += "\n\n[⚠️ 답변이 길이 제한으로 잘렸을 수 있어요. 필요하면 더 구체적으로 다시 물어보세요.]"
        if result["flagged"]:
            print(f"[참고: 자료에서 정확히 확인되지 않은 제품명 언급 — 직접 확인 필요: {result['flagged']}]",
                  file=sys.stderr)
        print(text)

    if len(sys.argv) > 1:
        ask_and_print(" ".join(sys.argv[1:]))
        return

    print("손님 특징을 입력하세요 (종료: Ctrl+D)")
    while True:
        try:
            query = input("\n> ")
        except EOFError:
            break
        if not query.strip():
            continue
        ask_and_print(query)


if __name__ == "__main__":
    main()
