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

test("6 concerns, each mapped to one category", () => {
  assert.equal(CONCERNS.length, 6);
  const catIds = appData.categories.map(c => c.id);
  CONCERNS.forEach(c => assert.ok(catIds.includes(c.cat), c.id));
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
