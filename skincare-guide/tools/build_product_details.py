# -*- coding: utf-8 -*-
"""제품별 한·영 상세 설명(product-details.json) 생성.

입력
  - appData (skincare-guide/public/index.html 의 const appData)
  - 노션 제품 DB 속성 스냅샷 (work/owm/notion_latest.json) : 가격·한 줄 특징
  - 노션 페이지 본문 파싱 결과 (work/owm/details/parsed.json) : 상담 포인트·추천 대상·함께 쓰면 좋은 제품
출력
  - skincare-guide/public/product-details.json
"""
import argparse, json, os, re

import ingredient_glossary as glossary

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_HTML = os.path.join(BASE, 'public', 'index.html')


def load_app(path=APP_HTML):
    text = open(path, encoding='utf-8').read()
    start = text.index('const appData = ') + len('const appData = ')
    end = text.index('\n', start)
    return json.loads(text[start:end].rstrip().rstrip(';'))


def load_prices(path):
    if not path or not os.path.exists(path):
        return {}
    raw = json.load(open(path, encoding='utf-8'))
    if isinstance(raw, list):  # 노션 data-sources query 결과(행 목록)
        return {r['id']: r.get('properties', {}).get('가격') for r in raw}
    return raw


CONCERN = {
    '속건조·보습': ('세안 후 속이 당기는 건성·수부지', 'dry or dehydrated skin that feels tight after cleansing'),
    '민감·진정': ('붉어지고 예민해지기 쉬운 피부', 'skin that reddens and reacts easily'),
    '미백·톤업': ('칙칙하고 톤이 고르지 않은 피부', 'dull, uneven skin tone'),
    '기미·잡티': ('기미·잡티가 신경 쓰이는 피부', 'melasma and dark spots'),
    '탄력·주름': ('탄력 저하와 잔주름이 고민인 피부', 'loss of firmness and fine lines'),
    '모공·피지': ('모공과 과잉 피지가 고민인 피부', 'visible pores and excess oil'),
    '여드름·트러블': ('트러블이 반복되는 피부', 'skin prone to breakouts'),
    '자외선 차단': ('자외선 차단이 필요한 날', 'everyday sun protection'),
    '시술 후 회복': ('시술·관리 후 예민해진 피부', 'skin recovering after a procedure'),
    '장벽 강화': ('장벽이 얇아 건조해지기 쉬운 피부', 'a weakened skin barrier'),
    '눈가 케어': ('눈가 잔주름·건조', 'dryness and fine lines around the eyes'),
    '체지방·다이어트': ('체지방·다이어트 관리가 필요한 분', 'people managing body fat and weight'),
    '면역·영양': ('면역·영양을 함께 챙기고 싶은 분', 'people who want daily immune and nutrition support'),
    '바디·손발': ('바디·손발이 건조한 피부', 'dry body, hands and feet'),
    '두피·탈모': ('두피·모발이 고민인 분', 'scalp and hair concerns'),
    '입술': ('입술이 자주 건조하고 각질이 일어나는 분', 'dry, chapped lips'),
    '남성': ('남성 피부·면도 후 케어가 필요한 분', "men's skin and post-shave care"),
    '벌레물림·가려움': ('벌레 물림·가려움이 있는 피부', 'insect bites and itching'),
    '흉터': ('흉터·자국이 남은 피부', 'scars and marks'),
    '수면': ('수면·휴식 관리가 필요한 분', 'people who need better sleep and rest'),
}

STEP = {
    '세럼·앰플': ('다음 단계는 크림으로 수분을 잠가 주세요.', 'Follow with a cream to seal in moisture.'),
    '크림·로션': ('세럼·앰플 다음 마무리 단계에 쓰면 좋아요.', 'Use it as the last moisturizing step after a serum or ampoule.'),
    '토너·미스트': ('토너 다음 세럼·앰플로 이어 가면 좋아요.', 'Follow the toner with a serum or ampoule.'),
    '마스크·패치·패드': ('마스크 후 크림으로 마무리하면 보습이 오래가요.', 'Finish with a cream after the mask to hold in moisture.'),
    '선케어': ('아침 기초의 마지막 단계에 바르고, 야외에서는 덧발라 주세요.', 'Apply as the last morning step and reapply outdoors.'),
    '클렌저': ('세안 후 토너로 수분을 채워 주세요.', 'Follow cleansing with a toner to replenish moisture.'),
    '아이크림': ('얼굴 크림 전에 눈가에 먼저 발라 주세요.', 'Apply around the eyes before your face cream.'),
    '립': ('입술이 건조할 때 수시로 덧발라 주세요.', 'Reapply whenever your lips feel dry.'),
    '두피·헤어': ('샴푸 후 두피에 바르고 헹궈 주세요.', 'Apply to the scalp after shampooing and rinse.'),
    '이너뷰티': ('물과 함께 꾸준히 챙기면 좋아요.', 'Take it regularly with water.'),
    '의약품': ('복용·사용 전 약사에게 함께 쓰는 약을 확인해 주세요.', 'Before use, ask the pharmacist to check interactions with your other medicines.'),
}


def short(text, n=72):
    """글자를 중간에서 자르지 않는다. 길면 문장이 끝나는 곳까지만 쓴다."""
    text = re.sub(r'\s+', ' ', (text or '').replace('\\~', '~').replace('\\', '')).strip()
    text = text.replace('<', '').replace('>', '')
    if len(text) <= n:
        return text
    window = text[:int(n * 1.6)]
    m = re.search(r'[.!?。](?:\s|$)', window)
    if m and m.start() >= n * 0.4:
        return text[:m.start() + 1].strip()
    # 문장이 하나뿐이면 통째로 둔다 (단어/구를 잘라 내지 않는다).
    return text


def upper_first(text):
    text = (text or '').strip()
    return text[:1].upper() + text[1:] if text else text


def strip_bullet(s):
    return re.sub(r'^[•·\-\s]+', '', s).strip()


def strip_prefix(s, prefixes):
    for p in prefixes:
        if s.startswith(p):
            return s[len(p):].strip()
    return s


# ---------------------------------------------------------------- 제품명 기반 제형 인식
# (정규식, 라벨, 효과 ko, 효과 en, 추천 ko, 추천 en)
TYPE_RULES = [
    (r'선스틱', '선스틱', '자외선 차단과 간편한 덧바름', 'UV protection in a stick for easy reapplication',
     '외출 중 덧바르기 편한 선케어를 찾는 분', 'people who want easy on-the-go sun care'),
    (r'선쿠션', '선쿠션', '자외선 차단과 메이크업 보정', 'UV protection with makeup touch-up',
     '메이크업 위에 덧바를 선케어가 필요한 분', 'people who need sunscreen over makeup'),
    (r'선크림|선세럼|선로션|선밀크|선스프레이|선패치|선오일|자외선|선케어', '선케어',
     '자외선 차단', 'UV protection',
     '매일 자외선 차단이 필요한 분', 'people who need daily sun protection'),
    (r'클렌징오일|클렌징밤|클렌징워터|클렌징폼|클렌저|클렌징젤|클렌징|필링젤|스크럽', '클렌저',
     '노폐물·메이크업 세정', 'cleansing away makeup and impurities',
     '세안 후 당김이 적은 클렌저를 찾는 분', 'people who want a cleanser that does not leave skin tight'),
    (r'토너|스킨(?!케어)|미스트|에센스워터|부스터토너', '토너·미스트',
     '세안 후 수분 공급과 피부결 정돈', 'hydrating and smoothing the skin after cleansing',
     '세안 직후 수분을 채우고 싶은 분', 'people who want hydration right after cleansing'),
    (r'앰플|세럼|에센스|부스터|앰플러', '세럼·앰플',
     '고농축 성분으로 고민 부위 집중 케어', 'concentrated care for a specific skin concern',
     '한 가지 고민을 집중 케어하고 싶은 분', 'people who want focused care for one concern'),
    (r'아이크림|아이패치|아이밤|아이세럼|아이겔', '아이크림',
     '눈가 건조·잔주름 케어', 'care for dryness and fine lines around the eyes',
     '눈가가 건조하고 잔주름이 신경 쓰이는 분', 'people with dry eyes or crow’s feet'),
    (r'립밤|립세럼|립케어|버터|입술', '립',
     '입술 보습·각질 케어', 'lip moisture and flake care',
     '입술이 자주 건조한 분', 'people with dry lips'),
    (r'립틴트|틴트|립스틱|립글로스', '메이크업', '입술 발색과 윤기', 'lip color and gloss',
     '입술에 색을 더하고 싶은 분', 'people who want lip color'),
    (r'쿠션|파운데이션|컨실러|파우더|프라이머|블러셔|아이섀도|섀도|아이라이너|마스카라|메이크업|브로우', '메이크업',
     '메이크업 표현과 피부 결 보정', 'makeup finish and complexion correction',
     '메이크업 제품을 찾는 분', 'people looking for makeup'),
    (r'샴푸|컨디셔너|트리트먼트|헤어|두피|탈모|스칼프|루트인핸서|헤어토닉', '두피·헤어',
     '두피·모발 세정과 컨디셔닝', 'scalp and hair cleansing and conditioning',
     '두피·모발이 고민인 분', 'people with scalp or hair concerns'),
    (r'향수|퍼퓸|디퓨저|핸드크림|핸드워시|바디워시|바디로션|바디오일|바디미스트|풋크림|풋', '바디·향',
     '바디 보습·향 케어', 'body moisture and fragrance',
     '바디 케어·향을 챙기고 싶은 분', 'people who want body care or fragrance'),
    (r'마스크|패치|패드', '마스크·패치·패드',
     '집중 케어와 즉각적인 컨디셔닝', 'intensive, immediate conditioning care',
     '특정 부위를 집중 케어하고 싶은 분', 'people who want targeted intensive care'),
    (r'크림|로션|모이스처라이저|에멀젼|밤\b|밤 |컨센트레이트|젤', '크림·로션',
     '보습과 장벽 케어', 'moisturizing and barrier care',
     '수분·유분 밸런스가 필요한 분', 'people who need oil-moisture balance'),
    (r'워시|샤워|버블', '클렌저', '세정', 'cleansing', '세정 제품을 찾는 분', 'people looking for a wash'),
    (r'비누|솝', '클렌저', '세정', 'cleansing', '세정 제품을 찾는 분', 'people looking for soap'),
    (r'세트|SET|키트|구성', '세트 구성', '여러 제품을 함께 담은 세트 구성', 'a set bundling several products',
     '여러 제품을 한 번에 맞추고 싶은 분', 'people who want to buy several products at once'),
]

# 제품명에 같이 적힌 고민 키워드 → 한 줄 보강
NAME_CONCERN = [
    (r'티트리|시카|마데카|진정|카밍|쿨링', '진정 — 붉은기와 열감을 편안하게', 'soothing — calms redness and heat'),
    (r'톤업|화이트닝|브라이트닝|브라이트|비타|잡티|기미|멜라', '톤 케어 — 칙칙한 톤과 잡티 정돈', 'tone care — for dull tone and dark spots'),
    (r'레티놀|리프팅|리프트|주름|탄력|퍼밍|링클|보톡스', '탄력 — 주름과 처짐 케어', 'firmness — for wrinkles and sagging'),
    (r'모공|피지|포어|블랙헤드|각질|필링|아크네|트러블|여드름', '모공·트러블 — 피지와 각질 정돈', 'pores and breakouts — for sebum and dead skin'),
    (r'보습|수분|히알루론|세라마이드|판테놀|장벽|배리어|리페어|모이스처', '보습 — 수분과 장벽 케어', 'hydration — moisture and barrier care'),
    (r'콜라겐|펩타이드|PDRN|엑소좀|재생|리쥬', '재생 — 피부 컨디션과 탄력', 'repair — skin condition and firmness'),
]

# 성분 미등록 품목 인식 (제품명 기준 사실 범위)
# (정규식, 라벨, 효과 ko, 효과 en, 추천 ko, 추천 en)
ITEM_RULES = [
    (r'파스|첩부제|카타플라스마|플라스타', '붙이는 진통·소염 패치',
     '통증 부위에 붙여 쓰는 진통·소염 패치', 'a pain-relief patch applied to the sore area',
     '어깨·허리·관절 통증이 있는 분', 'people with shoulder, back or joint pain'),
    (r'점안액|아이드롭|인공눈물', '점안액',
     '눈에 직접 넣어 쓰는 점안액', 'eye drops applied directly to the eye',
     '눈이 건조하거나 피로한 분', 'people with dry or tired eyes'),
    (r'연고|외용액|외용제|겔|크림제|로션제', '바르는 외용제',
     '피부에 직접 바르는 외용제', 'a topical preparation applied to the skin',
     '해당 부위 피부 고민이 있는 분', 'people with a skin concern in that area'),
    (r'시럽|현탁액|엑스액|액\b|액\d', '먹는 액제',
     '먹는 액제 형태의 일반의약품', 'an oral liquid medicine',
     '증상에 맞춰 약사 상담이 필요한 분', 'people who need pharmacist advice for their symptom'),
    (r'정\b|정\(|정\d|캡슐|환\b|과립|산\b', '먹는 정·캡슐제',
     '먹는 정·캡슐 형태의 일반의약품', 'an oral tablet or capsule medicine',
     '증상에 맞춰 약사 상담이 필요한 분', 'people who need pharmacist advice for their symptom'),
    (r'치약|칫솔|치실|치간|가글|구강|의치|틀니|혀클리너', '구강 위생용품',
     '칫솔질·구강 세정에 쓰는 구강 위생용품', 'an oral care item for brushing and mouth cleaning',
     '구강 위생을 챙기고 싶은 분', 'people caring for oral hygiene'),
    (r'밴드|반창고|거즈|붕대|테이핑|보호대|압박|지지대|깁스|스플린트', '상처 보호·고정용품',
     '상처 보호나 관절·근육 고정에 쓰는 용품', 'a wound cover or joint and muscle support item',
     '상처를 보호하거나 관절을 고정해야 하는 분', 'people protecting a wound or supporting a joint'),
    (r'마스크|KF|보건용', '보건용 마스크',
     '입과 코를 가려 쓰는 보건용 마스크', 'a hygiene mask covering the nose and mouth',
     '호흡기 보호가 필요한 분', 'people who need respiratory protection'),
    (r'손소독|소독|알코올|에탄올', '소독·위생용품',
     '손·표면 소독에 쓰는 위생용품', 'a disinfection item for hands or surfaces',
     '위생·소독이 필요한 분', 'people who need disinfection'),
    (r'콘택트|렌즈|세척액|보존액', '콘택트렌즈 관리용품',
     '콘택트렌즈 세척·보존용품', 'a contact lens cleaning or storage product',
     '콘택트렌즈를 쓰는 분', 'contact lens wearers'),
    (r'생리대|팬티라이너|기저귀|물티슈|위생|화장지|면봉|귀청소', '위생용품',
     '일상 위생에 쓰는 위생용품', 'a hygiene product for daily use',
     '생활 위생용품이 필요한 분', 'people who need daily hygiene items'),
    (r'듀오덤|하이드로콜로이드', '하이드로콜로이드 상처 보호 패치',
     '상처 부위를 덮어 보호하는 하이드로콜로이드 패치', 'a hydrocolloid patch that covers and protects a wound',
     '상처·흉터 부위를 보호해야 하는 분', 'people protecting a wound or scar'),
    (r'큐어반', '반창고(밴드)',
     '상처 부위에 붙여 보호하는 반창고', 'an adhesive bandage that covers a wound',
     '작은 상처를 보호해야 하는 분', 'people covering a small wound'),
    (r'핫팩|아이스팩|냉온|찜질', '냉온 찜질용품',
     '몸을 따뜻하게 하거나 차갑게 식히는 찜질용품', 'a hot or cold pack for the body',
     '찜질이 필요한 분', 'people who need a hot or cold compress'),
    (r'쇼핑백|봉투|타포린|쇼핑|케이스\b', '매장 포장·휴대용품',
     '매장에서 제품을 담아 드리는 포장·휴대용품', 'a bag or carrier for your purchases',
     '구입한 제품을 담아 가실 분', 'people carrying purchased items'),
    (r'체온계|혈압계|혈당계|테스트지|검사지|주사기|니들|흡입기|네뷸라이저', '의료·측정 보조용품',
     '측정·검사·투여를 돕는 의료 보조용품', 'a medical aid for measuring, testing or administering',
     '가정에서 건강을 관리하는 분', 'people managing health at home'),
    (r'오메가|rTG|알티지', '오메가3',
     '혈중 중성지질·혈행 관리에 쓰는 오메가3', 'omega-3 for blood lipid and circulation support',
     '혈행·혈중 지질 관리가 필요한 분', 'people managing blood lipids and circulation'),
    (r'루테인|지아잔틴', '루테인',
     '눈 건강 관리를 위한 루테인', 'lutein for eye health',
     '눈 건강을 챙기고 싶은 분', 'people caring for eye health'),
    (r'밀크씨슬|실리마린', '밀크씨슬',
     '간 건강 관리를 위한 밀크씨슬', 'milk thistle for liver health',
     '간 건강 관리가 필요한 분', 'people managing liver health'),
    (r'마그네슘', '마그네슘',
     '마그네슘 보충', 'magnesium supplementation',
     '마그네슘이 부족하기 쉬운 분', 'people who may lack magnesium'),
    (r'철분|헴철|훼로', '철분',
     '철분 보충', 'iron supplementation',
     '철분 보충이 필요한 분', 'people who need iron'),
    (r'아연', '아연',
     '아연 보충과 정상적인 면역 기능 유지', 'zinc supplementation and normal immune function',
     '아연 보충이 필요한 분', 'people who need zinc'),
    (r'칼슘|본딩', '칼슘',
     '칼슘·뼈 건강 관리', 'calcium and bone health support',
     '칼슘 보충이 필요한 분', 'people who need calcium'),
    (r'홍삼|인삼', '홍삼',
     '면역·피로 개선 관리', 'immune and fatigue support',
     '피로·면역 관리가 필요한 분', 'people managing fatigue and immunity'),
    (r'가르시니아|다이어트|체지방|세리컷|슬림|컷\b|늘씬', '체지방 관리 원료',
     '체지방 감소 관리를 위한 원료', 'an ingredient for body-fat management',
     '체지방·체중 관리가 필요한 분', 'people managing body fat and weight'),
    (r'뼈건강|칼마디|K2', '칼슘·비타민K2',
     '칼슘·비타민K2 중심의 뼈 건강 관리', 'calcium and vitamin K2 for bone health',
     '뼈 건강 관리가 필요한 분', 'people caring for bone health'),
    (r'관절|MSM|콘드로이친', '관절 건강 원료',
     '관절 건강 관리를 위한 원료', 'an ingredient for joint health',
     '관절 건강이 고민인 분', 'people with joint concerns'),
    (r'멜라토닌|수면|루나타임|슬리핑', '수면 관리',
     '수면·휴식 관리를 위한 제품', 'a product for sleep and rest support',
     '잠들기 어렵거나 수면 관리가 필요한 분', 'people who need help with sleep'),
    (r'엽산|비오틴|코엔자임|코큐텐|아르기닌|마카', '비타민·활력 원료',
     '비타민·활력 원료 보충', 'vitamin and vitality ingredient supplementation',
     '영양·활력 보충이 필요한 분', 'people who need nutrition and vitality support'),
    (r'유산균|프로바이오틱스|락토|생유산균|바이옴', '유산균(프로바이오틱스)',
     '장내 유익균과 배변 활동 관리', 'gut flora and bowel regularity support',
     '장 건강·배변 활동이 고민인 분', 'people with gut or bowel concerns'),
    (r'비타민|멀티비타|비맥스|이뮨', '비타민',
     '비타민·미네랄 보충', 'vitamin and mineral supplementation',
     '식사로 비타민을 챙기기 어려운 분', 'people who may lack vitamins in their diet'),
    (r'콜라겐', '콜라겐',
     '피부 보습·탄력 관리', 'skin moisture and elasticity support',
     '피부 탄력 관리를 원하는 분', 'people caring for skin firmness'),
    (r'프로폴리스', '프로폴리스',
     '면역·구강 컨디션 관리', 'immune and oral condition support',
     '면역·구강 컨디션 관리가 필요한 분', 'people managing immunity and oral condition'),
    (r'차\b|티백|녹차|홍차|루이보스|결명차|보이차|허브티|티\b', '차(티백)',
     '물에 우려 마시는 차', 'a tea brewed in water',
     '커피·물 대신 마실 차를 찾는 분', 'people looking for a tea instead of coffee or water'),
    (r'효소', '효소',
     '소화·식후 부담 관리', 'digestive support',
     '식후 소화가 더딘 분', 'people with slow digestion'),
    (r'략토|오로라|모로오렌지|석류|즙|주스|샷', '이너뷰티 식음료',
     '마시거나 먹는 이너뷰티 식음료', 'an inner-beauty drink or food',
     '이너뷰티를 챙기고 싶은 분', 'people who want inner-beauty care'),
    (r'정\b|캡슐|포\b|구미|캔디|스틱', '이너뷰티·건강기능식품',
     '먹는 형태의 건강기능식품', 'a health functional food in edible form',
     '식사로 부족한 영양을 챙기고 싶은 분', 'people wanting extra daily nutrition'),
]

GROUP_DEFAULT = {
    'beauty': (
        '화장품',
        '성분 미등록 화장품 — 제품명에 적힌 제형·고민 범위로 안내합니다.',
        'A cosmetic whose full ingredient list is not registered here; guidance is based on its name and type.',
        '제품명에 적힌 제형·고민에 해당하는 분', 'people whose concern matches the product name',
    ),
    'med': (
        '일반의약품',
        '일반의약품 — 포장에 표시된 효능·효과와 용법·용량을 확인해 안내합니다.',
        'Over-the-counter medicine — check the indications and directions printed on the package.',
        '증상과 복용 중인 약·알레르기를 약사와 확인해야 하는 분',
        'people who should check their symptom, medicines and allergies with the pharmacist',
    ),
    'supp': (
        '건강기능식품',
        '건강기능식품 — 제품 표시의 기능성 원료와 섭취 방법을 확인해 안내합니다.',
        'Health functional food — check the functional ingredients and directions on the label.',
        '식사로 부족한 영양을 챙기려는 분', 'people wanting extra daily nutrition',
    ),
    'oral': (
        '구강·위생용품',
        '칫솔질·구강 세정에 쓰는 구강 위생용품',
        'An oral care item for brushing and mouth cleaning',
        '구강 위생을 챙기고 싶은 분', 'people caring for oral hygiene',
    ),
    'life': (
        '생활·위생용품',
        '일상 보호·위생에 쓰는 생활용품',
        'A daily care or hygiene item',
        '생활 위생·보호용품이 필요한 분', 'people who need a daily care or hygiene item',
    ),
    'etc': (
        '생활·일반 품목',
        '매장에서 함께 판매하는 생활·일반 품목',
        'A general daily item sold at the store',
        '매장에서 함께 찾는 생활 품목이 필요한 분', 'people looking for a general daily item',
    ),
}

STEP_BY_LABEL = {
    '세럼·앰플': '세럼·앰플', '크림·로션': '크림·로션', '토너·미스트': '토너·미스트',
    '마스크·패치·패드': '마스크·패치·패드', '선케어': '선케어', '선스틱': '선케어', '선쿠션': '선케어',
    '클렌저': '클렌저', '아이크림': '아이크림', '립': '립', '두피·헤어': '두피·헤어',
    '메이크업': None, '바디·향': None,
}


def match_type(name):
    for pat, label, fx_ko, fx_en, who_ko, who_en in TYPE_RULES:
        if re.search(pat, name, re.I):
            return label, fx_ko, fx_en, who_ko, who_en
    return None


def match_item(name):
    for pat, label, fx_ko, fx_en, who_ko, who_en in ITEM_RULES:
        if re.search(pat, name, re.I):
            return label, fx_ko, fx_en, who_ko, who_en
    return None

SUPP_LABELS = {'오메가3', '루테인', '밀크씨슬', '마그네슘', '철분', '아연', '칼슘', '홍삼',
               '체지방 관리 원료', '유산균(프로바이오틱스)', '비타민', '콜라겐', '프로폴리스', '효소',
               '이너뷰티 식음료', '이너뷰티·건강기능식품'}
MED_FORMS = {'먹는 액제', '먹는 정·캡슐제', '바르는 외용제'}
HYGIENE_ITEMS = {'상처 보호·고정용품', '구강 위생용품', '위생용품', '보건용 마스크', '소독·위생용품',
                 '콘택트렌즈 관리용품', '의료·측정 보조용품', '매장 포장·휴대용품'}



# 성분표 셀에서 핵심 성분을 찾을 때 쓰는 별칭
# ---------------------------------------------------------------- who 문구
# '추천 대상'은 문장이 아니라, 매장에서 한눈에 읽는 짧은 구로 보여준다.
def who_phrase_ko(text):
    s = str(text or '').strip().rstrip('.')
    if not s:
        return ''
    s = re.sub(r'\s*(?:고객|분|손님|사람)에게\s*추천(?:해요|드려요|합니다)$', '', s)
    s = re.sub(r'\s*(?:이|가)?\s*필요한\s*(?:고객|분|손님|사람)$', ' 필요', s)
    s = re.sub(r'\s*(?:을|를)?\s*찾는\s*(?:고객|분|손님|사람)$', ' 필요', s)
    s = re.sub(r'\s*(?:을|를)?\s*원하는\s*(?:고객|분|손님|사람)$', ' 희망', s)
    s = re.sub(r'\s*(?:을|를)\s*하고\s*싶은\s*(?:고객|분|손님|사람)$', '', s)
    s = re.sub(r'\s*([가-힣]*)고\s*싶은\s*(?:고객|분|손님|사람)$', lambda m: ' ' + m.group(1) + '기', s)
    s = re.sub(r'\s*(?:이|가)?\s*고민인\s*(?:고객|분|손님|사람)$', ' 고민', s)
    s = re.sub(r'\s*(?:이|가)\s*있는\s*(?:고객|분|손님|사람)$', ' 있음', s)
    s = re.sub(r'\s*(?:이|가)\s*없는\s*(?:고객|분|손님|사람)$', ' 없음', s)
    s = re.sub(r'\s*(?:을|를)?\s*해야\s*하는\s*(?:고객|분|손님|사람)$', ' 필요', s)
    s = re.sub(r'\s*(?:이|가)?\s*어려운\s*(?:고객|분|손님|사람)$', ' 어려움', s)
    s = re.sub(r'\s*(?:이|가)?\s*더딘\s*(?:고객|분|손님|사람)$', ' 더딤', s)
    s = re.sub(r'\s*([가-힣]*)려는\s*(?:고객|분|손님|사람)$', lambda m: ' ' + m.group(1) + '기', s)
    s = re.sub(r'\s*([가-힣]*)실\s*(?:고객|분|손님|사람)$', lambda m: ' ' + m.group(1) + '기', s)
    s = re.sub(r'\s*(?:고객|분|손님|사람)$', '', s)
    s = re.sub(r'^([가-힣A-Za-z0-9·()]+)(?:을|를)\s+([가-힣]+기)$', r'\1 \2', s)
    s = s.strip()
    # 아직 '~한/는/인'으로 끝나면 피부/고객을 붙여 명사구로 마무리한다.
    if re.search(r'(?:[한는인던은운]|쉬운|어려운)$', s):
        s += ' 피부' if re.search(r'피부|톤|모공|주름|건조|민감|여드름|잡티|각질|수분|탄력', s) else ' 고객'
    return s


def who_phrase_en(text):
    s = str(text or '').strip().rstrip('.')
    if not s:
        return ''
    s = re.sub(r'^Recommended for (?:customers|people|users|shoppers|those) (?:concerned|worried) (?:about|with)\s+', '', s, flags=re.I)
    s = re.sub(r'^Recommended for (?:customers|people|users|shoppers|those) whose\s+', '', s, flags=re.I)
    s = re.sub(r'^Recommended for (?:customers|people|users|shoppers|those) who\s+', '', s, flags=re.I)
    s = re.sub(r'^Recommended for (?:customers|people|users|shoppers|those) (?:wanting|looking for)\s+', '', s, flags=re.I)
    s = re.sub(r'^Recommended (?:if|when) you (?:want|need|are looking) (?:to |for )?', '', s, flags=re.I)
    s = re.sub(r'^(?:People|Customers) who want (.+?) but are wary of (.+)$',
               lambda m: m.group(1) + ' — wary of ' + m.group(2), s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) who want to '
               r'(?:build|start|add|try|use|choose|get|find|make|keep|protect|avoid|reduce|manage|care for)\s+'
               r'(?:a |an |the )?(.+)$', lambda m: m.group(1), s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) (?:concerned|worried) (?:about|with)\s+', '', s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) whose\s+', '', s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) who want to\s+', '', s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) who (?:want|need)\s+', '', s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) who\s+', '', s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) (?:wanting|looking for)\s+', '', s, flags=re.I)
    s = re.sub(r'^(?:Customers|People|Users|Shoppers|Those) with\s+', '', s, flags=re.I)
    s = re.sub(r'^(?:Customers|People) (?:caring for|managing|protecting|covering|carrying)\s+', '', s, flags=re.I)
    s = re.sub(r'^(.+?)\s+who\s+(?:want|wants|need|needs)\s+(?:to\s+)?(.+)$',
               lambda m: m.group(1) + ' — ' + m.group(2), s, flags=re.I)
    s = re.sub(r'^Have used (.+?) and are looking for the next step$',
               lambda m: m.group(1) + '-experienced — next step', s, flags=re.I)
    s = re.sub(r'^(?:People |Customers )?(.{8,70}?) looking for (.+)$',
               lambda m: m.group(1).rstrip(' and') + ' — ' + m.group(2), s, flags=re.I)
    s = s.strip()
    s = WHO_EN_FIX.get(s, s)
    if len(s) > 72:
        for sep in (', ', ' — ', ' that ', ' which ', ' needing ', ' looking for ', ' with '):
            idx = s.find(sep, 30)
            if 0 < idx <= 76:
                s = s[:idx].strip()
                break
    return s[:1].upper() + s[1:] if s else s


WHO_EN_FIX = {
    'Should check their symptom, medicines and allergies with the pharmacist':
        'Symptom, medicine & allergy check with pharmacist',
    'May lack vitamins in their diet': 'Vitamin gaps in diet',
    'May lack magnesium': 'Magnesium gaps in diet',
    'Eat lots of rice, bread, noodles and worry about belly fat':
        'Rice·bread·noodle-heavy diet, belly fat concerns',
    'A wound or supporting a joint': 'Wound protection & joint support',
    'Help with sleep': 'Sleep support',
    'A skin concern in that area': 'Target-area skin concern',
    'People carrying purchased items': 'Carrying purchased items',
    'Pharmacist advice for their symptom': 'Symptom advice from pharmacist',
}


ALIAS = {
    '히알루론산': r'히알루론|히알루로닉|HA\b',
    '판테놀': r'판테놀|D-판테놀|덱스판테놀',
    '세라마이드': r'세라마이드|ceramide',
    '엑토인': r'엑토인|ectoin',
    '스쿠알란': r'스쿠알란|squalane',
    '병풀·시카(TECA)': r'병풀|센텔라|시카|TECA|마데카',
    'PDRN': r'PDRN|소듐디엔에이|폴리데옥시리보뉴클레오티드',
    '엑소좀': r'엑소좀|exosome',
    '사이토카인·EGF': r'EGF|사이토카인|섬유아세포',
    'PDLLA': r'PDLLA|폴리-DL-락트산|락트산',
    '나이아신아마이드': r'나이아신|니코틴산아마이드|비타민 ?B3',
    '비타민C': r'비타민 ?C|아스코빅|아스코르빅|아스코빌',
    '글루타치온': r'글루타치온',
    '트라넥삼산': r'트라넥사믹|트라넥삼',
    '알부틴': r'알부틴',
    '히드로퀴논': r'히드로퀴논',
    '아데노신': r'아데노신',
    '레티놀·레티날': r'레티놀|레티날|레티노이드|HPR',
    '펩타이드': r'펩타이드|peptide',
    '콜라겐': r'콜라겐',
    'NMN·NAD': r'NMN|NAD',
    'AHA·BHA·PHA': r'AHA|BHA|PHA|살리실산|글라이콜릭|글리콜릭|락틱애씨드|피루빅',
    '징크': r'징크|아연',
    '마이크로바이옴·발효': r'마이크로바이옴|바이옴|발효|프로바이오틱스',
    '무기자차': r'징크옥사이드|이산화티타늄|무기자차',
    '다이어트 원료': r'가르시니아|카르니틴|녹차카테킨',
}


def core_gloss(core, name):
    if not name or name not in core:
        return None
    meta = core[name]
    easy = meta.get('easy') or {}
    effect = easy.get('effect') or ['', '']
    return {
        'ko_name': name,
        'en_name': meta.get('en') or name,
        'ko_role': effect[0] or '성분 케어',
        'en_role': effect[1] or 'Skin care benefit',
    }


def gloss_for(head):
    return glossary.lookup(head)


# 성분이 아니라 제품 표기·구성 정보인 줄의 영어
UNIT_EN = {'병': 'bottles', '포': 'sachets', '회분': 'servings', '정': 'tablets',
           '개입': 'pieces', '매': 'sheets', '박스': 'boxes', '개': 'pieces', 'ml': 'ml'}


def struct_pair(head, role):
    """차단 지수·수량·가격처럼 성분이 아닌 줄을 한국어·영어 짝으로 만든다."""
    h, r = head.strip(), role.strip()
    price = re.search(r'([\d,]+)\s*원', r)
    price_en = f"{price.group(1)} KRW" if price else ''
    flavor = {'블루베리맛': 'Blueberry', '샤인머스캣맛': 'Shine Muscat', '파인애플맛': 'Pineapple',
              '레몬맛': 'Lemon', '소다맛': 'Soda', '20대 여성': 'Women in their 20s',
              '30대 남성': 'Men in their 30s', '30대 여성': 'Women in their 30s'}
    if price and re.fullmatch(r'[\d,]+\s*원', r):
        qm = re.match(r'^(\d+)\s*(병|포|회분|정|개입|매|박스|개)', h)
        if qm:
            unit = UNIT_EN.get(qm.group(2), qm.group(2))
            tail = h[qm.end():].strip()
            en_head = f'{qm.group(1)} {unit}' + (' ' + tail if tail.startswith('(') else '')
        else:
            en_head = flavor.get(h, h)
        return f'{h} — {r}', f'{en_head} — {price_en}'
    if re.match(r'^차단\s*지수$', h):
        return f'{h} — {r}', f'UV protection level — {r}'
    if re.match(r'^차단\s*방식$', h):
        kind = 'Chemical (absorbs UV, releases heat)' if '유기' in r else 'Mineral (reflects UV)' if '무기' in r else 'Hybrid (mineral + chemical)'
        return f'{h} — {r}', f'UV filter type — {kind}'
    if re.match(r'^주요\s*차단\s*성분$', h):
        return f'{h} — {r}', 'Key UV filters — organic and mineral filters for broad-spectrum protection'
    if re.match(r'^기능성$', h):
        claims = []
        if '미백' in r: claims.append('brightening')
        if '주름' in r: claims.append('wrinkle care')
        if '자외선' in r: claims.append('UV protection')
        return f'{h} — {r}', 'Functional claims — ' + (', '.join(claims) if claims else 'multi-functional cosmetic')
    if re.match(r'^세트\s*구성$', h):
        return f'{h} — {r}', 'Set configuration'
    m = re.match(r'^STEP\s*(\d+)$', h, re.I)
    if m:
        return f'{h} — {r}', f'Step {m.group(1)} — {r}'
    m = re.match(r'^([①②③④⑤])\s*(.*)$', h)
    if m:
        n = '①②③④⑤'.index(m.group(1)) + 1
        rest = m.group(2)
        return f'{h} — {r}', f'Step {n} — {rest}'
    m = re.match(r'^(\d+)\s*(병|포|회분|정|개입|매|박스|개)', h)
    if m:
        unit = UNIT_EN.get(m.group(2), m.group(2))
        tail = h[m.end():].strip()
        en = f'{m.group(1)} {unit}'
        if tail.startswith('(') and tail.endswith(')'):
            en += ' ' + tail
        if price_en:
            en += f' — {price_en}'
        return f'{h} — {r}', en
    if re.match(r'^1박스\s*20개입', h):
        return f'{h} — {r}', '1 box of 20 — store box pack'
    return None


def role_phrase_ko(text):
    """'~에 도움을 줘요' 같은 문장 꾸밈을 떼어 짧은 구로 만든다."""
    s = re.sub(r'\s+', ' ', str(text or '')).strip()
    s = re.sub(r'\s*(?:에|을|를)?\s*도움(?:을|이)?\s*(?:줘요|줍니다|주어요|준다)\.?$', '', s)
    s = re.sub(r'\s*하는\s*데\.?$', '', s)
    s = re.sub(r'\s*(?:도와줘요|도와줍니다)\.?$', '', s)
    s = re.sub(r'\s*(?:해요|합니다|입니다|이에요|예요)\.?$', '', s)
    return s.rstrip(' .')


def brief(text, limit=70):
    """길면 쉼표·가운뎃점 같은 구 경계에서만 줄인다 (단어 중간은 자르지 않음)."""
    s = str(text or '').strip()
    if len(s) <= limit:
        return s
    for sep in (', ', '·', '; '):
        idx = s.rfind(sep, 0, limit + 12)
        if idx >= limit * 0.5:
            return s[:idx].rstrip(' ,·')
    return s


def fx_pair(name_cell, role, core, matched, type_en):
    """표 한 줄을 한국어·영어 짝으로 만든다 (성분이 무엇인지 설명하는 구)."""
    head = re.sub(r'\s+', ' ', str(name_cell or '')).strip()
    role_txt = re.sub(r'\s+', ' ', str(role or '')).strip()
    gl = core_gloss(core, matched) or glossary.lookup(head + ' ' + role_txt)
    placeholder = bool(glossary.PLACEHOLDER.search(role_txt) or glossary.PLACEHOLDER.search(head))
    if placeholder and gl:
        return f"{gl['ko_name']} — {gl['ko_role']}", f"{gl['en_name']} — {gl['en_role']}"
    st = struct_pair(head, role_txt)
    if st and not placeholder:
        return st
    ko_role = brief(role_phrase_ko(short(role_txt, 70)))
    if gl and len(ko_role) > 55:
        ko_role = gl['ko_role']
    ko = f"{short(head, 40)} — {ko_role}"
    if matched:
        en = f"{core[matched]['en']} — {core[matched]['easy']['effect'][1]}"
    elif gl:
        en = f"{gl['en_name']} — {gl['en_role']}"
    else:
        en = f"{short(head, 80)} — {type_en or 'Skin care benefit'}"
    return ko, en


def en_fallback_for_ko(ko, core, type_en):
    text = str(ko or '')
    if ' — ' in text:
        head, role = text.split(' — ', 1)
    else:
        head, role = text, ''
    st = struct_pair(head.strip(), role.strip())
    if st:
        return st[1]
    gl = glossary.lookup(head)
    if gl:
        return f"{gl['en_name']} — {gl['en_role']}"
    return f"{head.strip()} — {type_en or 'Skin care benefit'}"


def pair_lines(ko_list, en_list, fallback_fn, limit):
    """한국어 줄마다 영어 줄을 정확히 하나씩 맞춘다 (개수가 달라 잘리지 않게)."""
    out = []
    for i, ko in enumerate(ko_list[:limit]):
        if not ko:
            continue
        en = en_list[i] if i < len(en_list) and en_list[i] else fallback_fn(ko)
        out.append((ko, en))
    return [k for k, _ in out], [e for _, e in out]


# ---------------------------------------------------------------- composition
def build(app, notion, parsed):
    core = app['ingredients']
    # 표에 없는 매장 구성 정보 (수동 보강)
    FX_OVERRIDES = {
        '42ba1444-1ada-8102-ab4b-d6c4bd9be53d': (
            '1박스 20개입(4.3ml×20개) — 낱개 4.3ml를 20개 담은 매장 박스 구성',
            '1 box of 20 (4.3ml × 20) — store box pack'),
    }
    merged = {}
    for name, meta in core.items():
        for p in meta.get('products', []):
            merged.setdefault(p['id'], {}).update(p)
    for p in app['all_products']:
        d = merged.setdefault(p['id'], {})
        for k, v in p.items():
            if v not in (None, '', [], {}):
                d[k] = v

    details = {}
    stats = {'notion': 0, 'ingredient': 0, 'type': 0, 'item': 0, 'group': 0}
    for pid, p in merged.items():
        name = p.get('name', '')
        cat = p.get('category') or ''
        props = notion.get(pid, {})
        price = props.get('가격')
        feature = p.get('feature') or props.get('한 줄 특징') or ''
        ings = [i for i in (p.get('ingredients') or []) if i in core]
        concerns = p.get('concerns') or props.get('고민') or []
        gsub = p.get('gsub') or ''
        body = parsed.get(pid) or {}

        entry = {}
        if price:
            entry['price'] = price

        fx_ko, fx_en, who_ko, who_en, pair_ko, pair_en, src = [], [], [], [], [], [], ''
        item_label = ''
        kind = match_type(name)
        type_en = kind[2] if kind else ''
        table = body.get('table') or []
        recs = body.get('recs') or []
        pairs = [strip_prefix(strip_bullet(x), ['함께 쓰면 좋은 제품:', '함께 쓰면 좋은 제품 :', '함께 권하면 좋은 것:',
                                                '함께 고르기 좋은 같은 라인:', '함께 쓰면 좋은 것:'])
                 for x in (body.get('pairs') or [])]
        pairs_en = [strip_prefix(strip_bullet(x), ['Pairs well with:', 'Good to recommend with:',
                                                   'Same line, good to choose together:'])
                    for x in (body.get('pairs_en') or [])]

        # ---- 1) 노션 상세 페이지 본문
        if table or body.get('effect'):
            src = 'notion'
            if table:
                used = set()
                for row in table:
                    if len(fx_ko) >= 3:
                        break
                    name_cell, role = row[0], row[-1]
                    if len(role) < 8:
                        role = row[1]
                    matched = next((i for i in core if i not in used and re.search(ALIAS.get(i, re.escape(i.split('(')[0])), name_cell, re.I)), None)
                    ko_line, en_line = fx_pair(name_cell, role, core, matched, type_en)
                    fx_ko.append(ko_line)
                    fx_en.append(en_line)
                    if matched:
                        used.add(matched)
                if not fx_ko:
                    for line in (body.get('effect') or [])[:3]:
                        fx_ko.append(short(line, 60))
            else:
                for line in body['effect'][:3]:
                    fx_ko.append(short(line, 60))
            if body.get('fx_en'):
                # 노션에 적힌 영어 효과 구가 있으면 같은 순서로 덮어쓴다.
                for i, en in enumerate(body['fx_en'][:len(fx_ko)]):
                    if en:
                        fx_en[i] = en
            for ko, en in recs[:2]:
                who_ko.append(who_phrase_ko(ko))
                who_en.append(who_phrase_en(en) if en else '')
            for i, ko in enumerate(pairs[:2]):
                pair_ko.append(short(ko, 80))
                if i < len(pairs_en) and pairs_en[i]:
                    pair_en.append(upper_first(short(pairs_en[i], 150)))

        # ---- 2) 성분이 등록된 제품
        if not fx_ko and ings:
            src = 'ingredient'
            kind = match_type(name)
            if feature:
                fx_ko.append(short(feature, 68))
                fx_en.append(short(kind[2] if kind else 'Skin care', 60))
            for i in ings[:2]:
                meta = core[i]
                fx_ko.append(f"{i} — {meta['easy']['effect'][0]}")
                fx_en.append(f"{meta['en']} — {meta['easy']['effect'][1]}")

        # ---- 3) 제품명·카테고리 기반
        if not fx_ko:
            if gsub == 'med':
                item = match_item(name) if not re.search(r'점안액|아이드롭', name) else match_item(name)
                g = GROUP_DEFAULT['med']
                if item:
                    src = 'item'
                    label, kfx, kfx_en, kwho, kwho_en = item
                    item_label = label
                    fx_ko.append(kfx)
                    fx_en.append(upper_first(kfx_en))
                    who_ko.append(kwho)
                    who_en.append(kwho_en)
                else:
                    src = 'group'
                    fx_ko.append(g[1])
                    fx_en.append(g[2])
                    who_ko.append(g[3])
                    who_en.append(g[4])
            else:
                kind = match_type(name)
                item = None
                if not kind and gsub in ('supp', 'oral', 'life', 'etc'):
                    cand = match_item(name)
                    if cand and not (gsub == 'supp' and cand[0] in MED_FORMS):
                        item = cand
                    elif gsub == 'etc':
                        item = cand
                if kind:
                    src = 'type'
                    label, kfx, kfx_en, kwho, kwho_en = kind
                    fx_ko.append(f'{label} — {kfx}')
                    fx_en.append(f'{label}: {kfx_en}')
                    who_ko.append(kwho)
                    who_en.append(kwho_en)
                    for pat, cko, cen in NAME_CONCERN:
                        if re.search(pat, name, re.I):
                            fx_ko.append(cko)
                            fx_en.append(cen)
                            break
                elif item:
                    src = 'item'
                    label, kfx, kfx_en, kwho, kwho_en = item
                    item_label = label
                    fx_ko.append(kfx)
                    fx_en.append(upper_first(kfx_en))
                    who_ko.append(kwho)
                    who_en.append(kwho_en)
                else:
                    src = 'group'
                    g = GROUP_DEFAULT.get(gsub, GROUP_DEFAULT['etc'])
                    fx_ko.append(g[1])
                    fx_en.append(g[2])
                    who_ko.append(g[3])
                    who_en.append(g[4])

        # 추천 대상 보강
        if not who_ko:
            for c in concerns[:2]:
                if c in CONCERN:
                    who_ko.append(CONCERN[c][0])
                    who_en.append(CONCERN[c][1])
            if not who_ko:
                for i in ings[:1]:
                    who_ko.append(core[i]['easy']['bullets']['target'][0])
                    who_en.append(core[i]['easy']['bullets']['target'][1])
        if not who_ko:
            g = GROUP_DEFAULT.get(gsub, GROUP_DEFAULT['etc'])
            who_ko.append(g[3])
            who_en.append(g[4])

        # 같이 쓰면 좋은 제품 보강
        if not pair_ko:
            if ings:
                meta = core[ings[0]]
                pair_ko.append(meta['easy']['bullets']['match'][0])
                pair_en.append(meta['easy']['bullets']['match'][1])
            step_key = STEP_BY_LABEL.get(cat)
            if step_key in STEP:
                pair_ko.append(STEP[step_key][0])
                pair_en.append(STEP[step_key][1])
            elif not ings and gsub != 'med':
                kind = match_type(name)
                if kind and STEP_BY_LABEL.get(kind[0]) in STEP:
                    st = STEP[STEP_BY_LABEL[kind[0]]]
                    pair_ko.append(st[0])
                    pair_en.append(st[1])
            if not pair_ko:
                if item_label == '붙이는 진통·소염 패치':
                    pair_ko.append('같은 성분의 먹는 진통제·다른 파스와 겹치지 않게 약사에게 확인해 주세요.')
                    pair_en.append('Ask the pharmacist so it does not overlap with oral painkillers or other patches.')
                elif item_label == '점안액':
                    pair_ko.append('콘택트렌즈를 빼고 넣은 뒤, 다른 점안약과는 5분 이상 간격을 두세요.')
                    pair_en.append('Take out contact lenses first, and leave at least 5 minutes between different eye drops.')
                elif item_label in ('반창고(밴드)', '하이드로콜로이드 상처 보호 패치'):
                    pair_ko.append('상처를 깨끗이 씻고 말린 뒤 붙이고, 진물이 차면 바로 교체해 주세요.')
                    pair_en.append('Clean and dry the wound before applying, and replace it when it fills with fluid.')
                elif item_label in HYGIENE_ITEMS:
                    pair_ko.append('사용 전 손을 씻고, 사용 후에는 위생적으로 보관해 주세요.')
                    pair_en.append('Wash your hands before use and store it hygienically afterwards.')
                elif gsub == 'supp' or item_label in SUPP_LABELS:
                    pair_ko.append('물과 함께, 제품 표시 섭취 방법대로 챙기세요.')
                    pair_en.append('Take with water, following the directions on the label.')
                elif gsub == 'med':
                    pair_ko.append('다른 약과 함께 쓰면 약사에게 중복 성분을 확인해 주세요.')
                    pair_en.append('If combined with other medicines, ask the pharmacist to check for overlapping ingredients.')
                elif gsub in ('life', 'oral'):
                    pair_ko.append('상처 부위는 깨끗이 한 뒤 사용하고, 사용 후 위생을 지켜 주세요.')
                    pair_en.append('Use on clean skin and keep the item hygienic after use.')
                else:
                    pair_ko.append('다른 기초 제품과 함께 매일 루틴으로 이어 가기 좋아요.')
                    pair_en.append('Easy to build into a daily routine with your other basics.')

        if not who_en:
            who_en = [CONCERN[c][1] for c in concerns[:2] if c in CONCERN] or [GROUP_DEFAULT.get(gsub, GROUP_DEFAULT['etc'])[4]]
        if not fx_en:
            fx_en = [type_en or GROUP_DEFAULT.get(gsub, GROUP_DEFAULT['etc'])[2]]
        if not pair_en:
            pair_en = ['Use with your other daily basics.']

        # ---- 한 줄 쓰면 영어 한 줄: 성분·추천 대상이 어느 한쪽에서 빠지지 않게 ----
        who_ko = [who_phrase_ko(x) for x in who_ko][:2]
        who_en = [who_phrase_en(x) for x in who_en][:2]
        while len(who_en) < len(who_ko):
            who_en.append('')
        who_fallback = who_phrase_en((kind[4] if kind else '') or GROUP_DEFAULT.get(gsub, GROUP_DEFAULT['etc'])[4])
        for i in range(len(who_ko)):
            if not who_en[i]:
                who_en[i] = who_fallback
        who_pairs = [(k, e) for k, e in zip(who_ko, who_en) if k]
        who_ko = [k for k, _ in who_pairs]
        who_en = [e for _, e in who_pairs]

        fx_ko, fx_en = pair_lines(fx_ko, fx_en, lambda ko: en_fallback_for_ko(ko, core, type_en), 3)

        pair_ko = pair_ko[:2]
        pair_en = pair_en[:2]
        while len(pair_en) < len(pair_ko):
            pair_en.append('Use with your other daily basics.')
        while len(pair_ko) < len(pair_en):
            pair_ko.append('다른 기초 제품과 함께 매일 루틴으로 이어 가기 좋아요.')

        entry['src'] = src
        entry['fx'] = {'ko': fx_ko, 'en': fx_en}
        entry['who'] = {'ko': who_ko, 'en': who_en}
        entry['pair'] = {'ko': pair_ko, 'en': pair_en}
        if pid in FX_OVERRIDES:
            ko_extra, en_extra = FX_OVERRIDES[pid]
            entry['fx']['ko'].insert(0, ko_extra)
            entry['fx']['en'].insert(0, en_extra)
        if not ings and not body:
            entry['note'] = '성분 미등록 · 제품명·카테고리 기준 안내'
        details[pid] = entry
        stats[src] += 1
    return details, stats, merged


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--app', default=APP_HTML)
    ap.add_argument('--prices', default=os.path.join(BASE, 'content', 'notion_prices.json'))
    ap.add_argument('--parsed', default=os.path.join(BASE, 'content', 'notion_details.json'))
    ap.add_argument('--out', default=os.path.join(BASE, 'public', 'product-details.json'))
    args = ap.parse_args()
    app = load_app(args.app)
    prices = load_prices(args.prices)
    notion = {pid: {'가격': price} for pid, price in prices.items() if price}
    parsed = json.load(open(args.parsed, encoding='utf-8'))
    details, stats, merged = build(app, notion, parsed)
    print(len(details), stats)
    json.dump(details, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('bytes', os.path.getsize(args.out))
