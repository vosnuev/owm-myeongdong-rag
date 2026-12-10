// Run: node --test skincare-guide/tests/*.test.js
// 카테고리 구성: 8개 카테고리(글로우·모공 분리)와 성분·상담 고민 매핑이 서로 어긋나지 않는지 확인한다.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readAppData, readHtml } = require("./helpers/page");
const { buildGuide, CONCERNS } = require("../public/consult.js");

const appData = readAppData();
const catById = id => appData.categories.find(c => c.id === id);

test("사이트 카테고리는 8개이고, 글로우와 모공이 따로 있다", () => {
  assert.equal(appData.categories.length, 8);
  assert.equal(new Set(appData.categories.map(c => c.id)).size, 8);
  const names = appData.categories.map(c => c.name).join(" | ");
  assert.match(names, /글로우/);
  assert.match(names, /모공/);
  // 번호는 화면 순서대로 1..8
  appData.categories.forEach((cat, i) => assert.ok(cat.name.startsWith(`${i + 1}. `), cat.name));
});

test("글로우 = 톤업·광채, 모공 = 피지 / 각질·트러블은 따로", () => {
  const glow = catById("cat4");
  const pore = catById("cat7");
  const trouble = catById("cat6");
  assert.match(glow.name, /글로우/);
  assert.deepEqual(glow.ingredients, ["비타민C", "글루타치온", "나이아신아마이드"]);
  assert.match(pore.name, /모공/);
  assert.deepEqual(pore.ingredients, ["징크", "마이크로바이옴·발효"]);
  assert.match(trouble.name, /각질/);
  // 모공 카테고리에 트러블 성분이 섞여 있지 않다
  assert.ok(!pore.ingredients.includes("AHA·BHA·PHA"));
});

test("모든 카테고리 성분은 성분 데이터가 있고, 한 성분은 한 카테고리에만 속한다", () => {
  const placed = [];
  appData.categories.forEach(cat => {
    assert.ok(cat.ingredients.length > 0, cat.name);
    cat.ingredients.forEach(ing => {
      const meta = appData.ingredients[ing];
      assert.ok(meta, `${cat.name}: ${ing} 성분 데이터 없음`);
      assert.equal(meta.cat, cat.name, `${ing} 의 소속 표기가 카테고리와 다름`);
      assert.ok(Array.isArray(meta.products) && meta.products.length > 0, `${ing} 제품 없음`);
      placed.push(ing);
    });
  });
  assert.equal(new Set(placed).size, placed.length, "성분이 두 카테고리에 중복 등록됨");
  const unplaced = Object.keys(appData.ingredients).filter(k => !placed.includes(k));
  assert.deepEqual(unplaced, [], `카테고리에 없는 성분: ${unplaced.join(", ")}`);
});

test("사이트 카테고리 8개와 상담 고민 8개가 1:1로 대응한다", () => {
  assert.equal(CONCERNS.length, 8);
  const mapped = CONCERNS.map(c => c.cat);
  assert.equal(new Set(mapped).size, 8);
  appData.categories.forEach(cat => assert.ok(mapped.includes(cat.id), cat.id));
  ["glow", "pore", "tone", "trouble"].forEach(id => assert.ok(CONCERNS.some(c => c.id === id), id));
});

test("상담 고민 '글로우'는 톤업 제품, '미백·잡티'는 색소 제품으로 이어진다", () => {
  const glow = buildGuide(appData, null, ["glow"]);
  assert.equal(glow.sections[0].concern.id, "glow");
  assert.ok(glow.sections[0].products.length >= 4);
  glow.sections[0].products.forEach(p =>
    assert.ok((p.concerns || []).includes("미백·톤업"), p.name));
  glow.sections[0].ingredients.forEach(i => assert.ok(catById("cat4").ingredients.includes(i.name)));

  const tone = buildGuide(appData, null, ["tone"]);
  assert.ok(tone.sections[0].products.length >= 4);
  tone.sections[0].products.forEach(p =>
    assert.ok((p.concerns || []).some(t => ["기미·잡티", "색소침착"].includes(t)), p.name));
});

test("상담 고민 '모공'과 '각질·트러블'은 서로 다른 제품군을 보여 준다", () => {
  const pore = buildGuide(appData, null, ["pore"]);
  assert.ok(pore.sections[0].products.length >= 4);
  pore.sections[0].products.forEach(p => assert.ok((p.concerns || []).includes("모공·피지"), p.name));

  const trouble = buildGuide(appData, null, ["trouble"]);
  assert.ok(trouble.sections[0].products.length >= 1);
  trouble.sections[0].products.forEach(p => assert.ok((p.concerns || []).includes("여드름·트러블"), p.name));

  const poreIds = new Set(pore.sections[0].products.map(p => p.id));
  assert.ok(trouble.sections[0].products.some(p => !poreIds.has(p.id)));
});

test("여덟 고민 모두 가이드 섹션과 추천 제품을 만든다", () => {
  CONCERNS.forEach(c => {
    const g = buildGuide(appData, null, [c.id]);
    assert.equal(g.sections.length, 1, c.id);
    assert.ok(g.sections[0].products.length > 0, c.id);
    assert.ok(g.sections[0].ingredients.length > 0, c.id);
  });
});

test("카테고리 버튼은 실제로 존재하는 성분만 가리킨다", () => {
  const html = readHtml();
  // 화면 안내 문구에 남은 옛 개수 표기가 없어야 한다
  assert.doesNotMatch(html, /6대 카테고리/);
  assert.doesNotMatch(html, /6대 피부 고민군/);
  // 카테고리 id 는 코드에서 쓰는 값(cat1~cat8)과 맞는다
  appData.categories.forEach((cat, i) => assert.equal(cat.id, `cat${i + 1}`));
});
