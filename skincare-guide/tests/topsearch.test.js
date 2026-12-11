// Run: node --test skincare-guide/tests/*.test.js
// 본문 상단 상시 검색창과 사이드바 검색 헤더 정리(제목 제거)가 실제 마크업에 반영됐는지 확인한다.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readHtml, sliceBetween } = require("./helpers/page");

const html = readHtml();

test("본문 최상단에 상시 검색창이 있다", () => {
  const main = sliceBetween(html, "<main ", "<!-- Top Breadcrumbs & Nav Bar -->");
  assert.match(main, /id="topSearchInput"/);
  assert.match(main, /oninput="handleTopSearch\(this\.value\)"/);
  // 모바일에서도 보여야 하므로 desktop-only 로 숨기지 않는다
  assert.ok(!/desktop-only[^>]*id="topSearchInput"/.test(html));
  assert.ok(!/id="topSearchInput"[^>]*desktop-only/.test(html));
});

test("상단 검색창은 사이드바 검색과 같은 상태를 쓴다", () => {
  const fn = sliceBetween(html, "function handleTopSearch(val) {", "\n    // 검색어를 비우고");
  assert.match(fn, /filteredQuery/);
  assert.match(fn, /scheduleSearch\(q\)/);
  assert.match(fn, /searchInput/);
  assert.match(fn, /mainSearchInput/);
  // 입력 중인 칸의 값은 덮어쓰지 않는다
  assert.match(fn, /document\.activeElement !== top/);
  assert.match(fn, /document\.activeElement !== side/);
});

test("상단 검색창도 검색어 지우기와 Enter로 결과 보기를 지원한다", () => {
  assert.match(html, /id="topSearchInput"[^>]*onkeydown="[^"]*revealSearchResults\(\)/s);
  const clear = sliceBetween(html, "function clearSearchChars() {", "// 사이드바 검색창에서");
  assert.match(clear, /topSearchInput/);
});

test("사이드바 헤더에서 'K-뷰티 성분' 제목은 화면에 보이지 않고 검색창이 전체 폭을 쓴다", () => {
  assert.match(html, /<h1 class="sr-only">K-뷰티 성분<\/h1>/);
  assert.ok(!/text-base font-extrabold[^>]*>K-뷰티 성분<\/h1>/.test(html), "제목이 화면에 남아 있음");
  const header = sliceBetween(html, "<!-- Brand & Search Header -->", "<!-- Navigation Tree");
  assert.match(header, /id="searchInput"/);
  assert.match(header, /w-full/);
});
