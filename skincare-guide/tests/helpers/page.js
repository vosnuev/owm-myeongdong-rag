// Shared helpers for the skincare-guide tests: read the page's real source,
// pull single functions out of the inline <script>, and run them in a sandbox.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const PUBLIC = path.join(__dirname, "..", "..", "public");
const HTML_PATH = path.join(PUBLIC, "index.html");

function readHtml() {
  return fs.readFileSync(HTML_PATH, "utf8");
}

// The product/category data lives in `const appData = {...};` inside index.html.
function readAppData(html = readHtml()) {
  const marker = "const appData = ";
  const start = html.indexOf(marker) + marker.length;
  const end = html.indexOf("\n    // Derived sections");
  let raw = html.slice(start, end).trim();
  if (raw.endsWith(";")) raw = raw.slice(0, -1);
  return JSON.parse(raw);
}

// Slice source between two markers (end marker exclusive).
function sliceBetween(source, startMarker, endMarker) {
  const start = source.indexOf(startMarker);
  if (start < 0) throw new Error(`start marker not found: ${startMarker}`);
  const end = source.indexOf(endMarker, start);
  if (end < 0) throw new Error(`end marker not found: ${endMarker}`);
  return source.slice(start, end);
}

// Fake DOM: just enough for the search flow and the keyboard guard.
function makeDocument() {
  const els = new Map();
  const make = (id) => {
    const el = {
      id,
      value: "",
      innerHTML: "",
      textContent: "",
      hidden: false,
      _scrollSets: [],
      focus() { doc.activeElement = el; },
      setSelectionRange() {},
      getAttribute() { return null; },
      setAttribute() {},
      classList: { add() {}, remove() {}, contains() { return false; }, toggle() {} }
    };
    Object.defineProperty(el, "scrollTop", {
      get() { return 0; },
      set(v) { el._scrollSets.push(v); }
    });
    return el;
  };
  const doc = {
    activeElement: null,
    _listeners: [],
    body: { classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } } },
    getElementById(id) {
      if (!els.has(id)) els.set(id, make(id));
      return els.get(id);
    },
    querySelectorAll() { return { forEach() {} }; },
    addEventListener(type, fn, capture) { doc._listeners.push({ type, fn, capture }); },
    _el(id) { return doc.getElementById(id); }
  };
  return doc;
}

// Build a sandbox for the search UI + keyboard guard, using the page's own source.
function makeSearchSandbox(appData) {
  const html = readHtml();
  const doc = makeDocument();

  const dataSources = sliceBetween(html, "const normText = value =>", "const isUnclassified = product =>");
  const adminAttr = sliceBetween(html, "const adminAttr = value =>", "\n    function getAdminLocations()");
  const guard = sliceBetween(html, "function isEditableTarget(el) {", "// Shortcuts");
  const inputHandlers = sliceBetween(html, "// 다른 화면으로 이동하면 검색어를 비운다", "function openMobileSearch()");
  const searchBlock = sliceBetween(html, "// ---------- 전체 제품 검색", "// ---------- 기타 · 일반/의약품");

  const prelude = `
    let filteredQuery = "";
    let lastView = { type: "overview" };
    const ALL_PRODUCTS = appData.all_products;
  `;

  const stubs = `
    function productRow(p) { return '<div class="product-row">' + (p && p.name) + '</div>'; }
    function renderSidebar() {}
    function syncSidebarSearchRow() {}
    function refreshBottomBar() {}
    function closeMobileSidebar() {}
    function isDesktop() { return false; }
    function showOverview() { __restoredView = "overview"; }
    function showAllProducts() { __restoredView = "all"; }
    function showSunscreenGuide() { __restoredView = "sun"; }
    function showSpecial() { __restoredView = "special"; }
    function showAdminRecommendations() { __restoredView = "admin"; }
    function showOtherGroup() { __restoredView = "other"; }
    function selectIngredient(name) { __restoredView = "ingredient:" + name; }
  `;

  const source = [
    "const appData = __appData;",
    prelude,
    dataSources,
    adminAttr,
    stubs,
    guard,
    inputHandlers,
    searchBlock,
    // script-scope 상태를 꺼내 볼 수 있게
    `globalThis.__state = function () { return {
       isSearching: isSearching, searchQuery: searchQuery, matched: searchMatched.length,
       filteredQuery: filteredQuery, restoredView: __restoredView };
     };`
  ].join("\n");

  const context = {
    __appData: JSON.parse(JSON.stringify(appData)),
    __restoredView: null,
    document: doc,
    console,
    setTimeout,
    clearTimeout,
    window: {}
  };
  context.globalThis = context;
  vm.createContext(context);
  vm.runInContext(source, context, { filename: "index-inline-search.js" });
  return { ctx: context, doc, html };
}

module.exports = { PUBLIC, HTML_PATH, readHtml, readAppData, sliceBetween, makeDocument, makeSearchSandbox };
