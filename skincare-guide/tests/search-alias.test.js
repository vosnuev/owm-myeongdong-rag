// Run: node --test skincare-guide/tests/*.test.js
// 검색 동의어(영문 약어 ↔ 한글 음차)와 한글 초성 검색 회귀 테스트.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readAppData, makeSearchSandbox } = require("./helpers/page");

const appData = readAppData();
const { ctx } = makeSearchSandbox(appData);
const search = q => ctx.searchProducts(q);
const ids = q => search(q).map(p => p.id);
const same = (a, b) => assert.deepEqual([...ids(a)].sort(), [...ids(b)].sort(), `${a} ↔ ${b}`);

test("CPR ↔ 씨피알 동의어 검색", () => {
  assert.ok(search("cpr").length > 0, "cpr 검색 결과 없음");
  same("cpr", "씨피알");
  assert.ok(search("씨피알").some(p => /CPR/i.test(p.name)), "씨피알 결과에 CPR 제품이 있다");
  assert.ok(search("CPR").length > 0);
});

test("CPR 결과는 실제로 CPR/씨피알 표기를 가진 제품뿐이다", () => {
  search("씨피알").forEach(p => {
    const text = `${p.name} ${p.brand || ""}`.toLowerCase();
    assert.ok(text.includes("cpr") || text.includes("씨피알"), p.name);
  });
});

test("약어 사전(양방향) — VT/브이티, PDRN/피디알엔, UV/유브이, RE2O/리투오", () => {
  same("vt", "브이티");
  same("pdrn", "피디알엔");
  same("uv", "유브이");
  same("re2o", "리투오");
  same("ecm", "이씨엠");
  same("egf", "이지에프");
  same("aha", "아하");
  same("bha", "바하");
  same("pha", "파하");
  same("lha", "라하");
  same("txa", "티엑스에이");
  same("md", "엠디");
  same("mgf", "엠지에프");
  same("abc", "에이비씨");
  same("panthenol", "판테놀");
  same("panthenol", "디판테놀");
});

test("한글 초성 검색 — ㅂㅇㅌ, ㄹㅁㅈ, ㄷㅌㅁㄹㅅ, ㅅㅂㅅ", () => {
  const cases = [
    ["ㅂㅇㅌ", "브이티"],
    ["ㄹㅁㅈ", "라뮤즈"],
    ["ㄷㅌㅁㄹㅅ", "닥터멜락신"],
    ["ㅅㅂㅅ", "세바식"],
    ["ㅅㅅㄴ", "석시닉"],
    ["ㄹㅌㅇ", "리투오"],
    ["ㅆㅍㅇ", "씨피알"],
  ];
  cases.forEach(([cho, word]) => {
    assert.ok(search(cho).length > 0, `${cho}: 결과 없음`);
    assert.ok(search(word).length > 0, `${word}: 결과 없음`);
    assert.ok(ids(cho).some(id => ids(word).includes(id)),
      `${cho} 결과가 ${word} 결과와 겹치지 않음`);
  });
});

test("초성 검색은 초성이 든 검색어에만 적용된다(완성형 한글은 그대로 부분일치)", () => {
  assert.ok(search("선크림").length > 0);
  assert.equal(search("제품없는단어").length, 0);
  // 'ㅂㅇㅌ'는 브이티뿐 아니라 '바이탈'처럼 같은 초성열을 가진 단어도 잡는다(초성 검색의 정상 동작).
  assert.ok(search("ㅂㅇㅌ").some(p => /브이티|\bVT\b/i.test(`${p.brand || ""} ${p.name}`)), "ㅂㅇㅌ 결과에 브이티 제품 포함");
  assert.ok(!search("ㅂㅇㅌ").some(p => /히알루론산|세라마이드/.test(p.name)), "관계없는 제품은 잡지 않는다");
});

test("동의어·초성 검색도 예외 없이 동작한다", () => {
  ["cpr", "씨피알", "ㅂㅇㅌ", "ㅁㄴㅇㄹ", "vt", "re2o", "d-panthenol"].forEach(q =>
    assert.doesNotThrow(() => search(q), q));
});
