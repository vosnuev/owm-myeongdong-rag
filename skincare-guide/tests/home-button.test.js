// Run: node --test skincare-guide/tests/*.test.js
// 첫 화면(홈) 복귀 버튼 회귀 테스트 — 어느 화면에서든 한 번에 개요로 돌아간다.
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const { readHtml, sliceBetween } = require("./helpers/page");

const html = readHtml();

test("상단(모바일·데스크톱)에 홈 아이콘 버튼이 있다", () => {
  assert.match(html, /onclick="goHome\(\)" aria-label="첫 화면으로"/);
  const buttons = html.match(/onclick="goHome\(\)"/g) || [];
  assert.ok(buttons.length >= 2, `홈 버튼이 ${buttons.length}개뿐`);
  assert.match(html, /function goHome\(\)/);
  // 집 모양 아이콘(SVG path)이 함께 있다
  assert.match(html, /M4 11\.2 12 4l8 7\.2/);
});

test("goHome()은 검색·특수 화면 상태를 정리하고 첫 화면으로 돌아간다", () => {
  const body = sliceBetween(html, "    // 어느 화면에서든 첫 화면으로 돌아간다", "    // Home: category overview");
  const main = { scrollTop: 420 };
  let overviewCalls = 0;
  let scrolled = null;
  const ctx = {
    filteredQuery: "판테놀",
    isSearching: true,
    isSpecial: true,
    isSunscreenSpecial: true,
    selectedTexture: "세럼",
    lastView: { type: "search" },
    allProductsQuery: "판테놀",
    clearSearchInput() {},
    closeMobileSidebar() { ctx.__sidebarClosed = true; },
    showOverview() { overviewCalls += 1; },
    document: { getElementById: () => main },
    window: { scrollTo: opts => { scrolled = opts.top; } },
    console
  };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(body, ctx, { filename: "index-inline-home.js" });
  ctx.goHome();
  assert.equal(overviewCalls, 1, "첫 화면을 한 번 그린다");
  assert.equal(ctx.isSearching, false);
  assert.equal(ctx.filteredQuery, "");
  assert.equal(ctx.allProductsQuery, "");
  assert.equal(ctx.isSpecial, false);
  assert.equal(ctx.isSunscreenSpecial, false);
  assert.equal(ctx.selectedTexture, "전체");
  assert.equal(ctx.lastView.type, "overview");
  assert.equal(ctx.__sidebarClosed, true, "모바일 사이드바를 닫는다");
  assert.equal(main.scrollTop, 0, "스크롤을 맨 위로");
  assert.equal(scrolled, 0);
});
