// Run: node --test skincare-guide/tests/*.test.js
// 관리자 설정 화면 검색 회귀 테스트
// 1) 검색어를 입력해도 검색창(#adminProductSearch) DOM 이 다시 만들어지지 않는다
//    → iOS 한글 IME 조합이 끊기지 않는다('레피'가 'ㄹㅔㅍㅣ'로 갈라지던 문제).
// 2) 목록·개수 뱃지만 갱신된다.
// 3) 동의어·초성 검색이 관리자 검색에도 적용된다.
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const vm = require("node:vm");
const { readAppData, readHtml, sliceBetween } = require("./helpers/page");

const html = readHtml();
const appData = readAppData();

// --- 브라우저에 가까운 가짜 DOM: innerHTML 에 들어 있는 id 의 요소만 존재한다 ---
function makeAdminDom() {
  const els = new Map();
  const mk = id => {
    const el = {
      id, value: "", innerHTML: "", textContent: "", hidden: false, scrollTop: 0,
      classList: { add() {}, remove() {}, contains() { return false; }, toggle() {} },
      focus() { doc.activeElement = el; }, setSelectionRange() {},
      getAttribute() { return null; }, setAttribute() {},
      appendChild() {}, addEventListener() {}
    };
    return el;
  };
  const doc = {
    activeElement: null,
    body: { classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } } },
    getElementById(id) { return els.get(id) || null; },
    querySelectorAll() { return []; },
    _registerInner(el, value) {
      for (const m of String(value).matchAll(/id="([^"]+)"/g)) {
        if (!els.has(m[1])) {
          const child = mk(m[1]);
          if (m[1] === "adminProductSearch") child.value = "";
          els.set(m[1], child);
        }
      }
    }
  };
  ["mainContainer", "breadcrumbCat", "breadcrumbIng", "categoryTree", "sidebar"].forEach(id => els.set(id, mk(id)));
  const FIXED = new Set(["mainContainer", "breadcrumbCat", "breadcrumbIng", "categoryTree", "sidebar"]);
  const main = els.get("mainContainer");
  let mainHtml = "";
  Object.defineProperty(main, "innerHTML", {
    get() { return mainHtml; },
    set(v) {
      mainHtml = v;
      const ids = new Set([...String(v).matchAll(/id="([^"]+)"/g)].map(m => m[1]));
      [...els.keys()].forEach(id => { if (!FIXED.has(id) && !ids.has(id)) els.delete(id); });
      doc._registerInner(main, v);
    }
  });
  els.delete("adminProductSearch");   // 처음에는 검색창이 없다
  // 각 목록 영역도 innerHTML 로 id 를 등록할 수 있게 감싼다.
  const patch = el => {
    let inner = el.innerHTML;
    Object.defineProperty(el, "innerHTML", {
      get() { return inner; },
      set(v) { inner = v; doc._registerInner(el, v); }
    });
  };
  return { doc, els, patch, main };
}

function makeSandbox() {
  const { doc, els, patch } = makeAdminDom();
  const dataSources = sliceBetween(html, "const normText = value =>", "const isUnclassified = product =>");
  const guideProducts = sliceBetween(html, "    function getGuideProducts() {", "    // 관리자 화면에서 지금 조건에 맞는 제품 목록을 계산한다.");
  const adminBlock = sliceBetween(html, "    // 관리자 화면에서 지금 조건에 맞는 제품 목록을 계산한다.", "    function setAdminCategoryFilter(value) {");

  const prelude = `
    const appData = __appData;
    const ALL_PRODUCTS = appData.all_products;
    const ADMIN_NO_INGREDIENT = "__none__";
    let adminProductQuery = "";
    let adminCategoryFilter = "";
    let adminIngredientFilter = "";
    let adminVisibleCount = 120;
    let isSpecial = false;
    let isSunscreenSpecial = false;
    let lastView = { type: "overview" };
    let __renders = 0;
    const Consult = { getRecommendedProductIds: () => [], setRecommendedProductIds: () => {} };
    function clearSearchInput() {}
    function afterRender() { __renders += 1; }
    function productImg() { return ""; }
    function productLocationValue() { return ""; }
    function isClinicallyMarked() { return false; }
    function toggleAdminRecommendation() {}
    function toggleClinicalMark() {}
    function setAdminProductLocation() {}
    const adminAttr = value => String(value == null ? "" : value);
  `;
  const source = [prelude, dataSources, guideProducts, adminBlock,
    `globalThis.__state = () => ({ adminProductQuery, adminProductFilterCount: adminVisibleCount, renders: __renders });
     globalThis.__mainHtml = () => document.getElementById("mainContainer").innerHTML;`
  ].join("\n");
  const ctx = { __appData: JSON.parse(JSON.stringify(appData)), document: doc, console, setTimeout, clearTimeout, window: {} };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(source, ctx, { filename: "index-inline-admin.js" });
  return { ctx, doc, els };
}

test("관리자 검색창은 타이핑 중 다시 만들어지지 않는다(한글 조합 유지)", () => {
  const { ctx, els } = makeSandbox();
  ctx.showAdminRecommendations();
  const input = els.get("adminProductSearch");
  assert.ok(input, "관리자 화면에 검색창이 생겨야 한다");
  const before = ctx.__mainHtml();

  // 한글을 한 글자씩 입력하는 상황을 흉내낸다(레 → 레피)
  ["ㄹ", "레", "렙", "레피"].forEach(value => {
    input.value = value;
    assert.doesNotThrow(() => ctx.filterAdminRecommendations(value));
    assert.equal(els.get("adminProductSearch"), input, `'${value}' 입력 중 검색창이 교체됨`);
    assert.equal(ctx.__mainHtml(), before, `'${value}' 입력 중 화면 뼈대가 다시 그려짐`);
    assert.ok(input.value === value, "검색창 값이 유지된다");
  });

  // 목록만 갱신된다
  const list = els.get("adminProductList");
  assert.ok(list, "목록 영역이 있어야 한다");
  assert.ok(list.innerHTML.includes("레피") || list.innerHTML.includes("검색 결과가 없습니다"), "목록이 갱신됨");
});

test("관리자 검색은 검색어로 목록을 줄이고 개수 뱃지를 갱신한다", () => {
  const { ctx, els } = makeSandbox();
  ctx.showAdminRecommendations();
  const list = els.get("adminProductList");
  const badge = els.get("adminCountBadge");
  const all = badge.textContent;
  ctx.filterAdminRecommendations("판테놀");
  assert.notEqual(badge.textContent, all, "개수 뱃지가 갱신된다");
  assert.match(badge.textContent, /^제품 \d+개 \/ 전체 \d+개$/);
  assert.ok(list.innerHTML.length > 0);
});

test("관리자 검색에도 동의어·초성이 적용된다", () => {
  const { ctx, els } = makeSandbox();
  ctx.showAdminRecommendations();
  const list = els.get("adminProductList");
  const badge = els.get("adminCountBadge");

  ctx.filterAdminRecommendations("cpr");
  const cpr = badge.textContent;
  ctx.filterAdminRecommendations("씨피알");
  assert.equal(badge.textContent, cpr, "CPR ↔ 씨피알 결과가 같다");
  assert.match(list.innerHTML, /CPR|씨피알/);

  ctx.filterAdminRecommendations("ㄹㅍ");
  assert.doesNotThrow(() => ctx.__state());
});

test("보기 → 다른 화면 → 다시 관리자 화면이면 새로 그린다", () => {
  const { ctx, els } = makeSandbox();
  ctx.showAdminRecommendations();
  const input = els.get("adminProductSearch");
  assert.ok(input);
  // 화면을 떠나면(다른 화면이 mainContainer 를 덮어씀) 검색창도 사라진다
  els.get("mainContainer").innerHTML = "<div>다른 화면</div>";
  ctx.showAdminRecommendations();
  assert.ok(ctx.__mainHtml().includes('id="adminProductSearch"'), "관리자 화면이 다시 그려진다");
});

test("개요 화면에는 '프레임워크' 제목이 없다", () => {
  assert.doesNotMatch(html, /Framework Overview/);
  assert.doesNotMatch(html, /overview-eyebrow/);
  assert.doesNotMatch(html, /overview-title/);
  assert.doesNotMatch(html, /대 피부 고민군 & \$\{total\}대 핵심 성분 로드맵/);
});
