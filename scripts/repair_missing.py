import json
import subprocess
import time
from pathlib import Path

SITE = "https://spotless-leotard-8ad.notion.site"
BASE = Path(__file__).resolve().parent.parent / "data" / "raw"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"


def post(path, payload):
    result = subprocess.run(
        ["curl", "-sL", "-A", USER_AGENT, "-X", "POST", f"{SITE}{path}",
         "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
        capture_output=True, timeout=30, check=True,
    )
    return json.loads(result.stdout.decode("utf-8"))


def load_page_chunk(page_id):
    return post("/api/v3/loadPageChunk", {
        "pageId": page_id, "limit": 200, "cursor": {"stack": []},
        "chunkNumber": 0, "verticalColumns": False,
    })


def extract_val(record):
    v = record.get("value", record)
    return v.get("value", v)


all_blocks = json.loads((BASE / "blocks.json").read_text(encoding="utf-8"))
errors = []
total_fetched = 0

for round_num in range(8):
    missing = set()
    for val in list(all_blocks.values()):
        for cid in val.get("content", []) or []:
            if cid not in all_blocks:
                missing.add(cid)
    if not missing:
        print(f"Round {round_num}: no more missing blocks. Done.")
        break
    print(f"Round {round_num}: fetching {len(missing)} missing blocks")
    for mid in missing:
        try:
            chunk = load_page_chunk(mid)
        except Exception as e:
            errors.append((mid, str(e)))
            continue
        rm = chunk.get("recordMap", {})
        for bid, rec in rm.get("block", {}).items():
            val = extract_val(rec)
            if val:
                all_blocks[bid] = val
                total_fetched += 1
        time.sleep(0.05)

print(f"Total blocks now: {len(all_blocks)}, newly fetched: {total_fetched}, errors: {len(errors)}")
(BASE / "blocks.json").write_text(json.dumps(all_blocks, ensure_ascii=False, indent=2), encoding="utf-8")
(BASE / "repair_errors.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding="utf-8")
