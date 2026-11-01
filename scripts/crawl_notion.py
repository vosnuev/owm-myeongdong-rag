import json
import subprocess
import time
from pathlib import Path

SITE = "https://spotless-leotard-8ad.notion.site"
ROOT_PAGE_ID = "a1f11aa6-d703-4a4c-a7a7-461568953787"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
OUT_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"


def post(path, payload):
    result = subprocess.run(
        [
            "curl", "-sL", "-A", USER_AGENT,
            "-X", "POST", f"{SITE}{path}",
            "-H", "Content-Type: application/json",
            "-d", json.dumps(payload),
        ],
        capture_output=True,
        timeout=30,
        check=True,
    )
    return json.loads(result.stdout.decode("utf-8"))


def load_page_chunk(page_id):
    return post(
        "/api/v3/loadPageChunk",
        {
            "pageId": page_id,
            "limit": 200,
            "cursor": {"stack": []},
            "chunkNumber": 0,
            "verticalColumns": False,
        },
    )


def query_collection(collection_id, view_id):
    return post(
        "/api/v3/queryCollection",
        {
            "collectionId": collection_id,
            "collectionViewId": view_id,
            "loader": {
                "type": "reducer",
                "reducers": {
                    "collection_group_results": {
                        "type": "results",
                        "limit": 1000,
                    }
                },
                "searchQuery": "",
                "userTimeZone": "Asia/Seoul",
            },
        },
    )


visited_pages = set()
visited_collections = set()
all_blocks = {}
all_collections = {}
all_collection_views = {}
page_queue = [ROOT_PAGE_ID]
errors = []


def extract_val(record):
    v = record.get("value", record)
    return v.get("value", v)


while page_queue:
    pid = page_queue.pop(0)
    if pid in visited_pages:
        continue
    visited_pages.add(pid)
    try:
        chunk = load_page_chunk(pid)
    except Exception as e:
        errors.append((pid, str(e)))
        continue

    rm = chunk.get("recordMap", {})
    blocks = rm.get("block", {})
    for bid, rec in blocks.items():
        val = extract_val(rec)
        if not val:
            continue
        all_blocks[bid] = val
        btype = val.get("type")
        if btype in ("page", "collection_view_page", "collection_view") and bid not in visited_pages:
            page_queue.append(bid)
        if btype == "alias":
            ap = val.get("format", {}).get("alias_pointer", {})
            target = ap.get("id")
            if target and target not in visited_pages:
                page_queue.append(target)
        if val.get("collection_id"):
            cid = val["collection_id"]
            view_ids = val.get("view_ids", [])
            for vid in view_ids:
                if (cid, vid) not in visited_collections:
                    visited_collections.add((cid, vid))
                    try:
                        qc = query_collection(cid, vid)
                        qrm = qc.get("recordMap", {})
                        for cbid, crec in qrm.get("block", {}).items():
                            cval = extract_val(crec)
                            if cval:
                                all_blocks[cbid] = cval
                                if cval.get("type") == "page" and cbid not in visited_pages:
                                    page_queue.append(cbid)
                        for colid, colrec in qrm.get("collection", {}).items():
                            all_collections[colid] = extract_val(colrec)
                        for vid2, vrec in qrm.get("collection_view", {}).items():
                            all_collection_views[vid2] = extract_val(vrec)
                    except Exception as e:
                        errors.append((f"collection:{cid}:{vid}", str(e)))

    for colid, colrec in rm.get("collection", {}).items():
        all_collections[colid] = extract_val(colrec)
    for vid, vrec in rm.get("collection_view", {}).items():
        all_collection_views[vid] = extract_val(vrec)

    time.sleep(0.2)

# Repair pass: resolve any block referenced in a content[] list but not yet fetched.
# This happens for nested layout blocks (column/column_list, images inside columns, etc.)
# that loadPageChunk doesn't always return in the parent page's first chunk.
for _ in range(6):
    missing = set()
    for val in list(all_blocks.values()):
        for cid in val.get("content", []) or []:
            if cid not in all_blocks:
                missing.add(cid)
    if not missing:
        break
    print(f"Repair pass: fetching {len(missing)} missing blocks")
    for mid in missing:
        try:
            chunk = load_page_chunk(mid)
        except Exception as e:
            errors.append((f"repair:{mid}", str(e)))
            continue
        rm = chunk.get("recordMap", {})
        for bid, rec in rm.get("block", {}).items():
            val = extract_val(rec)
            if val:
                all_blocks[bid] = val
        time.sleep(0.1)

print(f"Visited pages: {len(visited_pages)}")
print(f"Total blocks: {len(all_blocks)}")
print(f"Collections: {len(all_collections)}")
print(f"Collection views: {len(all_collection_views)}")
print(f"Errors: {errors}")

(OUT_DIR / "blocks.json").write_text(json.dumps(all_blocks, ensure_ascii=False, indent=2), encoding="utf-8")
(OUT_DIR / "collections.json").write_text(json.dumps(all_collections, ensure_ascii=False, indent=2), encoding="utf-8")
(OUT_DIR / "collection_views.json").write_text(json.dumps(all_collection_views, ensure_ascii=False, indent=2), encoding="utf-8")
(OUT_DIR / "errors.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding="utf-8")
