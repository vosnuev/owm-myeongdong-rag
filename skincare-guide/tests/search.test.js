// Run: node --test skincare-guide/tests/*.test.js
// 검색(1,444개 전체) 회귀 테스트.
// 1) 어떤 입력이 들어와도 searchProducts 가 예외를 던지지 않는다.
// 2) 검색어를 지워도 검색 화면에 머문다(첫 화면·이전 화면으로 돌아가지 않는다).
// 3) 글자를 지우는 동안 스크롤 위치를 건드리지 않는다.
// 4) 입력칸 밖에서 누른 백스페이스는 브라우저 기본 동작(뒤로 가기)을 막는다.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readAppData, readHtml, sliceBetween, makeSearchSandbox } = require("./helpers/page");

const appData = readAppData();
const { ctx, doc } = makeSearchSandbox(appData);
const search = q => ctx.searchProducts(q);
const state = () => ctx.__state();
const textOf = p => [p.name, p.brand, p.category, (p.ingredients || []).join(" "),
  (p.concerns || []).join(" "), p.feature, p.sun_type].filter(Boolean).join(" ").toLowerCase().replace(/\s+/g, "");

test("빈 검색어·공백은 결과 없음", () => {
  assert.equal(search("").length, 0);
  assert.equal(search("   ").length, 0);
  assert.equal(search(null).length, 0);
  assert.equal(search(undefined).length, 0);
});

test("한글 제품/성분 검색이 동작한다", () => {
  const hits = search("히알루론산");
  assert.ok(hits.length > 0);
  hits.forEach(p => assert.ok(textOf(p).includes("히알루론산")));
  assert.ok(search("칼슘본딩").length > 0, "띄어쓰기 없는 검색");
  assert.ok(search("칼슘 본딩").length > 0, "띄어쓰기 있는 검색도 같은 결과");
});

test("영어·대소문자·앞뒤 공백을 무시한다", () => {
  assert.deepEqual([...search("  PDRN  ").map(p => p.id)], [...search("pdrn").map(p => p.id)]);
  assert.ok(search("spf").length > 0);
});

test("없는 단어·초성·기호·이모지·긴 문자열에도 예외가 없다", () => {
  const weird = ["없는제품zzz", "ㅎ", "ㅁㄴㅇ", "'", '"', "`", "\\", "<script>", "😀",
    "::", "()", "0", "-", "한".repeat(300), "  히  알  ", "\n", "%", "?"];
  weird.forEach(q => assert.doesNotThrow(() => search(q), q));
  assert.equal(search("없는제품zzz").length, 0);
});

test("모든 제품은 자기 이름으로 찾을 수 있다", () => {
  const sample = appData.all_products.filter((_, i) => i % 137 === 0);
  sample.forEach(p => assert.ok(search(p.name).some(hit => hit.id === p.id), p.name));
});

test("검색 결과는 점수 순으로 정렬된다(이름 일치가 먼저)", () => {
  const hits = search("판테놀");
  assert.ok(hits.length > 1);
  const first = hits[0];
  assert.ok(first.name.toLowerCase().replace(/\s+/g, "").includes("판테놀"));
});

test("검색어를 지워도 검색 화면에 머문다(이전 화면으로 돌아가지 않는다)", () => {
  ctx.__restoredView = null;
  ctx.runSearch("히알루론산");
  assert.equal(state().isSearching, true);
  assert.match(doc.getElementById("mainContainer").innerHTML, /전체 제품 검색/);
  assert.match(doc.getElementById("searchResultsList").innerHTML, /히알루론산/);

  ctx.runSearch("");
  assert.equal(state().restoredView, null, "검색어를 지웠다고 다른 화면으로 이동하면 안 된다");
  assert.equal(state().isSearching, true, "검색 화면을 유지한다");
  assert.match(doc.getElementById("mainContainer").innerHTML, /전체 제품 검색/);
  assert.match(doc.getElementById("searchResultsList").innerHTML, /입력하면 전체 제품에서/);
});

test("글자를 지우는 동안 스크롤을 맨 위로 되돌리지 않는다", () => {
  ctx.runSearch("세럼");
  const main = doc.getElementById("mainContainer");
  const setsAfterFirst = main._scrollSets.length;
  ctx.runSearch("세럼".slice(0, 1));
  ctx.runSearch("세");
  assert.equal(main._scrollSets.length, setsAfterFirst, "입력 중에는 scrollTop 을 건드리지 않는다");
});

test("입력 중인 칸의 값은 덮어쓰지 않는다", () => {
  ctx.runSearch("크림");
  const mainInput = doc.getElementById("mainSearchInput");
  mainInput.value = "크림 ";
  doc.activeElement = mainInput;
  ctx.runSearch("크림");
  assert.equal(mainInput.value, "크림 ", "커서가 있는 칸은 그대로 둔다");
  // 다른 쪽(사이드바)은 값이 맞춰진다
  assert.equal(doc.getElementById("searchInput").value, "크림");
});

test("검색 화면에서의 '이전 화면'은 명시적으로 눌렀을 때만 이동한다", () => {
  ctx.runSearch("선크림");
  ctx.backFromSearch();
  assert.equal(state().restoredView, "overview");
  assert.equal(state().isSearching, false);
});

test("검색어 지우기는 화면을 유지한 채 입력만 비운다", () => {
  ctx.__restoredView = null;
  ctx.runSearch("앰플");
  ctx.clearSearchChars();
  assert.equal(state().isSearching, true);
  assert.equal(doc.getElementById("searchInput").value, "");
  assert.equal(doc.getElementById("mainSearchInput").value, "");
  assert.equal(state().restoredView, null);
});

// ---- 백스페이스 뒤로 가기 차단 ----
test("입력칸 밖에서 누른 백스페이스는 기본 동작을 막는다", () => {
  const handler = doc._listeners.find(l => l.type === "keydown" && l.capture === true);
  assert.ok(handler, "캡처 단계 keydown 핸들러가 등록되어 있어야 한다");
  let prevented = 0;
  const event = target => ({ key: "Backspace", target, preventDefault() { prevented += 1; }, stopPropagation() {} });

  handler.fn(event({ tagName: "DIV" }));
  assert.equal(prevented, 1, "본문에서 누른 백스페이스로 뒤로 가면 안 된다");

  handler.fn(event({ tagName: "INPUT" }));
  assert.equal(prevented, 1, "입력칸 안에서는 글자만 지운다");
  handler.fn(event({ tagName: "TEXTAREA" }));
  assert.equal(prevented, 1);
  handler.fn(event({ tagName: "DIV", isContentEditable: true }));
  assert.equal(prevented, 1);

  handler.fn({ key: "a", target: { tagName: "DIV" }, preventDefault() { prevented += 1; }, stopPropagation() {} });
  assert.equal(prevented, 1, "다른 키는 건드리지 않는다");
});

test("isEditableTarget 은 편집 가능한 요소만 true", () => {
  const fn = ctx.isEditableTarget;
  assert.equal(fn({ tagName: "INPUT" }), true);
  assert.equal(fn({ tagName: "textarea" }), true);
  assert.equal(fn({ tagName: "SELECT" }), true);
  assert.equal(fn({ tagName: "DIV", isContentEditable: true }), true);
  assert.equal(fn({ tagName: "DIV", getAttribute: () => "true" }), true);
  assert.equal(fn({ tagName: "DIV" }), false);
  assert.equal(fn({ tagName: "DIV", getAttribute: () => "false" }), false);
  assert.equal(fn(null), false);
});

// ---- 소스 수준 회귀(화면 조작부) ----
test("검색 입력 처리에서 결과 없이 화면을 바꾸는 restoreView 호출이 없다", () => {
  const html = readHtml();
  const schedule = sliceBetween(html, "function scheduleSearch(value) {", "function handleSearch(val) {");
  const handle = sliceBetween(html, "function handleSearch(val) {", "function handleMainSearch(val) {");
  const main = sliceBetween(html, "function handleMainSearch(val) {", "// 검색어를 비우고 검색 화면 그대로 둔다");
  [schedule, handle, main].forEach(body => assert.doesNotMatch(body, /restoreView\(/));
  assert.match(schedule, /if \(!q\) \{ runSearch\(""\); return; \}/);
  const runSearchBody = sliceBetween(html, "function runSearch(query) {", "function showMoreSearch()");
  assert.doesNotMatch(runSearchBody, /restoreView\(/);
  assert.match(runSearchBody, /검색 중 문제가 생겼어요/);
  assert.doesNotMatch(runSearchBody, /afterRender\(\)/, "검색 갱신은 afterRender 로 화면 전체를 초기화하지 않는다");
  // 스크롤 초기화는 첫 결과 화면에서만
  assert.match(runSearchBody, /if \(first\) document\.getElementById\("mainContainer"\)\.scrollTop = 0;/);
});
