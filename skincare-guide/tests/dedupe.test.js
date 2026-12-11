// Run: node --test skincare-guide/tests/*.test.js
// 중복·빈 행 정리 회귀 테스트 — content/dedupe.json 기준.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readAppData } = require("./helpers/page");
const fs = require("node:fs");
const path = require("node:path");

const appData = readAppData();
const all = appData.all_products;
const DEDUPE = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "content", "dedupe.json"), "utf8"));
const byId = new Map(all.map(p => [p.id, p]));
const norm = name => String(name || "").replace(/\s+/g, "");

test("중복·빈 행으로 정한 제품은 사이트 데이터에 없다", () => {
  const still = DEDUPE.removed.filter(item => byId.has(item.id)).map(item => item.name);
  assert.deepEqual(still, [], `아직 남아 있는 중복 행: ${still.join(", ")}`);
});

test("'미등록상품' 빈 행은 사이트에 없다", () => {
  assert.equal(all.filter(p => p.name === "미등록상품").length, 0);
  assert.ok(all.some(p => p.name === "미등록상품-아시원정 360정"), "이름 있는 미등록상품 행은 유지");
});

test("이름이 같은 중복 행은 남지 않는다(가격·단위가 다른 보호 쌍 제외)", () => {
  const protectedNames = new Set(DEDUPE.protected.flatMap(item => item.names.map(norm)));
  const seen = new Map();
  all.forEach(p => {
    const key = norm(p.name);
    if (protectedNames.has(key)) return;
    seen.set(key, (seen.get(key) || 0) + 1);
  });
  const dups = [...seen.entries()].filter(([, n]) => n > 1).map(([name]) => name);
  assert.deepEqual(dups, [], `남은 중복: ${dups.join(", ")}`);
});

test("가격·단위가 달라 남긴 쌍은 그대로 있다", () => {
  const count = name => all.filter(p => norm(p.name) === norm(name)).length;
  assert.equal(count("[당쉼] 오리지널- 결명차 500ml*20ea"), 2);
  assert.equal(count("[당쉼] 오리지널- 혈당차 500ml*20ea"), 2);
  assert.equal(all.filter(p => norm(p.name) === norm("강한방 간의 신")).length, 2);
  assert.equal(count("닥터멜락신 칼슘 본딩 페이셜크림"), 1);
  assert.equal(count("[K-BEAUTY 전용] 닥터멜락신 칼슘 본딩 페이셜 크림"), 1);
});

test("가격 있는 행으로 대체한 중복은 남는 행에 성분 정보가 합쳐져 있다", () => {
  const kept = byId.get("42aa1444-1ada-81b1-a1d7-cbec17247167"); // K-BEAUTY 전용 VT 리들샷 100
  assert.ok(kept, "남는 VT 리들샷 행이 있어야 한다");
  assert.ok((kept.ingredients || []).length > 0, "병합된 성분 정보가 남아 있어야 한다");
});

test("성분 섹션·선케어 카드에도 제거한 제품이 남아 있지 않다", () => {
  const removedIds = new Set(DEDUPE.removed.map(item => item.id));
  Object.entries(appData.ingredients).forEach(([name, meta]) => {
    (meta.products || []).forEach(p => assert.ok(!removedIds.has(p.id), `${name}: ${p.name}`));
  });
  (appData.sun_products || []).forEach(p => assert.ok(!removedIds.has(p.id), p.name));
});
