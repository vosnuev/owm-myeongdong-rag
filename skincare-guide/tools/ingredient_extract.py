"""글로우픽·공식몰 제품 페이지에서 전성분 목록을 뽑아 28대 성분으로 매핑한다.

- 글로우픽 페이지: 각 성분 블록이 "성분명\\nEnglish\\n배합목적" 형태로 서버 렌더링되어 있다.
- 공식몰/기타 페이지: "전성분" 문구 뒤의 쉼표 목록을 사용한다.

사용:
    python3 tools/ingredient_extract.py <url> [<url> ...]
"""
import json
import re
import sys
import urllib.request

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# 성분 이름 안에 들어 있으면 해당 섹션으로 보는 표기 (긴 표기부터 검사)
MAP = [
    ("줄기세포·인체세포배양액", ["인체줄기세포배양액", "인체지방유래세포배양액", "줄기세포배양액", "인체세포배양액",
                        "세포배양액", "캘러스배양추출물", "캘러스배양", "인체지방세포", "줄기세포유래",
                        "human stem cell", "stem cell conditioned", "conditioned media"]),
    ("PDRN", ["폴리데옥시리보뉴클레오타이드", "피디알엔", "pdrn"]),
    ("엑소좀", ["엑소좀", "exosome"]),
    ("사이토카인·EGF", ["올리고펩타이드-1", "이지에프", "egf", "사이토카인"]),
    ("PDLLA", ["폴리락틱애씨드", "피디엘엘에이", "pdlla"]),
    ("히알루론산", ["하이알루로닉", "히알루로닉", "히알루로네이트", "하이알루로네이트", "히알루론산"]),
    ("판테놀", ["판테놀", "판테닐"]),
    ("세라마이드", ["세라마이드"]),
    ("엑토인", ["엑토인"]),
    ("스쿠알란", ["스쿠알란"]),
    ("병풀·시카(TECA)", ["병풀", "마데카소사이드", "마데카식애씨드", "아시아티코사이드", "아시아틱애씨드", "센텔라"]),
    ("나이아신아마이드", ["나이아신아마이드"]),
    ("비타민C", ["아스코빅애씨드", "아스코빌", "아스코르빅", "비타민c", "3-o-에틸아스코빅"]),
    ("글루타치온", ["글루타치온", "글루타티온"]),
    ("트라넥삼산", ["트라넥삼", "트라넥사믹"]),
    ("알부틴", ["알부틴"]),
    ("히드로퀴논", ["히드로퀴논"]),
    ("아데노신", ["아데노신"]),
    ("레티놀·레티날", ["레티놀", "레티날", "레틴알", "레티노이드", "하이드록시피나콜론레티노에이트"]),
    ("펩타이드", ["펩타이드", "펩티드", "올리고펩타이드", "트라이펩타이드", "테트라펩타이드", "펜타펩타이드",
                "헥사펩타이드", "노나펩타이드", "데카펩타이드", "카퍼트라이펩타이드", "펩타이드-"]),
    ("콜라겐", ["콜라겐"]),
    ("NMN·NAD", ["엔엠엔", "nmn", "니코틴아마이드아데닌", "나이아신아마이드아데닌"]),
    ("AHA·BHA·PHA", ["글라이콜릭애씨드", "글리콜릭애씨드", "살리실릭애씨드", "락틱애씨드", "시트릭애씨드",
                     "글루코노락톤", "만델릭애씨드", "라세틱애씨드", "피루빅애씨드", "타타릭애씨드"]),
    ("세바식", ["세바식애씨드"]),
    ("석시닉", ["석시닉애씨드"]),
    ("징크", ["징크피시아", "징크글루코네이트", "징크설페이트", "징크피리치온", "징크리시놀리에이트"]),
    ("마이크로바이옴·발효", ["발효", "갈락토미세스", "비피다", "락토바실러스", "효모", "콤부차", "유산균"]),
    ("다이어트 원료", ["가르시니아", "시서스", "카르니틴"]),
]
MINERAL = ["티타늄디옥사이드", "징크옥사이드"]
ORGANIC_FILTER = ["에칠헥실메톡시신나메이트", "호모살레이트", "에칠헥실살리실레이트", "디에칠아미노하이드록시벤조일헥실벤조에이트",
                  "비스-에칠헥실옥시페놀메톡시페닐트리아진", "에칠헥실트리아존", "메틸렌비스-벤조트라이아졸릴테트라메틸부틸페놀",
                  "벤조페논-3", "옥토크릴렌", "티노소브", "디에칠헥실부타미도트리아존", "폴리실리콘-15"]

ORDER = ["히알루론산", "판테놀", "세라마이드", "엑토인", "스쿠알란", "병풀·시카(TECA)", "PDRN", "엑소좀",
         "사이토코인·EGF", "사이토카인·EGF", "PDLLA", "줄기세포·인체세포배양액", "나이아신아마이드", "비타민C",
         "글루타치온", "트라넥삼산", "알부틴", "히드로퀴논", "아데노신", "레티놀·레티날", "펩타이드", "콜라겐",
         "NMN·NAD", "AHA·BHA·PHA", "세바식", "석시닉", "징크", "마이크로바이옴·발효", "무기자차", "다이어트 원료"]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", errors="replace")


def text_of(html):
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    h = re.sub(r"(?s)<br\s*/?>", "\n", h)
    h = re.sub(r"(?s)</(p|div|li|tr|dd|dt|h\d|summary)>", "\n", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    for a, b in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")):
        h = h.replace(a, b)
    h = re.sub(r"[ \t\u00a0]+", " ", h)
    return re.sub(r"\n\s*\n+", "\n", h)


def glowpick_ingredients(html):
    """글로우픽 성분 구성 블록에서 성분명만 순서대로 뽑는다."""
    t = text_of(html)
    start = t.find("성분 구성")
    if start < 0:
        return []
    seg = t[start:]
    cut = seg.find("제품의 정보")
    seg = seg[:cut] if cut > 0 else seg[:60000]
    names, lines = [], [l.strip() for l in seg.split("\n")]
    for i, line in enumerate(lines):
        if not line or len(line) > 42:
            continue
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        # 배합목적 줄(한국어 설명)이 뒤따르면 성분명으로 본다
        if not nxt or re.search(r"(피부|용제|계면|점도|착향|보습|유화|산화|자외선|컨디셔닝|안정|팽창|결합|수렴|각질|미백|주름)",
                               lines[i + 2] if i + 2 < len(lines) else ""):
            if re.match(r"^[가-힣A-Za-z0-9,/()\-\+\.% ]+$", line) and not line.endswith((".", "요", "음")):
                names.append(line)
    # 중복 제거(순서 유지)
    out, seen = [], set()
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def text_ingredients(html):
    """'전성분' 뒤의 긴 쉼표 목록."""
    t = text_of(html)
    cands = []
    for m in re.finditer(r"전\s*성\s*분", t):
        seg = t[m.end(): m.end() + 4000]
        best, cur = [], []
        for part in re.split(r"[,，\n]", seg):
            p = part.strip()
            if not p or len(p) > 60:
                if len(", ".join(cur)) > 200:
                    break
                cur, best = [], best
                continue
            cur.append(p)
            if len(cur) > len(best):
                best = list(cur)
        if len(best) > 8:
            cands.append(best)
    return max(cands, key=len) if cands else []


def classify(names):
    joined = [n.lower() for n in names]
    out = []
    for section, keys in MAP:
        if any(any(k in n for k in keys) for n in joined):
            out.append(section)
    has_mineral = any(any(m in n for m in MINERAL) for n in joined)
    has_organic = any(any(o in n for o in ORGANIC_FILTER) for n in joined)
    if has_mineral and not has_organic:
        out.append("무기자차")
    ordered, seen = [], set()
    for key in ORDER:
        if key in out and key not in seen:
            ordered.append(key)
            seen.add(key)
    return ordered


if __name__ == "__main__":
    for url in sys.argv[1:]:
        html = fetch(url)
        names = glowpick_ingredients(html) if "glowpick.com" in url else []
        if len(names) < 5:
            names = text_ingredients(html)
        print(json.dumps({"url": url, "count": len(names), "names": names[:400],
                          "actives": classify(names)}, ensure_ascii=False))
