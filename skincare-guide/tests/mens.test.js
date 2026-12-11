// Run: node --test skincare-guide/tests/*.test.js
// 맨즈(Men's) 섹션: 실제 입점 제품만 골랐는지, 끈적이지 않는 제형 기준을 지켰는지,
// 사이드바·이전 화면 복귀에 빠짐없이 연결됐는지 확인한다.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { PUBLIC, readHtml, readAppData } = require("./helpers/page");

const html = readHtml();
const appData = readAppData(html);

// menData 는 appData 밖의 JS 객체 리터럴이라 그대로 평가해서 읽는다 (데이터 갱신 스크립트와 분리).
function readMenData(source = html) {
  const start = source.indexOf("const menData = ") + "const menData = ".length;
  const end = source.indexOf("\n    const MEN_GROUPS", start);
  assert.ok(start > "const menData = ".length - 1 && end > start, "menData 블록을 찾을 수 없음");
  const raw = source.slice(start, end).trim().replace(/;$/, "");
  return vm.runInNewContext(`(${raw})`);
}

const men = readMenData();
const byId = new Map(appData.all_products.map(product => [product.id, product]));
const menIds = men.groups.flatMap(group => group.ids);
const menProducts = menIds.map(id => byId.get(id)).filter(Boolean);

// 그룹별로 화면에서 약속한 기준 (그룹 설명과 같은 규칙)
const GROUP_RULES = {
  onestep: p => p.category === "크림·로션" || /로션|플루이드|올인원|젤/.test(`${p.feature || ""}${p.name}`),
  watergel: p => /젤|쿨링|진정|수분|미스트|토너/.test(`${p.feature || ""}${p.name}`),
  pore: p => (p.concerns || []).includes("모공·피지") || /피지|모공|각질|징크|AHA|나이아신/.test(`${p.feature || ""}${p.name}`),
  sun: p => p.category === "선케어",
  shave: p => (p.concerns || []).includes("민감·진정") || p.category === "클렌저" || /면도|세안|클렌|애프터/.test(`${p.feature || ""}${p.name}`),
  scalp: p => ["두피·헤어", "의약품"].includes(p.category),
};

test("맨즈 섹션은 6개 그룹 · 15~35종의 실제 제품으로 구성된다", () => {
  assert.equal(men.groups.length, 6);
  assert.equal(new Set(men.groups.map(g => g.id)).size, 6);
  assert.ok(menProducts.length >= 15 && menProducts.length <= 35, `제품 수 ${menProducts.length}`);
  assert.equal(new Set(menIds).size, menIds.length, "같은 제품이 두 그룹에 중복 등록됨");
  men.groups.forEach(group => {
    assert.ok(group.ko && group.en && group.desc, group.id);
    assert.ok(group.ids.length > 0, group.id);
  });
  assert.match(men.criteria, /끈적임/);
});

test("맨즈 제품은 모두 노션 제품 DB에 실존한다 (허위 제품 없음)", () => {
  assert.equal(menProducts.length, menIds.length, "DB에 없는 제품 id가 섞여 있음");
  menProducts.forEach(product => {
    assert.ok(product.name && product.brand, product.id);
    assert.ok((product.feature || "").trim(), `${product.name}: 특징 설명 없음`);
    if (product.image) assert.match(product.image, /^\/img\/.+\.webp$/, `${product.name}: 사진 경로`);
  });
  // 사진은 있어도 노션에 원본이 없는 1종(바하르)까지만 비어 있을 수 있다
  const noImage = menProducts.filter(product => !product.image);
  assert.ok(noImage.length <= 1, `사진 없는 제품: ${noImage.map(p => p.name).join(", ")}`);
});

test("끈적이거나 남성 데일리와 맞지 않는 제품은 뺐다", () => {
  const excludedCategories = ["메이크업", "립", "이너뷰티", "마스크·패치·패드", "아이크림"];
  const heavy = /리치|고영양|페이스 오일|클렌징 오일|시어버터|밤 타입|멀티밤|페이스트|색조|메이크업/;
  menProducts.forEach(product => {
    assert.ok(!excludedCategories.includes(product.category), `${product.name}: ${product.category}`);
    assert.doesNotMatch(`${product.feature || ""} ${product.name}`, heavy, `${product.name}: 무거운 제형`);
  });
  // 사진 파일이 실제로 있는지 (노션 원본이 없는 1종까지만 허용)
  const missingImage = menProducts.filter(product =>
    product.image && !fs.existsSync(path.join(PUBLIC, product.image.replace(/^\//, ""))));
  assert.ok(missingImage.length <= 1, `사진 없는 제품: ${missingImage.map(p => p.name).join(", ")}`);
});

test("각 그룹 제품은 그 그룹의 선정 기준에 맞는다", () => {
  men.groups.forEach(group => {
    const rule = GROUP_RULES[group.id];
    assert.ok(rule, `규칙 없는 그룹: ${group.id}`);
    group.ids.map(id => byId.get(id)).filter(Boolean).forEach(product => {
      assert.ok(rule(product), `${group.id}: ${product.name}`);
    });
  });
});

test("남성 전용·면도 후·두피 제품이 대표로 들어 있다", () => {
  const groupOf = name => men.groups.find(g => g.ids.some(id => (byId.get(id) || {}).name === name));
  assert.equal((groupOf("[라뮤즈] 옴므 데일리 퍼펙트 올인원 플루이드") || {}).id, "onestep");
  assert.equal((groupOf("[미프(MIP)] 리페어 앤 리프팅 애프터 쉐이브") || {}).id, "shave");
  assert.equal((groupOf("[동아제약] 카필러스 폼에어로솔") || {}).id, "scalp");
  // 남성 전용 플루이드가 끈적이지 않는 올인원으로 맨 앞에 온다
  assert.equal(men.groups[0].ids[0], "414a1444-1ada-816d-a506-ccbf63b8eaaf");
});

test("사이드바 · 본문 · 이전 화면 복귀에 맨즈 섹션이 연결된다", () => {
  assert.match(html, /id="nav-mens"/);
  assert.match(html, /onclick="showMensSection\(\)"/);
  assert.match(html, /id="navMensCount"/);
  assert.match(html, /function showMensSection\(\)/);
  assert.match(html, /function renderMensList\(\)/);
  assert.match(html, /function setMensGroup\(id\)/);
  assert.match(html, /data-mens-group="\$\{group\.id\}"/);
  assert.match(html, /breadcrumbCat'\)\.textContent = "MEN'S CARE"/);
  assert.match(html, /view\.type === "mens"/);
  // 제품 행은 기존 productRow 를 그대로 써서 상세 모달·성분 태그·진열 위치가 유지된다
  assert.match(html, /products\.map\(product => productRow\(product\)\)\.join\(""\)/);
  // 상담 화면으로 이어지는 동선
  assert.match(html, /onclick="Consult\.start\(\)"/);
});
