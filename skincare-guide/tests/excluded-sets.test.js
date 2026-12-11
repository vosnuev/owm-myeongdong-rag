// Run: node --test skincare-guide/tests/*.test.js
// 성분 미확인 세트·기획(묶음) 상품 제외 회귀 테스트 — content/excluded_sets.json 기준.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readAppData } = require("./helpers/page");
const fs = require("node:fs");
const path = require("node:path");

const appData = readAppData();
const all = appData.all_products;
const EXCLUDED = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "content", "excluded_sets.json"), "utf8"));
const removedIds = new Set(EXCLUDED.removed.map(item => item.id));
const byId = new Map(all.map(p => [p.id, p]));
const ROOT = path.join(__dirname, "..");

test("제외 목록은 43건이고 모두 노션 화장품(성분 미확인) 행이다", () => {
  assert.equal(EXCLUDED.removed.length, 43);
  EXCLUDED.removed.forEach(item => {
    assert.ok(item.id && item.name, "id·이름 없는 항목");
    assert.equal(item.group, "beauty", `${item.name}: 화장품(성분 미확인) 행이 아님`);
  });
});

test("제외한 세트·기획 상품은 사이트 데이터에 없다", () => {
  const still = [...removedIds].filter(id => byId.has(id)).map(id => byId.get(id).name);
  assert.deepEqual(still, [], `아직 남아 있는 세트 상품: ${still.join(", ")}`);
});

test("제외한 상품은 성분 섹션·선케어 카드에도 없다", () => {
  Object.entries(appData.ingredients).forEach(([name, meta]) => {
    (meta.products || []).forEach(p => assert.ok(!removedIds.has(p.id), `${name}: ${p.name}`));
  });
  (appData.sun_products || []).forEach(p => assert.ok(!removedIds.has(p.id), p.name));
});

test("제외한 상품은 제품 상세(product-details.json)와 진열 위치에서도 빠졌다", () => {
  const details = JSON.parse(fs.readFileSync(path.join(ROOT, "public", "product-details.json"), "utf8"));
  const locations = JSON.parse(fs.readFileSync(path.join(ROOT, "content", "locations.json"), "utf8"));
  const left = [...removedIds].filter(id => details[id] || locations[id]);
  assert.deepEqual(left, [], `상세·진열 위치에 남은 id: ${left.join(", ")}`);
});

test("화장품(성분 미확인)은 243건에서 200건으로 줄었다", () => {
  assert.equal(all.filter(p => p.gsub === "beauty").length, 200);
  assert.equal(all.length, 1419);
});

test("성분 분류가 끝난 세트 상품은 그대로 남아 있다", () => {
  const kept = [
    "[옵티팜] PDRN 리쥬부스터 세트 (OWM 픽세트 13)",
    "[옵티팜] 레티놀진정케어세트 (OWM 픽세트 7)",
    "리쥬올 립세럼세트",
  ];
  kept.forEach(name => {
    const p = all.find(x => x.name === name);
    assert.ok(p, `${name}: 없음`);
    assert.ok((p.ingredients || []).length > 0, `${name}: 성분 비어 있음`);
  });
});

test("세트가 아닌 단일 제품은 제외하지 않았다", () => {
  ["[MIP] UV 쉴드 선크림", "르디퍼 스킨부스터 박스"].forEach(name => {
    assert.ok(all.some(p => p.name === name), `${name}: 없음`);
  });
});
