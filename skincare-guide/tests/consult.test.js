// Run: node --test skincare-guide/tests/
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { buildGuide, CONCERNS, SKIN_TYPES, productForm } = require("../public/consult.js");

// Real data: the appData object embedded in index.html
const html = fs.readFileSync(path.join(__dirname, "../public/index.html"), "utf8");
const line = html.split("\n").find(l => l.trim().startsWith("const appData = "));
const appData = JSON.parse(line.trim().replace(/^const appData = /, "").replace(/;$/, ""));

const tagsOf = id => CONCERNS.find(c => c.id === id).tags;
const hits = (p, id) => (p.concerns || []).some(t => tagsOf(id).includes(t));

test("8 concerns (incl. glow & pore), each mapped to one category", () => {
  assert.equal(CONCERNS.length, 8);
  const catIds = appData.categories.map(c => c.id);
  CONCERNS.forEach(c => assert.ok(catIds.includes(c.cat), c.id));
  // 한 고민 = 한 카테고리, 중복 없음
  assert.equal(new Set(CONCERNS.map(c => c.cat)).size, CONCERNS.length);
  // 글로우와 모공은 독립된 고민 항목
  assert.ok(CONCERNS.some(c => c.id === "glow"));
  assert.ok(CONCERNS.some(c => c.id === "pore"));
  assert.notEqual(CONCERNS.find(c => c.id === "glow").cat, CONCERNS.find(c => c.id === "tone").cat);
  assert.notEqual(CONCERNS.find(c => c.id === "pore").cat, CONCERNS.find(c => c.id === "trouble").cat);
});

test("no skin type or concern selected -> empty guide", () => {
  const g = buildGuide(appData, null, []);
  assert.equal(g.sections.length, 0);
  assert.equal(g.topPicks.length, 0);
});

test("skin type can skip concerns and still get type-based recommendations", () => {
  const g = buildGuide(appData, "dry", []);
  assert.equal(g.sections.length, 0);
  assert.ok(g.topPicks.length > 0);
  assert.ok(g.routine.length > 0);
});

test("one section per selected concern, in selection order", () => {
  const g = buildGuide(appData, "dry", ["wrinkle", "calm"]);
  assert.deepEqual(g.sections.map(s => s.concern.id), ["wrinkle", "calm"]);
});

test("section ingredients come from the concern's category, at most 3", () => {
  const g = buildGuide(appData, null, ["dry", "tone", "pore"]);
  g.sections.forEach(s => {
    const cat = appData.categories.find(c => c.id === s.concern.cat);
    assert.ok(s.ingredients.length >= 1 && s.ingredients.length <= 3);
    s.ingredients.forEach(i => assert.ok(cat.ingredients.includes(i.name), i.name));
  });
});

test("section products all match that concern, no duplicates, at most 4", () => {
  const g = buildGuide(appData, "oily", ["dry", "calm", "wrinkle", "pore"]);
  g.sections.forEach(s => {
    assert.ok(s.products.length > 0 && s.products.length <= 4, s.concern.id);
    s.products.forEach(p => assert.ok(hits(p, s.concern.id), `${s.concern.id}: ${p.name}`));
    assert.equal(new Set(s.products.map(p => p.id)).size, s.products.length);
  });
});

test("top picks: up to 3, unique, prefer products covering several concerns", () => {
  const g = buildGuide(appData, "dry", ["dry", "calm"]);
  assert.ok(g.topPicks.length >= 1);
  assert.equal(new Set(g.topPicks.map(p => p.id)).size, g.topPicks.length);
  assert.equal(new Set(g.topPicks.map(p => p.category)).size, g.topPicks.length);
  assert.ok(g.topPicks.some(p => hits(p, "dry") && hits(p, "calm")));
});

test("top picks show at most one product per skincare category", () => {
  const g = buildGuide(appData, "dry", ["dry", "sun"]);
  assert.ok(g.topPicks.every(p => !["이너뷰티", "마스크·패치·패드"].includes(p.category)));
  assert.equal(new Set(g.topPicks.map(productForm)).size, g.topPicks.length);
});

test("sun concern uses sunscreen data, never the diet ingredient", () => {
  const g = buildGuide(appData, null, ["sun"]);
  const s = g.sections[0];
  assert.ok(!s.ingredients.some(i => i.name === "다이어트 원료"));
  assert.ok(s.products.length > 0);
  s.products.forEach(p => assert.ok(hits(p, "sun")));
});

test("sensitive skin: harsh actives are not first and carry a caution", () => {
  const g = buildGuide(appData, "sensitive", ["pore", "wrinkle", "tone"]);
  const harsh = SKIN_TYPES.sensitive.caution;
  g.sections.forEach(s => {
    assert.ok(!harsh.includes(s.ingredients[0].name), `${s.concern.id} first = ${s.ingredients[0].name}`);
    s.ingredients.filter(i => harsh.includes(i.name)).forEach(i => assert.ok(i.caution));
  });
});

test("dry skin boosts barrier ingredients", () => {
  const g = buildGuide(appData, "dry", ["dry"]);
  assert.ok(SKIN_TYPES.dry.boost.includes(g.sections[0].ingredients[0].name));
});

test("skipped skin type (null) works and reports no type", () => {
  const g = buildGuide(appData, null, ["calm"]);
  assert.equal(g.skinType, null);
  assert.ok(g.sections[0].products.length > 0);
});

test("routine is ordered cleanser -> toner -> serum -> cream -> sunscreen", () => {
  const order = ["클렌저", "토너·미스트", "세럼·앰플", "크림·로션", "선케어"];
  const g = buildGuide(appData, "dry", ["dry", "calm", "sun"]);
  const idx = g.routine.map(r => order.indexOf(r.step));
  assert.ok(idx.every(i => i >= 0));
  assert.deepEqual([...idx].sort((a, b) => a - b), idx);
  assert.ok(g.routine.some(r => r.step === "선케어"));
});

test("unknown ids are ignored", () => {
  const g = buildGuide(appData, "alien", ["nope", "calm"]);
  assert.equal(g.skinType, null);
  assert.equal(g.sections.length, 1);
});

test("admin recommended products win close recommendation ties", () => {
  const product = id => ({ id, name: id, brand: "테스트", category: "크림·로션",
    concerns: ["속건조·보습"], ingredients: ["히알루론산"], image: "/test.webp" });
  const data = {
    categories: [{ id: "cat1", ingredients: ["히알루론산"] }],
    ingredients: { "히알루론산": { products: [product("normal"), product("preferred")] } },
    sun_products: []
  };
  const g = buildGuide(data, null, ["dry"], { recommendedIds: ["preferred"] });
  assert.equal(g.sections[0].products[0].id, "preferred");
});

// ---- 구매 체크 · 고민상담 DB 기록 ----
const { boughtIngredients, buildConsultPayload, recordJumpLabel } = require("../public/consult.js");
const sampleProducts = [
  { id: "p1", name: "제품1", brand: "브랜드A", category: "크림·로션", ingredients: ["히알루론산", "판테놀"] },
  { id: "p2", name: "제품2", brand: "브랜드B", category: "세럼·앰플", ingredients: ["판테놀", "나이아신아마이드"] }
];

test("bought ingredients are deduped in purchase order", () => {
  assert.deepEqual(boughtIngredients(sampleProducts), ["히알루론산", "판테놀", "나이아신아마이드"]);
  assert.deepEqual(boughtIngredients([]), []);
  assert.deepEqual(boughtIngredients([null, { name: "x" }]), []);
});

test("consult payload keeps the consultation fields the DB expects", () => {
  const p = buildConsultPayload({
    skinTypeId: "sensitive", concernIds: ["tone", "calm"], products: sampleProducts,
    nationality: " 일본 ", notes: " 레티놀 제외 ", date: "2026-12-10T06:00:00.000Z"
  });
  assert.deepEqual(Object.keys(p), ["date", "nationality", "skinType", "concerns", "boughtProducts", "boughtIngredients", "notes"]);
  assert.equal(p.date, "2026-12-10T06:00:00.000Z");
  assert.equal(p.nationality, "일본");
  assert.equal(p.skinType, "민감성");
  assert.deepEqual(p.concerns, ["미백·잡티", "붉은기·진정"]);
  assert.deepEqual(p.boughtProducts, [
    { id: "p1", name: "제품1", brand: "브랜드A", category: "크림·로션" },
    { id: "p2", name: "제품2", brand: "브랜드B", category: "세럼·앰플" }
  ]);
  assert.deepEqual(p.boughtIngredients, ["히알루론산", "판테놀", "나이아신아마이드"]);
  assert.equal(p.notes, "레티놀 제외");
});

test("record jump label shows the purchase count only when something is checked", () => {
  assert.equal(recordJumpLabel(0), "손님 상담 기록 바로가기 ↓");
  assert.equal(recordJumpLabel(undefined), "손님 상담 기록 바로가기 ↓");
  assert.equal(recordJumpLabel(3), "손님 상담 기록 바로가기 (3개) ↓");
});

// 파일 안에서 화면 구조(버튼 → 기록 섹션)가 같이 유지되는지 가볍게 확인한다.
test("guide top has a jump button that targets the record section", () => {
  const src = fs.readFileSync(path.join(__dirname, "../public/consult.js"), "utf8");
  assert.match(src, /id="consultRecord"/);
  assert.match(src, /Consult\.jumpToRecord\(\)/);
  assert.match(src, /scrollIntoView\(\{ behavior: "smooth", block: "start" \}\)/);
  assert.match(src, /\$\{jumpButtonHTML\(\)\}/);
});

test("consult payload tolerates a skipped skin type and no purchases", () => {
  const p = buildConsultPayload({ concernIds: ["unknown"] });
  assert.equal(p.skinType, "");
  assert.deepEqual(p.concerns, []);
  assert.deepEqual(p.boughtProducts, []);
  assert.deepEqual(p.boughtIngredients, []);
  assert.equal(p.nationality, "");
  assert.ok(!Number.isNaN(Date.parse(p.date)));
});

// ---- 모바일 카드 레이아웃 · 구매 체크 UI (2026-12-11) ----
test("구매 체크는 카드 오른쪽의 작은 체크박스이고, 제품명 열이 가로 폭을 쓴다", () => {
  const html = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "public", "consult.js"), "utf8");
  const page = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "public", "index.html"), "utf8");
  // 왼쪽 큰 [구매] 박스 제거
  assert.doesNotMatch(html, /w-12 h-12/);
  assert.doesNotMatch(html, />구매</);
  // 작은 체크박스 (24px)
  assert.match(html, /w-6 h-6 rounded-md border-2/);
  // consultRow 는 제품 행에 체크박스를 넘겨 오른쪽 위에 붙인다
  assert.match(html, /productRow\(p, buyButton\(p\)\)/);
  // 위치 배지는 모바일에서 제품명 아래 줄(w-full), 넓은 화면에서 오른쪽
  assert.match(page, /block min-w-0 flex-1 text-left sm:flex-none sm:text-right/);
  // 모바일에서 '위치 미등록'은 카드마다 줄을 차지하지 않는다
  assert.match(page, /hidden sm:inline-block text-\[11px\] text-\[#A3ADA5\]/);
  // 긴 단어도 세로로 꺾이지 않게 break-keep
  assert.match(page, /leading-snug mt-0\.5 break-keep/);
});
