#!/usr/bin/env python3
"""
OWM 명동플래그십 판매 상담 웹앱.

Usage:
    python3 app.py
    (then open http://localhost:8787 in a browser — or http://<mac-lan-ip>:8787
    from a phone on the same WiFi)

Reads ANTHROPIC_API_KEY from .env (see ask.py's load_dotenv) or the environment.
"""
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))


def load_dotenv(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv(Path(__file__).resolve().parent / ".env")

from flask import Flask, jsonify, request, send_from_directory  # noqa: E402
from rag import RagEngine, detect_provider  # noqa: E402

app = Flask(__name__, static_folder="web", static_url_path="")
_engine = None
_load_error = None


def get_engine():
    global _engine, _load_error
    if _engine is None and _load_error is None:
        provider, api_key = detect_provider(os.environ)
        if not api_key:
            _load_error = "GROQ_API_KEY 또는 ANTHROPIC_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요."
            return None
        try:
            _engine = RagEngine(api_key, provider=provider)
        except Exception as e:  # noqa: BLE001 — surface any load failure to the UI instead of a 500 page
            _load_error = f"{e}"
            traceback.print_exc()
    return _engine


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/health")
def health():
    engine = get_engine()
    if engine is None:
        return jsonify({"ok": False, "error": _load_error}), 503
    return jsonify({
        "ok": True,
        "provider": engine.provider,
        "products": len(engine.product_index),
        "chunks": len(engine.chunks),
    })


@app.post("/api/ask")
def ask():
    engine = get_engine()
    if engine is None:
        return jsonify({"error": _load_error}), 503

    data = request.get_json(silent=True) or {}
    query = (data.get("query") or "").strip()
    if not query:
        return jsonify({"error": "질문을 입력해주세요."}), 400

    result = engine.answer(query)
    if result["error"]:
        return jsonify({"error": f"API 오류: {result['error']}"}), 502

    return jsonify({
        "text": result["text"],
        "truncated": result["truncated"],
        "flagged": result["flagged"],
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8787"))
    # host="0.0.0.0" so a phone on the same WiFi can reach it via the Mac's LAN IP.
    app.run(host="0.0.0.0", port=port, debug=False)
