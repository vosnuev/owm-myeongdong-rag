// Run: node --test skincare-guide/tests/*.test.js
// 성분 상세 화면의 모바일 가독성 — 제목 크기와 한글 소제목만 남았는지 확인한다.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readHtml } = require("./helpers/page");

const html = readHtml();

test("성분 상세 제목은 모바일에서 작게(22px), 넓은 화면에서만 커진다", () => {
  assert.match(html, /<h2 class="text-\[22px\] sm:text-\[30px\] md:text-\[36px\] font-extrabold text-\[#1E2420\] tracking-tight leading-tight mt-1">\$\{ingName\}<\/h2>/);
});

test("성분 상세 섹션 소제목에 영어 라벨을 찍지 않는다", () => {
  const hFn = html.slice(html.indexOf("const H = ko =>"), html.indexOf("const labels = {"));
  assert.ok(hFn.includes("${ko}"), "한글 소제목은 남는다");
  assert.ok(!hFn.includes("${en}"), "영어 라벨은 출력하지 않는다");
  ["H(\"Recommended for\"", "H(\"Effect\"", "H(\"Counseling Notes\""].forEach(call =>
    assert.ok(!html.includes(call), `${call} 호출이 남아 있음`));
  assert.ok(!/Why it works/.test(html), "상담 불릿의 영어 라벨 제거");
});

test("성분 상세 헤더는 모바일에서 여백을 줄인다", () => {
  assert.match(html, /ingredient-header-row pb-3 sm:pb-5/);
});

test("제품 행에 .map 콜백 인덱스(0,1,2…)가 찍히지 않는다", () => {
  // productRow 는 두 번째 인자를 문자열일 때만 출력한다
  assert.match(html, /const extra = typeof headerExtra === "string" \? headerExtra : "";/);
  assert.match(html, /\$\{extra\}/);
  // 목록 렌더링은 인덱스를 넘기지 않는 형태만 쓴다
  assert.doesNotMatch(html, /\.map\(productRow\)/);
  const calls = html.match(/\.map\(product => productRow\(product\)\)/g) || [];
  assert.ok(calls.length >= 5, `제품 목록 호출 ${calls.length}곳`);
});

test("제품 카드 설명은 '-' 불릿 네 줄(제형·성분·함량·효과·추천)로 정리한다", () => {
  assert.match(html, /function productBullets\(p\)/);
  ["<b>제형</b>", "<b>성분·함량</b>", "<b>효과</b>", "<b>추천</b>"].forEach(label =>
    assert.ok(html.includes(label), `${label} 라벨 없음`));
  assert.match(html, /lines\.map\(line => `<li>- \$\{line\}<\/li>`\)/);
});

test("ppm 은 %로 환산한다 (10,000ppm = 1%)", () => {
  const body = html.slice(html.indexOf("    function ppmToPercent(text) {"), html.indexOf("    // 카드 설명은 줄글 대신"));
  const vm = require("node:vm");
  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext(body + "\nglobalThis.f = ppmToPercent;", ctx);
  assert.equal(ctx.f("52000 ppm"), "5.2%");
  assert.equal(ctx.f("52,000ppm"), "5.2%");
  assert.equal(ctx.f("500ppm"), "0.05%");
  assert.equal(ctx.f("1,000ppm"), "0.1%");
  assert.equal(ctx.f("나이아신아마이드 5%"), "나이아신아마이드 5%");
});

test("매장 진열 위치는 주황색으로 표시한다", () => {
  assert.match(html, /text-\[11px\] font-bold text-\[#D95F02\]/);
  const css = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "public", "styles.css"), "utf8");
  assert.match(css, /\.pd-loc \{[^}]*color: #D95F02/);
});

test("카드 문구는 명사형으로 끝내고, 어려운 용어를 쉬운 말로 바꾼다", () => {
  const vm = require("node:vm");
  const start = html.indexOf("    // 어려운 전문 용어를 매장에서 바로 쓸 수 있는 쉬운 말로 바꾼다.");
  const end = html.indexOf("    // 표기 함량의 ppm 을 %로 환산한다");
  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext(html.slice(start, end) + "\nglobalThis.plainWords = plainWords; globalThis.nounPhrase = nounPhrase;", ctx);
  assert.equal(ctx.plainWords("콜라겐·엘라스틴 ECM으로 진피 구조를 채워"), "콜라겐·엘라스틴 성분으로 피부 속 구조를 채워");
  assert.equal(ctx.plainWords("ECM(세포외기질)"), "피부 속 구조");
  assert.equal(ctx.plainWords("표피 장벽"), "피부 겉면 장벽");
  // 문장 → 명사형
  assert.equal(ctx.nounPhrase("약해진 피부 벽 회복에 도움을 줘요."), "약해진 피부 벽 회복 도움");
  assert.equal(ctx.nounPhrase("모공·잔주름이 고민인 고객에게 추천해요."), "모공·잔주름이 고민인 고객에게 추천");
  assert.equal(ctx.nounPhrase("이런 고객에게 추천해요 — 쉽게 붉어지는 피부"), "쉽게 붉어지는 피부");
  assert.ok(!/해요$/.test(ctx.nounPhrase("속건조 해결에 도움을 줘요.")));
});

test("셀렉소(세렉소) AAPE·블랙라벨 제품은 줄기세포 섹션에 들어간다", () => {
  const { readAppData } = require("./helpers/page");
  const appData = readAppData();
  const ids = appData.ingredients["줄기세포·인체세포배양액"].products.map(p => p.name);
  ["세렉소 하이드로 실링 마스크", "세렉소 블랙라벨 크림", "셀렉소 AAPE 헤어토닉"].forEach(name =>
    assert.ok(ids.some(n => n.includes(name)), `${name} 누락`));
  assert.ok(appData.ingredients["줄기세포·인체세포배양액"].total_prods >= 10);
});

test("상세 모달 효과·기능은 짧은 명사구로 줄인다", () => {
  const vm = require("node:vm");
  const start = html.indexOf("    // 상세 모달의 '효과·기능'은 긴 문장 대신 짧은 명사구로 보여준다.");
  const end = html.indexOf("    function pdList(items, cls) {");
  const plainStart = html.indexOf("    // 어려운 전문 용어를 매장에서 바로 쓸 수 있는 쉬운 말로 바꾼다.");
  const plainEnd = html.indexOf("    // 표기 함량의 ppm 을 %로 환산한다");
  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext(html.slice(plainStart, plainEnd) + "\n" + html.slice(start, end) +
    "\nglobalThis.shortEffect = shortEffect; globalThis.shortEffectEn = shortEffectEn;", ctx);
  const ko = ctx.shortEffect("판테놀 3% — 피부 진정과 자극 완화에 도움을 줘요");
  assert.ok(ko.startsWith("판테놀 3% — "), ko);
  assert.ok(!/줘요|해요|합니다/.test(ko), ko);
  assert.ok(ko.length <= 34, ko);
  const ko2 = ctx.shortEffect("비타민C… — 항산화와 데일리 안색 정돈에 도움을 줘요. 함량은 미백 기준보다 낮아요");
  assert.ok(!ko2.includes("함량은"), ko2);
  const en = ctx.shortEffectEn("Panthenol — Repairs a weak skin barrier");
  assert.equal(en, "Panthenol — Repairs a weak skin barrier");
  assert.match(html, /key === "fx" \? \(block\.ko \|\| \[\]\)\.map\(shortEffect\)/);
});

test("상세 모달 '추천 대상' 영어는 2인칭 응대 표현으로 바뀐다", () => {
  const vm = require("node:vm");
  const start = html.indexOf("    // '추천 대상' 영어는 외국인 손님에게 바로 말할 수 있는 2인칭 표현으로 바꾼다.");
  const end = html.indexOf("    function pdList(items, cls) {");
  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext(html.slice(start, end) + "\nglobalThis.guestWho = guestWho;", ctx);
  assert.equal(ctx.guestWho("People whose red breakouts keep coming back"),
    "Great if your red breakouts keep coming back");
  assert.equal(ctx.guestWho("people who want a light daily sunscreen"),
    "Recommended if you want a light daily sunscreen");
  assert.equal(ctx.guestWho("People with recurring clogged pores"),
    "Best if you have recurring clogged pores");
  assert.equal(ctx.guestWho("Those who use retinol at night"),
    "Ideal when you use retinol at night");
  assert.equal(ctx.guestWho("Fine lines, dull tone"), "Fine lines, dull tone");
  assert.match(html, /key === "who" \? \(block\.en \|\| \[\]\)\.map\(guestWho\)/);
});

test("제품별 카드 문구(card_fx·card_who)를 먼저 쓰고, 르디퍼RX 5종에 들어 있다", () => {
  assert.match(html, /p\.card_fx \|\|/);
  assert.match(html, /p\.card_who \|\|/);
  const { readAppData } = require("./helpers/page");
  const appData = readAppData();
  const names = ["스킨부스터 박스", "스킨부스터 바이 르디퍼", "스킨톡스 바이 르디퍼", "스킨토닝 바이 르디퍼", "부스터 시너지 크림"];
  names.forEach(name => {
    const p = appData.all_products.find(q => q.name.includes(name));
    assert.ok(p, `${name} 없음`);
    assert.ok(p.card_fx && p.card_fx.length > 6, `${name} card_fx 없음`);
    assert.ok(p.card_who && p.card_who.endsWith("고객"), `${name} card_who 없음`);
    assert.ok(!/해요|입니다|\.$/.test(p.card_fx), `${name} card_fx 명사형 아님: ${p.card_fx}`);
  });
});
