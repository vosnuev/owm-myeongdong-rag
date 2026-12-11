// Run: node --test skincare-guide/tests/*.test.js
// 성분 상세 영어 줄 · 상세 모달 문구(잘림/빈 설명/짝) · 햄버거 드로어 검색 회귀 테스트
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { readHtml, readAppData, PUBLIC, makeSearchSandbox } = require("./helpers/page");

const html = readHtml();
const appData = readAppData();
const details = JSON.parse(fs.readFileSync(path.join(PUBLIC, "product-details.json"), "utf8"));

// ---------------------------------------------------------------- 성분 상세 영어
test("30개 성분 상세 모두 추천 고객·효과·작용 원리 영어 줄을 갖는다", () => {
  const names = Object.keys(appData.ingredients);
  assert.ok(names.length >= 30, `성분 ${names.length}개`);
  names.forEach(name => {
    const lines = appData.ingredients[name].easy && appData.ingredients[name].easy.en_lines;
    assert.ok(lines, `${name} en_lines 없음`);
    ["target", "effect", "mechanism"].forEach(key => {
      assert.ok(lines[key] && lines[key].trim().length > 8, `${name}.${key} 비어 있음`);
    });
    // 추천 고객은 문장이 아니라 짧은 구
    assert.ok(lines.target.length <= 60, `${name} target 너무 김: ${lines.target}`);
    assert.ok(!/^(Great if|Recommended|People who)/.test(lines.target), `${name} target 문장형: ${lines.target}`);
    // 효과·작용 원리는 완결된 문장
    assert.match(lines.effect, /\.$/, `${name} effect 문장 아님: ${lines.effect}`);
    assert.match(lines.mechanism, /\.$/, `${name} mechanism 문장 아님: ${lines.mechanism}`);
  });
});

test("성분 상세 화면은 영어 줄(en_lines)을 추천 고객·효과·작용 원리 아래에 그린다", () => {
  assert.match(html, /easy\.en_lines && easy\.en_lines\.target/);
  assert.match(html, /easy\.en_lines && easy\.en_lines\.effect/);
  assert.match(html, /easy\.en_lines && easy\.en_lines\.mechanism/);
  assert.match(html, /const enLine = text =>/);
});

test("성분 상세 추천 고객은 '이런 고객에게 추천해요 —' 문장이 아니라 짧은 구다", () => {
  assert.ok(!html.includes("이런 고객에게 추천해요 —"));
  const names = Object.keys(appData.ingredients);
  names.forEach(name => {
    const t = appData.ingredients[name].easy.bullets.target[0];
    assert.ok(!/추천해요|입니다|습니다/.test(t), `${name} target 문장형: ${t}`);
  });
});

// ---------------------------------------------------------------- 상세 모달 문구
test("상세 모달 효과는 글자 수로 자르지 않는다 (slice 트렁케이션 제거)", () => {
  const start = html.indexOf("    function shortEffect(ko) {");
  const end = html.indexOf("    function guestWho(en) {");
  const body = html.slice(start, end);
  assert.ok(!/slice\(0, ?(?:26|30|42)\)/.test(body), "글자 수 자르기(slice)가 남아 있음");
  assert.ok(!/\.\.\.|…/.test(body), "말줄임표를 붙이지 않는다");

  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext(html.slice(html.indexOf("    // 어려운 전문 용어를 매장에서 바로 쓸 수 있는 쉬운 말로 바꾼다."),
    html.indexOf("    // 표기 함량의 ppm 을 %로 환산한다")) + "\n" + body +
    "\nglobalThis.shortEffect = shortEffect; globalThis.shortEffectEn = shortEffectEn;", ctx);

  const ko = ctx.shortEffect("리투오 ECM — 콜라겐·엘라스틴 ECM으로 진피 구조를 채워 탄력과 피부결을 함께 관리해요.");
  assert.ok(ko.includes("탄력과 피부결을 함께 관리"), `뒷부분이 잘림: ${ko}`);
  assert.ok(!ko.includes("…"), ko);

  const en = ctx.shortEffectEn("Re2O ECM — Replenishes collagen and elastin ECM for firmness and smoother texture.");
  assert.ok(en.includes("smoother texture"), `영어 뒷부분이 잘림: ${en}`);
  assert.ok(!/\bfor f$/.test(en), en);
});

test("상세 모달 추천 대상 영어는 2인칭 짧은 구로 바뀐다", () => {
  const start = html.indexOf("    function guestWho(en) {");
  const end = html.indexOf("    function pdList(items, cls) {");
  const ctx = {};
  vm.createContext(ctx);
  vm.runInContext(html.slice(start, end) + "\nglobalThis.guestWho = guestWho;", ctx);

  assert.equal(ctx.guestWho("Recommended for customers concerned with pores, fine lines and texture at once."),
    "Great if you're concerned about pores, fine lines and texture at once");
  assert.equal(ctx.guestWho("Recommended for customers whose dryness and laxity last long after procedures."),
    "Great if your dryness and laxity last long after procedures");
  assert.equal(ctx.guestWho("People whose red breakouts keep coming back"),
    "Great if your red breakouts keep coming back");
});

test("product-details의 효과·추천 대상은 한·영 줄 수가 같고, 빈 설명·잘린 문구가 없다", () => {
  const ids = Object.keys(details);
  assert.ok(ids.length > 1000, `제품 ${ids.length}개`);

  const forbidden = /(박스|용기|포장|튜브|파우치|라벨|표기)에?\s*(?:표기|표시)된\s*(?:성분|함량|PDRN)/i;
  const bad = [];
  ids.forEach(id => {
    const d = details[id];
    ["fx", "who", "pair"].forEach(key => {
      assert.equal(d[key].ko.length, d[key].en.length, `${id} ${key} 한·영 개수 불일치`);
    });
    d.fx.ko.forEach(line => { if (forbidden.test(line)) bad.push(`${id} fx.ko: ${line}`); });
    d.fx.en.forEach(line => {
      if (/…/.test(line)) bad.push(`${id} fx.en 말줄임: ${line}`);
      if (/\b[a-z]$/.test(line.replace(/[.)]$/, ""))) bad.push(`${id} fx.en 잘린 끝: ${line}`);
    });
    d.who.ko.forEach(line => {
      if (/추천해요|추천드려요|고객에게/.test(line)) bad.push(`${id} who.ko 문장: ${line}`);
      assert.ok(line.length <= 60, `${id} who.ko 너무 김: ${line}`);
    });
    d.who.en.forEach(line => {
      if (/^(Recommended|People who|Customers who)/i.test(line)) bad.push(`${id} who.en 문장: ${line}`);
      assert.ok(line.length <= 90, `${id} who.en 너무 김: ${line}`);
    });
  });
  assert.deepEqual(bad.slice(0, 5), []);
});

test("피더린 SOS 세럼은 달팽이 점액·구아이아줄렌까지 한·영으로 설명한다", () => {
  const id = "414a1444-1ada-8173-84aa-c6b5ca77816f";
  const d = details[id];
  assert.equal(d.fx.ko.length, 3);
  assert.equal(d.fx.en.length, 3);
  assert.ok(d.fx.ko.some(s => s.includes("Snail Mucin") && /보습/.test(s)), d.fx.ko.join(" | "));
  assert.ok(d.fx.ko.some(s => s.includes("Guaiazulene") && /진정/.test(s)), d.fx.ko.join(" | "));
  assert.ok(d.fx.en.some(s => /Snail Mucin — .*hydration/i.test(s)), d.fx.en.join(" | "));
  assert.ok(d.fx.en.some(s => /Guaiazulene — .*calming/i.test(s)), d.fx.en.join(" | "));
});

test("리투오 ECM 상세는 잘리지 않은 완전한 효과 문구를 보여준다", () => {
  const id = "42aa1444-1ada-818f-8145-fb7d39f6916c";
  const d = details[id];
  assert.ok(d.fx.en[0].includes("smoother texture."), d.fx.en[0]);
  assert.ok(d.fx.ko[0].includes("함께 관리"), d.fx.ko[0]);
  assert.ok(!d.who.en[0].startsWith("Recommended"), d.who.en[0]);
});

// ---------------------------------------------------------------- 햄버거 드로어 검색
test("사이드바 검색창은 Enter로 결과 보기(드로어 닫기)를 실행한다", () => {
  assert.match(html, /id="searchInput"[^>]*onkeydown="if\(event\.key==='Enter'\)\{event\.preventDefault\(\);revealSearchResults\(\);\}"/);
  const reveal = html.slice(html.indexOf("function revealSearchResults()"), html.indexOf("function backFromSearch()"));
  assert.match(reveal, /runSearch\(q\)/);
  assert.match(reveal, /closeMobileSidebar\(\)/);
});

test("드로어 검색창 아래에 결과 보기 버튼이 있고 입력한 검색어/건수를 보여준다", () => {
  assert.match(html, /id="sidebarSearchRow"/);
  assert.match(html, /id="sidebarSearchLabel"/);
  assert.match(html, /function syncSidebarSearchRow\(\)/);
  assert.match(html, /label\.textContent = `‘\$\{filteredQuery\}’ 결과 보기/);
  const handle = html.slice(html.indexOf("function handleSearch(val)"), html.indexOf("function handleMainSearch(val)"));
  assert.match(handle, /syncSidebarSearchRow\(\)/);
});

test("사이드바에서 입력해도 상단 검색창·검색 결과가 같은 검색어를 쓴다", () => {
  const { ctx, doc } = makeSearchSandbox(appData);
  ctx.handleSearch("판테놀");
  assert.equal(doc._el("topSearchInput").value, "판테놀");
  ctx.runSearch("판테놀");
  assert.equal(doc._el("topSearchInput").value, "판테놀");
  assert.equal(doc._el("mainSearchInput").value, "판테놀");
});

test("브랜드+제품명처럼 여러 단어로 찾아도 중간 말이 끼어 있어 찾힌다", () => {
  const { ctx } = makeSearchSandbox(appData);
  assert.ok(ctx.searchProducts("피더린 SOS 더마 수딩 세럼").length >= 1);
  assert.ok(ctx.searchProducts("피더린 하이드로부스터").length >= 1);
  assert.equal(ctx.searchProducts("없는제품zzz").length, 0);
});
