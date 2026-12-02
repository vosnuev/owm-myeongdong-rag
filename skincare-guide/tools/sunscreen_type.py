"""Classify sunscreen products (무기/유기/혼합) from the text of their public Notion pages."""
import json, sys, ssl, urllib.request, re
CTX = ssl.create_default_context(cafile='/etc/ssl/cert.pem')
SITE = "https://spotless-leotard-8ad.notion.site"
MINERAL = r"징크\s*옥사이드|산화\s*아연|zinc\s*oxide|티타늄\s*디옥사이드|이산화\s*티타늄|titanium\s*dioxide|무기자차|무기\s*자외선|물리적\s*차단"
CHEMICAL = r"에칠헥실|에틸헥실|ethylhexyl|호모살레이트|homosalate|옥토크릴렌|octocrylene|아보벤존|avobenzone|비스-?에칠헥실옥시페놀|tinosorb|티노소브|드로메트리졸|uvinul|유비눌|디에칠아미노|폴리실리콘-15|유기자차|화학적\s*차단|옥시벤존|oxybenzone|이스카몰|iscotrizinol"

def page_text(pid):
    req = urllib.request.Request(SITE + "/api/v3/loadCachedPageChunk",
        data=json.dumps({"pageId": pid, "limit": 200, "cursor": {"stack": []}, "chunkNumber": 0, "verticalColumns": False}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    res = json.load(urllib.request.urlopen(req, timeout=30, context=CTX))
    out = []
    def walk(o):
        if isinstance(o, str): out.append(o)
        elif isinstance(o, list): [walk(x) for x in o]
        elif isinstance(o, dict): [walk(v) for v in o.values()]
    for b in res.get("recordMap", {}).get("block", {}).values():
        v = b.get("value", {}); v = v.get("value", v)
        walk(v.get("properties", {}))
    return " ".join(out)

def classify(t):
    # ignore negations like "무기자차 아님"/"유기자차 성분 없이"
    m = bool(re.search(MINERAL, t, re.I)); c = bool(re.search(CHEMICAL, t, re.I))
    return "혼합자차" if m and c else "무기자차" if m else "유기자차" if c else None

if __name__ == "__main__":
    items = json.load(open(sys.argv[1])); res = {}
    for pid, name in items:
        t = page_text(pid); k = classify(t)
        hits = sorted(set(x.lower() for x in re.findall(MINERAL + "|" + CHEMICAL, t, re.I)))
        res[pid] = k; print(f"{k or '??':5} | {name} | {', '.join(hits)[:150]}")
    json.dump(res, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
