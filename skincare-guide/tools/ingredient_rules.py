"""성분 자동 분류 규칙 — 노션 '핵심 성분'이 비어 있는 제품을 26대 성분 섹션 또는 '기타' 묶음에 배치한다.

원칙
----
* 제품명·브랜드·카테고리에서 **명시적으로 확인되는** 성분만 넣는다. 추측으로 성분을 만들지 않는다.
* 의약품·의료기기·구강용품·잡화처럼 스킨케어가 아닌 제품은 성분 섹션에 넣지 않고 '기타'로 보낸다.
* 이름에 성분명이 없더라도 제조사 전성분으로 확인한 제품은 OVERRIDES에 근거와 함께 적는다.
* 규칙에 걸리지 않은 제품은 '기타 · 일반/의약품(성분 미분류)' 안의 세부 묶음으로만 보낸다.

`sync_notion.py`와 `apply_classification.py`가 함께 쓴다.
"""
import re

# 스킨케어/이너뷰티 제형을 가리키는 말 (제품명 기준)
COSMETIC_WORDS = [
    '세럼', '앰플', '토너', '로션', '크림', '마스크', '마스크팩', '클렌저', '클렌징', '워시', '폼',
    '패드', '미스트', '에센스', '선크림', '선스틱', '선세럼', '선케어', '쿠션', '립밤', '립',
    '샴푸', '트리트먼트', '스킨', '젤크림', '오일', '밤', '부스터', '스틱', '파우더', '스크럽',
    '미백', '주름', '안티에이징', '리프팅', '보습', '수분', '진정', '탄력', '톤업', '브라이트닝',
    '글로우', '헤어', '스칼프', '두피', '쿠션', '비비', '립오일', '필오프', '앰플마스크',
]
# 의약품 제형 표기 — 보충제 이름에도 흔히 붙어 단독으로는 의약품 판단 근거가 약하다
DRUG_FORMS = [
    '연고', '점안액', '현탁액', '시럽', '과립', '플라스타', '카타플라스마', '트로키', '외용액', '에어로솔',
    '좌제', '캡슐', '캅셀', '엑스과립', '연조엑스', '건조엑스', '산제', '로젠지',
]
# 의약품 고유 표기·브랜드 (이 말이 있으면 의약품으로 본다)
DRUG_TOKENS = [
    '정', '환', '캡슐', '캅셀',
    '마데카솔', '마데카밴드', '스카덤', '노스카딘', '아크논', '애크논', '클리어틴', '도미나', '아젤리아',
    '비판텐', '케펨', '디펜', '신신파스', '아렉스', '안티푸라민', '듀오덤', '이지덤', '큐어반', '타이레놀',
    '판피린', '콜대원', '한풍', '광동', '아이오쿨', '시크린', '아이미루', '로토', '리안점안', '베나치오',
    '스트렙실', '우황청심원', '경옥고', '침향환', '소청룡탕', '청폐탕', '당수롱', '트로겐', '헤파토스',
    '판콜', '모드콜', '탁센', '이지엔6', '레돌민', '알레그라', '벤포벨', '마그랑비', '마그비스피드',
    '비맥스', '에바치온', '훼라민', '마이보라', '센코딜', '코메키나', '아시원', '리버치온', '트리겔',
    '라라올라', '쿨드림', '까스앤프리', '액티리버', '징코메디', '페리비타', '비오딕', '아졸정', '알룬정',
    '유로펜', '파미딘', '트립라인', '지민에스', '엑스콜디', '소하자임', '훼마틴', '마이씬', '마인트롤',
    '맥타정', '세비타', '아프타치', '이치원', '인후신', '장쾌락', '제이부틴', '파네린', '타나솔',
    '덴드로프', '메카인', '브레이닝', '아미푸렉스', '세나트리플', '레보골드', '산타몬', '인사큐어',
    '큐업액', '평온액', '익수공진단', '포타겔', '파티마겔', '스카폴라', '디오라인', '허브쵸크', '해피트립',
    '멜리안', '도미다', '플로나핏', '제놀', '알지싹', '소화', '생리통', '비염', '숙면', '유한',
]
# 의료기기·생활잡화 표기
DEVICE_WORDS = [
    '보호대', '밴드', '스트랩', '부목', '테이핑', '서포트', '디바이스', '소닉', 'VMD', '진열대',
    '쇼핑백', '타포린백', '스티커', '거울', '퍼프', '브러시', '핫팩', '온열', '생리대', '기저귀',
    '물티슈', '세정기', '네일패치', '풋패드', '풋스크러버', '롤러', '페이스라이너',
    '질세정', '마스크(KF', 'KF94', 'KF80', '손소독', '구강티슈',
]
ORAL_WORDS = ['치약', '칫솔', '치실', '치간', '가글', '구강', '양치', '덴티', '불소']
SUPPLEMENT_WORDS = [
    '유산균', '프로바이오틱스', '비타민', '오메가3', '루테인', '마그네슘', '아연', '칼슘', '엽산',
    '콘드로이친', 'MSM', '코큐텐', 'CoQ10', '홍삼', '효소', '가르시니아', '다이어트', '체지방',
    '시서스', '늘씬', '밀크씨슬', '비오틴', '철분', '멜라토닌', '구미', '즙', '주스', '티백',
    '프로폴리스', '아스타잔틴', '엽산', '콜라겐', '글루타치온', 'NMN',
]

STRONG_FORMS = ['연고', '점안액', '현탁액', '시럽', '과립', '플라스타', '카타플라스마', '트로키', '외용액', '에어로솔', '좌제']
STRONG_COSMETIC_WORDS = [
    '세럼', '앰플', '토너', '로션', '크림', '마스크', '마스크팩', '클렌저', '클렌징', '워시', '폼',
    '패드', '미스트', '에센스', '선크림', '선스틱', '선세럼', '선케어', '쿠션', '립밤', '샴푸',
    '트리트먼트', '젤크림', '오일', '파우더', '스크럽', '필오프', '앰플마스크', '핸드크림', '아이크림',
    '패치', '부스터', '세트', 'set', '기획',
]

COSMETIC_CATEGORIES = {'세럼·앰플', '크림·로션', '마스크·패치·패드', '선케어', '토너·미스트',
                       '클렌저', '아이크림', '립', '메이크업', '두피·헤어'}

# (성분, 제품명에서 찾을 정규식, 비고)
RULES = [
    ('히알루론산', [r'히알', r'하이알', r'hyal'], '히알/하이알'),
    ('판테놀', [r'판테놀', r'판테톨', r'판테노', r'펜테놀', r'panthenol', r'판텐'], '판테놀/판테톨/판텐'),
    ('세라마이드', [r'세라마이드', r'세라마이', r'세라딥', r'세라마', r'ceramid'], '세라마이드/세라딥'),
    ('엑토인', [r'엑토인', r'ectoin'], '엑토인'),
    ('스쿠알란', [r'스쿠알란', r'squalane'], '스쿠알란'),
    ('병풀·시카(TECA)', [r'시카', r'cica', r'병풀', r'마데카', r'madeca', r'센텔라', r'centella',
                     r'테카플러스', r'마데세라', r'마데쎄라'], '시카/병풀/마데카/센텔라/테카'),
    ('PDRN', [r'pdrn', r'피디알엔', r'리쥬올', r'리쥬란'], 'PDRN/피디알엔/리쥬올/리쥬란'),
    ('엑소좀', [r'엑소좀', r'exosome'], '엑소좀'),
    ('사이토카인·EGF', [r'egf', r'이지에프', r'사이토카인', r'cytokine'], 'EGF/사이토카인'),
    ('PDLLA', [r'pdlla', r'피디엘엘에이', r'쥬베룩', r'쥬베클'], 'PDLLA/쥬베룩/쥬베클'),
    ('나이아신아마이드', [r'나이아신', r'niacinamide'], '나이아신아마이드'),
    ('비타민C', [r'비타민c', r'비타c', r'비타민씨', r'아스코빅', r'아스코르빅', r'ascorbic'], '비타민C/비타C'),
    ('글루타치온', [r'글루타치온', r'glutathione'], '글루타치온'),
    ('트라넥삼산', [r'트라넥삼', r'트라넥사믹', r'tranexamic'], '트라넥삼산'),
    ('알부틴', [r'알부틴', r'arbutin'], '알부틴'),
    ('히드로퀴논', [r'히드로퀴논', r'hydroquinone'], '히드로퀴논'),
    ('아데노신', [r'아데노신', r'adenosine'], '아데노신'),
    ('레티놀·레티날', [r'레티놀', r'레티날', r'retinol', r'retinal', r'레티노이드'], '레티놀/레티날'),
    ('펩타이드', [r'펩타이드', r'펩티드', r'peptide', r'펩티에이징'], '펩타이드/펩티드'),
    ('콜라겐', [r'콜라겐', r'collagen'], '콜라겐'),
    ('NMN·NAD', [r'nmn', r'엔엠엔', r'nad\+'], 'NMN/NAD'),
    ('AHA·BHA·PHA', [r'바하\s*딥', r'바하딥', r'\bbha\b', r'\baha\b', r'\bpha\b', r'애씨드'], '바하/BHA/AHA/PHA/애씨드'),
    ('세바식', [r'세바식', r'sebacic'], '세바식(세바식애씨드)'),
    ('석시닉', [r'석시닉', r'succinic'], '석시닉(석시닉애씨드)'),
    ('징크', [r'징크', r'zinc'], '징크'),
    ('마이크로바이옴·발효', [r'마이크로바이옴', r'바이옴', r'갈락토미세스', r'ferment'], '마이크로바이옴/갈락토미세스'),
    ('다이어트 원료', [r'가르시니아', r'다이어트', r'체지방', r'시서스', r'슬림컷', r'림포티', r'슬림다운'], '가르시니아/다이어트/체지방'),
]

# 스킨케어(바르는 제품)에만 해당하는 성분 — 이너뷰티(먹는 제품)에는 붙이지 않는다.
TOPICAL_ONLY = {
    '히알루론산', '판테놀', '세라마이드', '엑토인', '스쿠알란', '병풀·시카(TECA)', 'PDRN', '엑소좀',
    '사이토카인·EGF', 'PDLLA', '나이아신아마이드', '트라넥삼산', '알부틴', '히드로퀴논', '아데노신',
    '레티놀·레티날', 'AHA·BHA·PHA', '징크', '마이크로바이옴·발효', '세바식', '석시닉',
}

# 제조사 전성분으로 확인한 제품 (제품명 정규식, 성분, 근거)
OVERRIDES = [
    (r'닥터멜락신\s*칼슘\s*본딩\s*페이셜\s*크림',
     ['나이아신아마이드', '스쿠알란', '판테놀', '아데노신', '히알루론산', '세라마이드', '펩타이드', '콜라겐', '사이토카인·EGF'],
     '제조사 전성분: 나이아신아마이드·스쿠알란·판테놀·아데노신·5종 세라마이드·펩타이드 복합체·콜라겐아미노산·sh-올리고펩타이드-1'),
    (r'닥터멜락신\s*칼슘\s*본딩\s*세럼',
     ['나이아신아마이드', '아데노신', '히알루론산', '판테놀', '콜라겐', '병풀·시카(TECA)', '마이크로바이옴·발효', '펩타이드'],
     '제조사 전성분: 나이아신아마이드·아데노신·소듐하이알루로네이트·판테놀·콜라겐아미노산·병풀추출물·락토코쿠스발효용해물·5종 펩타이드'),
    (r'닥터멜락신\s*칼슘\s*본딩\s*아이크림',
     ['나이아신아마이드', '스쿠알란', '아데노신', '히알루론산', '콜라겐', '펩타이드'],
     '제조사 전성분: 나이아신아마이드·스쿠알란·아데노신·히알루론산 5종·하이드롤라이즈드콜라겐·펩타이드 복합체'),
]

OTHER_GROUPS = [
    ('med', '일반의약품·의료용품'),
    ('supp', '건강기능식품·이너뷰티'),
    ('beauty', '화장품 (성분 미확인)'),
    ('oral', '구강·위생'),
    ('life', '생활잡화·뷰티소품'),
    ('etc', '기타 미분류'),
]


def _norm(text):
    return re.sub(r'\s+', '', (text or '').lower())


def _has(text, words):
    return any(w.lower() in text for w in words)


def kind_of(name, brand='', category=''):
    """제품 성격: cosmetic(바르는 화장품) / inner(먹는 이너뷰티) / drug / device / oral / unknown"""
    n = _norm(name)
    if category in COSMETIC_CATEGORIES:
        return {'cosmetic': True, 'inner': False, 'drug': False, 'device': False, 'oral': False}
    if category == '의약품':
        return {'cosmetic': False, 'inner': False, 'drug': True, 'device': False, 'oral': False}
    if category == '이너뷰티':
        return {'cosmetic': False, 'inner': True, 'drug': False, 'device': False, 'oral': False}

    oral = _has(n, ORAL_WORDS)
    if oral:
        return {'cosmetic': False, 'inner': False, 'drug': False, 'device': False, 'oral': True}

    # 1) 의약품 고유 이름
    brand_drug = _has(n, [t for t in DRUG_TOKENS if t not in ('정', '환', '캡슐', '캅셀')])
    if brand_drug:
        return {'cosmetic': False, 'inner': False, 'drug': True, 'device': False, 'oral': False}
    # 2) 연고·점안액·시럽처럼 화장품에 쓰이지 않는 제형
    if _has(n, STRONG_FORMS):
        return {'cosmetic': False, 'inner': False, 'drug': True, 'device': False, 'oral': False}

    # 3) 먹는 제형(포·정·구미·젤리·스틱·샷)이면 이너뷰티
    strong_cosmetic = _has(n, STRONG_COSMETIC_WORDS)
    if not strong_cosmetic and re.search(r'(구미|젤리|(\d+)?포$|정$|스틱$|샷$|파우치|30포|14포|7포|30정|60정)', n):
        return {'cosmetic': False, 'inner': True, 'drug': False, 'device': False, 'oral': False}

    # 4) 화장품 제형
    if strong_cosmetic:
        return {'cosmetic': True, 'inner': False, 'drug': False, 'device': False, 'oral': False}

    # 5) 영양제
    if _has(n, SUPPLEMENT_WORDS):
        return {'cosmetic': False, 'inner': True, 'drug': False, 'device': False, 'oral': False}

    # 6) 알약·캡슐(영양제로 보기 어려운 것)
    if re.search(r'((정|환)(?=[\d(]|$)|캡슐|캅셀|캡(?=\d)|\d(cap|c))', n) or _has(n, DRUG_FORMS):
        return {'cosmetic': False, 'inner': False, 'drug': True, 'device': False, 'oral': False}

    # 7) 기기·잡화
    if _has(n, DEVICE_WORDS):
        return {'cosmetic': False, 'inner': False, 'drug': False, 'device': True, 'oral': False}

    return {'cosmetic': False, 'inner': False, 'drug': False, 'device': False, 'oral': False}


def classify(name, brand='', category=''):
    """제품 하나를 분류한다.

    반환: dict(ingredients=[...], evidence=str|None, group=str, kind=dict)
    ingredients가 비어 있으면 group이 '기타' 세부 묶음이 된다.
    """
    kind = kind_of(name, brand, category)
    n = _norm(name)
    if kind['drug'] or kind['device'] or kind['oral']:
        group = 'oral' if kind['oral'] else ('life' if kind['device'] else 'med')
        return {'ingredients': [], 'evidence': None, 'group': group, 'kind': kind}

    for pattern, ingredients, note in OVERRIDES:
        if re.search(pattern, n):
            return {'ingredients': list(ingredients), 'evidence': note, 'group': None, 'kind': kind}

    if kind['cosmetic'] or kind['inner']:
        found = []
        for ing, patterns, _note in RULES:
            if ing in TOPICAL_ONLY and not kind['cosmetic']:
                continue
            if any(re.search(p, n) for p in patterns):
                found.append(ing)
        if found:
            return {'ingredients': found, 'evidence': '제품명 키워드', 'group': None, 'kind': kind}

    if kind['inner']:
        group = 'supp'
    elif kind['cosmetic']:
        group = 'beauty'
    else:
        group = 'etc'
    return {'ingredients': [], 'evidence': None, 'group': group, 'kind': kind}
