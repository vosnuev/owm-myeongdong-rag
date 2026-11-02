"""
Shared RAG engine for the OWM 명동플래그십 판매 상담 assistant.

Used by both ask.py (CLI) and app.py (web app) so the retrieval/prompt/
grounding logic lives in exactly one place.

Two providers, two genuinely different prompt strategies:

- anthropic (claude-sonnet-5-5): all 18 concern_sets + sales_tips are always
  put in a prompt-cached system message (~24K chars). Cheap once cached, and
  guarantees the model always sees every concern/set. Needs an API key with
  billing.
- groq (llama-3.3-70b-versatile, free tier): the free tier caps total usage
  at ~100K tokens/day. A 24K-char always-on block alone would burn that in a
  handful of requests, so this path does real per-query retrieval instead —
  a lean rules-only system prompt, and only the top-k most relevant chunks
  (searched across concern_sets + sales_tips + products + academic +
  glossary together) go in the user message each time.
"""
import re
from pathlib import Path

from index import build_product_index, load_all_chunks, BigramSearch, PROCESSED

RULES_PROMPT = """당신은 명동 OWM 플래그십 약국 직원이 손님(주로 외국인 관광객) 응대를 위해 참고하는 판매 상담 보조 에이전트입니다.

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
"""

BRACKET_PATTERN = re.compile(r"\[[^\[\]]+\]")

ANTHROPIC_MODEL = "claude-sonnet-5-5"
GROQ_MODEL = "llama-3.3-70b-versatile"


def _load_concern_sets_block():
    parts = []
    for path in sorted((PROCESSED / "concern_sets").glob("*.md")):
        parts.append(path.read_text(encoding="utf-8"))
    return "\n\n---\n\n".join(parts)


def _load_sales_tips_block():
    p = PROCESSED / "sales_tips.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def build_anthropic_system_prompt():
    return (
        RULES_PROMPT
        + "\n## 참고 자료: 고민별 세트 추천 (전체)\n"
        + _load_concern_sets_block()
        + "\n\n## 참고 자료: 판매를 도와주는 꿀팁 (응대 흐름, 연계 판매 공식)\n"
        + _load_sales_tips_block()
    )


def unverified_product_mentions(answer_text, known_titles):
    """Lines in the model's answer that look like a product reference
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


def detect_provider(env):
    """Pick a provider from whichever API key is set. GROQ_API_KEY wins when
    both are present, since Groq is free and ANTHROPIC_API_KEY billing issues
    are the common reason someone would have both set at once."""
    if env.get("GROQ_API_KEY"):
        return "groq", env["GROQ_API_KEY"]
    if env.get("ANTHROPIC_API_KEY"):
        return "anthropic", env["ANTHROPIC_API_KEY"]
    return None, None


class RagEngine:
    """Loads the corpus + builds the system prompt once; answer() is cheap after that."""

    def __init__(self, api_key, provider="anthropic"):
        if provider not in ("anthropic", "groq"):
            raise ValueError(f"unknown provider: {provider}")
        self.provider = provider
        self.product_index = build_product_index()
        self.known_titles = set(self.product_index.keys())

        if provider == "anthropic":
            import anthropic  # deferred import so callers get a clear error if missing

            # concern_sets/sales_tips are already injected into the system
            # prompt, so excluding them from runtime search keeps top_k slots
            # for product/glossary detail that isn't already in context.
            self.chunks = load_all_chunks(exclude_sources={"concern_sets", "sales_tips"})
            self.search_index = BigramSearch(self.chunks)
            self.system_prompt = build_anthropic_system_prompt()
            self.client = anthropic.Anthropic(api_key=api_key)
            self._anthropic = anthropic
        else:
            from groq import Groq

            # Free tier is capped at ~100K tokens/day total, so unlike the
            # Anthropic path, nothing is "always on" — everything (including
            # concern_sets and sales_tips) is only pulled in when retrieval
            # actually ranks it relevant for this specific query.
            self.chunks = load_all_chunks()
            self.search_index = BigramSearch(self.chunks)
            self.system_prompt = RULES_PROMPT
            self.client = Groq(api_key=api_key)

    def _retrieve_extra_context(self, query, top_k=5, max_chars_per_chunk=800):
        results = self.search_index.search(query, top_k=top_k)
        blocks = []
        for r in results:
            blocks.append(f"### [{r['source']}] {Path(r['path']).stem}\n{r['text'][:max_chars_per_chunk]}")
        return "\n\n".join(blocks)

    def answer(self, query):
        """Returns {"text": str, "flagged": [str], "truncated": bool, "error": str|None}."""
        if self.provider == "anthropic":
            return self._answer_anthropic(query)
        return self._answer_groq(query)

    def _answer_anthropic(self, query):
        extra = self._retrieve_extra_context(query, top_k=6, max_chars_per_chunk=2000)
        user_content = f"[추가 참고자료: 관련 제품/용어 상세]\n{extra}\n\n[손님 특징/질문]\n{query}"
        try:
            resp = self.client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=1500,
                system=[{"type": "text", "text": self.system_prompt, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user_content}],
            )
        except self._anthropic.APIError as e:
            return {"text": "", "flagged": [], "truncated": False, "error": str(e)}

        text = "".join(block.text for block in resp.content if block.type == "text")
        truncated = resp.stop_reason == "max_tokens"
        flagged = unverified_product_mentions(text, self.known_titles)
        return {"text": text, "flagged": flagged, "truncated": truncated, "error": None}

    def _answer_groq(self, query):
        # Small top_k/char budget to respect the free tier's daily token cap
        # (see module docstring) — a handful of short, well-targeted chunks
        # rather than everything that's loosely relevant.
        extra = self._retrieve_extra_context(query, top_k=5, max_chars_per_chunk=800)
        user_content = f"[참고자료: 관련 세트/제품/용어]\n{extra}\n\n[손님 특징/질문]\n{query}"
        try:
            resp = self.client.chat.completions.create(
                model=GROQ_MODEL,
                max_tokens=1200,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_content},
                ],
            )
        except Exception as e:  # noqa: BLE001 — groq raises its own APIError subclasses; catch broadly and surface the message
            return {"text": "", "flagged": [], "truncated": False, "error": str(e)}

        choice = resp.choices[0]
        text = choice.message.content or ""
        truncated = choice.finish_reason == "length"
        flagged = unverified_product_mentions(text, self.known_titles)
        return {"text": text, "flagged": flagged, "truncated": truncated, "error": None}
