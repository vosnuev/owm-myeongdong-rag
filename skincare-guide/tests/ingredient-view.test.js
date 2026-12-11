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
