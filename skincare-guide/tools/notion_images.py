"""Find the first image block of each Notion product page (public site) and download it."""
import json, sys, time, urllib.request, urllib.parse, io, os, ssl
CTX = ssl.create_default_context(cafile='/etc/ssl/cert.pem')
from PIL import Image

SITE = "https://spotless-leotard-8ad.notion.site"

def post(path, payload):
    req = urllib.request.Request(SITE + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        return json.loads(r.read())

def first_image(page_id):
    res = post("/api/v3/loadCachedPageChunkV2", {"page": {"id": page_id}, "limit": 30,
               "cursor": {"stack": []}, "verticalColumns": False}) if False else \
          post("/api/v3/loadCachedPageChunk", {"pageId": page_id, "limit": 30, "cursor": {"stack": []},
               "chunkNumber": 0, "verticalColumns": False})
    blocks = res.get("recordMap", {}).get("block", {})
    page = blocks.get(page_id, {}).get("value", {})
    page = page.get("value", page)
    order = page.get("content", [])
    for bid in order:
        b = blocks.get(bid, {}).get("value", {}); b = b.get("value", b)
        if b.get("type") == "image":
            src = (b.get("properties", {}).get("source") or [[None]])[0][0] or b.get("format", {}).get("display_source")
            if src:
                return src, bid, b.get("space_id")
    return None

def image_url(src, bid, space):
    if src.startswith("http") and "amazonaws" not in src and not src.startswith("attachment:"):
        return src
    return f"{SITE}/image/{urllib.parse.quote(src, safe='')}?table=block&id={bid}&spaceId={space}&width=600&cache=v2"

def download(url, out, size=320):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        data = r.read()
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((size, size))
    im.save(out, "WEBP", quality=82)

if __name__ == "__main__":
    ids = json.load(open(sys.argv[1])); outdir = sys.argv[2]; os.makedirs(outdir, exist_ok=True)
    result = {}
    for i, pid in enumerate(ids):
        out = os.path.join(outdir, pid + ".webp")
        try:
            if not os.path.exists(out):
                fi = first_image(pid)
                if not fi:
                    result[pid] = None; print(i, pid, "NO IMAGE"); continue
                download(image_url(*fi), out)
                time.sleep(0.2)
            result[pid] = os.path.basename(out)
        except Exception as e:
            result[pid] = None; print(i, pid, "ERR", type(e).__name__, str(e)[:120])
    json.dump(result, open(os.path.join(outdir, "_map.json"), "w"), indent=1)
    print("ok", sum(1 for v in result.values() if v), "/", len(ids))
