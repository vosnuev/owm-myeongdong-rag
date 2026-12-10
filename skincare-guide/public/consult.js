// 손님 맞춤 상담 (Customer consultation guide)
// Flow: skin type (or skip) -> pick concerns (multi) -> personalised guide report.
// buildGuide() is pure and tested in tests/consult.test.js; the UI part runs only in the browser.
(function (root) {
  "use strict";

  // 8 concerns = the site's 8 categories (건조 · 진정 · 미백 · 글로우 · 주름 · 각질/트러블 · 모공 · 자외선).
  // `tags` are the product concern tags that count as a match.
  const CONCERNS = [
    { id: "dry", cat: "cat1", ko: "건조·장벽", en: "Dryness & Barrier", icon: "💧",
      tags: ["속건조·보습", "장벽 강화", "유수분 밸런스"] },
    { id: "calm", cat: "cat2", ko: "붉은기·진정", en: "Redness & Calming", icon: "🌿",
      tags: ["민감·진정", "시술 후 회복", "흉터"] },
    { id: "tone", cat: "cat3", ko: "미백·잡티", en: "Brightening & Spots", icon: "✨",
      tags: ["기미·잡티", "색소침착"] },
    { id: "glow", cat: "cat4", ko: "글로우·광채", en: "Glow & Radiance", icon: "🌟",
      tags: ["미백·톤업", "광채", "글로우"] },
    { id: "wrinkle", cat: "cat5", ko: "주름·탄력", en: "Wrinkles & Firming", icon: "🌀",
      tags: ["탄력·주름", "눈가 케어"] },
    { id: "trouble", cat: "cat6", ko: "각질·트러블", en: "Flaking & Breakouts", icon: "🩹",
      tags: ["여드름·트러블"] },
    { id: "pore", cat: "cat7", ko: "모공·피지", en: "Pores & Sebum", icon: "🔍",
      tags: ["모공·피지"] },
    { id: "sun", cat: "cat8", ko: "자외선 차단", en: "Sun Protection", icon: "☀️",
      tags: ["자외선 차단"], onlyIngredients: ["무기자차"] },
  ];

  const HARSH = ["AHA·BHA·PHA", "레티놀·레티날", "비타민C", "히드로퀴논"];
  const SKIN_TYPES = {
    dry: { ko: "건성", en: "Dry", desc: ["세안 후 당기고 각질이 잘 생겨요", "Feels tight, flakes easily"],
      boost: ["세라마이드", "스쿠알란", "히알루론산", "판테놀", "엑토인"], caution: [], sun: "무기자차" },
    oily: { ko: "지성", en: "Oily", desc: ["번들거리고 모공이 잘 보여요", "Shiny, visible pores"],
      boost: ["징크", "나이아신아마이드", "AHA·BHA·PHA", "마이크로바이옴·발효", "병풀·시카(TECA)"], caution: [], sun: "유기자차" },
    combination: { ko: "복합성", en: "Combination", desc: ["T존은 번들, 볼은 건조해요", "Oily T-zone, dry cheeks"],
      boost: ["나이아신아마이드", "히알루론산", "판테놀", "마이크로바이옴·발효"], caution: [], sun: null },
    sensitive: { ko: "민감성", en: "Sensitive", desc: ["쉽게 붉어지고 따가워요", "Turns red and stings easily"],
      boost: ["판테놀", "병풀·시카(TECA)", "세라마이드", "엑토인", "마이크로바이옴·발효", "아데노신", "나이아신아마이드"],
      caution: HARSH, sun: "무기자차" },
  };
  const CAUTION_TEXT = ["민감 피부는 주 2~3회, 소량부터 시작하세요", "Sensitive skin: start small, 2–3 times a week"];

  const ROUTINE = [
    { step: "클렌저", en: "Cleanser" },
    { step: "토너·미스트", en: "Toner" },
    { step: "세럼·앰플", en: "Serum" },
    { step: "크림·로션", en: "Cream" },
    { step: "선케어", en: "Sunscreen (AM)" },
  ];
  const TOP_PICK_CATEGORIES = ["토너·미스트", "앰플", "세럼", "크림", "로션", "선케어", "클렌저", "의약품"];
  const NOT_SKINCARE = ["이너뷰티", "의약품"];
  const RECOMMENDATION_STORAGE_KEY = "owm-admin-recommended-product-ids";

  function getRecommendedProductIds() {
    if (typeof localStorage === "undefined") return [];
    try {
      const value = JSON.parse(localStorage.getItem(RECOMMENDATION_STORAGE_KEY) || "[]");
      return Array.isArray(value) ? value : [];
    } catch (e) {
      return [];
    }
  }

  function setRecommendedProductIds(ids) {
    const normalized = [...new Set((ids || []).filter(Boolean))];
    if (typeof localStorage !== "undefined") localStorage.setItem(RECOMMENDATION_STORAGE_KEY, JSON.stringify(normalized));
    return normalized;
  }

  const concernById = id => CONCERNS.find(c => c.id === id);
  const hitsConcern = (p, c) => (p.concerns || []).some(t => c.tags.includes(t));
  function productForm(p) {
    const text = `${p.name || ""} ${p.category || ""}`;
    if (p.category === "세럼·앰플") return /앰플/.test(text) ? "앰플" : "세럼";
    if (p.category === "크림·로션") return /로션|밀크/.test(text) ? "로션" : "크림";
    return p.category;
  }

  // 구매 체크한 제품들에서 핵심 성분을 중복 없이 뽑는다 (구매 순서 유지).
  function boughtIngredients(products) {
    const names = [];
    (products || []).filter(Boolean).forEach(p => (p.ingredients || []).forEach(name => {
      if (name && !names.includes(name)) names.push(name);
    }));
    return names;
  }

  // 고민상담 DB(노션)로 보내는 기록 한 건. 순수 함수라 테스트에서 그대로 쓴다.
  function buildConsultPayload({ skinTypeId = null, concernIds = [], products = [], nationality = "", notes = "", date } = {}) {
    const st = SKIN_TYPES[skinTypeId];
    const concernLabels = (concernIds || []).map(id => (concernById(id) || {}).ko).filter(Boolean);
    const bought = (products || []).filter(Boolean);
    return {
      date: date || new Date().toISOString(),
      nationality: String(nationality || "").trim(),
      skinType: st ? st.ko : "",
      concerns: concernLabels,
      boughtProducts: bought.map(p => ({ id: p.id, name: p.name || "", brand: p.brand || "", category: p.category || "" })),
      boughtIngredients: boughtIngredients(bought),
      notes: String(notes || "").trim(),
    };
  }

  // 가이드 상단 '상담 기록 바로가기' 버튼 문구. 구매 체크가 있으면 개수도 함께 보여 준다.
  function recordJumpLabel(count) {
    const n = Number(count) || 0;
    return n > 0 ? `손님 상담 기록 바로가기 (${n}개) ↓` : "손님 상담 기록 바로가기 ↓";
  }

  function buildGuide(appData, skinTypeId, concernIds, options = {}) {
    const type = SKIN_TYPES[skinTypeId] ? skinTypeId : null;
    const st = type ? SKIN_TYPES[type] : { boost: [], caution: [], sun: null };
    const recommendedIds = new Set(options.recommendedIds || []);
    const concerns = [];
    (concernIds || []).forEach(id => {
      const c = concernById(id);
      if (c && !concerns.includes(c)) concerns.push(c);
    });

    // All products, deduped by id (ingredient pages + sunscreen list)
    const all = new Map();
    Object.values(appData.ingredients).forEach(i => (i.products || []).forEach(p => all.has(p.id) || all.set(p.id, p)));
    (appData.sun_products || []).forEach(p => all.has(p.id) || all.set(p.id, p));
    const products = [...all.values()];

    function productScore(p, focus) {
      let s = 0;
      concerns.forEach(c => { if (hitsConcern(p, c)) s += 3; });          // covers several picked concerns
      const ings = p.ingredients || [];
      focus.forEach(n => { if (ings.includes(n)) s += 2; });               // has this section's key ingredients
      st.boost.forEach(n => { if (ings.includes(n)) s += 1; });            // fits the skin type
      st.caution.forEach(n => { if (ings.includes(n)) s -= 3; });          // harsh for sensitive skin
      if (st.sun && p.sun_type === st.sun) s += 2;
      if (p.image) s += 0.5;
      if (NOT_SKINCARE.includes(p.category)) s -= 4;
      return s;
    }
    const rank = (list, focus) => list
      .map((p, i) => ({ p, i, s: productScore(p, focus), recommended: recommendedIds.has(p.id) }))
      .sort((a, b) => {
        const scoreGap = b.s - a.s;
        // Admin preference is a tie-breaker only, so product relevance always wins.
        if (Math.abs(scoreGap) <= 1 && a.recommended !== b.recommended) return b.recommended - a.recommended;
        return scoreGap || a.i - b.i;
      })
      .map(x => x.p);

    const used = new Set();
    const sections = concerns.map(c => {
      const cat = appData.categories.find(k => k.id === c.cat);
      const names = (cat ? cat.ingredients : []).filter(n => !c.onlyIngredients || c.onlyIngredients.includes(n));
      const ingredients = names
        .map((name, i) => ({ name, i, s: (st.boost.includes(name) ? 2 : 0) - (st.caution.includes(name) ? 3 : 0) }))
        .sort((a, b) => b.s - a.s || a.i - b.i)
        .slice(0, 3)
        .map(({ name }) => {
          const d = appData.ingredients[name] || {};
          return { name, en: d.en || "", easy: d.easy || null,
            caution: st.caution.includes(name) ? CAUTION_TEXT : null };
        });
      const focus = ingredients.map(i => i.name);
      const ranked = rank(products.filter(p => hitsConcern(p, c)), focus);
      const fresh = ranked.filter(p => !used.has(p.id));
      const picks = (fresh.length >= 4 ? fresh : fresh.concat(ranked.filter(p => used.has(p.id)))).slice(0, 4);
      picks.forEach(p => used.add(p.id));
      return { concern: c, ingredients, products: picks };
    });

    const covered = p => concerns.filter(c => hitsConcern(p, c));
    const topPickPool = p => p.category !== "이너뷰티" && (!concerns.length || covered(p).length > 0);
    const topPicks = (concerns.length || type)
      ? TOP_PICK_CATEGORIES.map(category => rank(products.filter(p => productForm(p) === category && topPickPool(p)), [])[0]).filter(Boolean)
      : [];

    const routine = (concerns.length || type) ? ROUTINE.map(r => {
      let pool = products.filter(p => p.category === r.step);
      if (concerns.length && r.step !== "선케어") pool = pool.filter(p => covered(p).length > 0);
      const best = rank(pool, [])[0];
      return best ? { step: r.step, en: r.en, product: best } : null;
    }).filter(Boolean) : [];

    return { skinType: type, concerns, sections, topPicks, routine, coveredBy: covered };
  }

  const api = { buildGuide, CONCERNS, SKIN_TYPES, ROUTINE, TOP_PICK_CATEGORIES, productForm, boughtIngredients, buildConsultPayload, recordJumpLabel, getRecommendedProductIds, setRecommendedProductIds, RECOMMENDATION_STORAGE_KEY };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }
  root.Consult = api;

  // ------------------------------------------------------------------ UI (browser)
  const state = { skin: null, concerns: [], bought: new Set(), nationality: "", notes: "" };
  const NATIONS = ["한국", "일본", "중국", "미국", "대만", "태국", "동남아", "유럽"];
  const LOG_STORAGE_KEY = "owm-consult-logs-v1";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const mount = (html, step) => {
    isSpecial = true; isSunscreenSpecial = false; activeKey = "consult";
    document.querySelectorAll("#sidebar button").forEach(b => b.classList.remove("active-nav"));
    const nav = document.getElementById("nav-consult"); if (nav) nav.classList.add("active-nav");
    document.getElementById("breadcrumbCat").textContent = "CUSTOMER GUIDE";
    document.getElementById("breadcrumbIng").textContent = "손님 맞춤 상담";
    document.getElementById("mainContainer").innerHTML = `<div class="max-w-5xl mx-auto">${html}</div>`;
    if (step) window.__consultBar = { step, count: state.concerns.length, canGuide: !!(state.concerns.length || state.skin) };
    afterRender();
  };
  const stepper = n => `
    <div class="flex items-center gap-2 text-[13px] font-bold mb-6">
      ${["Skin type 피부 타입", "Concerns 고민", "Your guide 가이드"].map((t, i) => `
        <span class="${i + 1 === n ? "text-[#314634]" : "text-[#A3ADA5]"}">${i + 1}. ${t}</span>
        ${i < 2 ? '<span class="text-[#D5CEBE]">—</span>' : ""}`).join("")}
    </div>`;
  const btn = (label, onclick, primary, disabled) => `
    <button onclick="${onclick}" ${disabled ? "disabled" : ""}
      class="px-5 py-3 rounded-xl text-[15px] font-bold transition ${primary
        ? "bg-[#4E6B52] text-white hover:bg-[#314634] disabled:opacity-40 disabled:cursor-not-allowed"
        : "bg-[#F4F0E8] border border-[#E8E4DB] text-[#4E6B52] hover:bg-[#EAE5DC]"}">${label}</button>`;

  function showSkin() {
    mount(`${stepper(1)}
      <h2 class="text-2xl md:text-3xl font-extrabold tracking-tight">What's your skin type?</h2>
      <p class="text-[15px] text-[#525B54] mt-1">피부 타입을 골라 주세요 · 모르면 건너뛰어도 돼요</p>
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 mt-6">
        ${Object.entries(SKIN_TYPES).map(([id, t]) => `
          <button onclick="Consult.pickSkin('${id}')"
            class="text-left p-5 rounded-2xl border-2 transition ${state.skin === id ? "border-[#4E6B52] bg-[#EEF3EE]" : "border-[#E8E4DB] bg-white hover:border-[#A3ADA5]"}">
            <div class="text-xl font-extrabold">${t.en}</div>
            <div class="text-[15px] font-bold text-[#4E6B52]">${t.ko}</div>
            <div class="text-[13px] text-[#525B54] mt-2 leading-snug">${t.desc[1]}<br>${t.desc[0]}</div>
          </button>`).join("")}
      </div>
      <div class="mt-6 hidden lg:block">${btn("Skip 건너뛰기 →", "Consult.pickSkin(null)")}</div>`, 1);
  }

  function showConcerns() {
    const n = state.concerns.length;
    mount(`${stepper(2)}
      <h2 class="text-2xl md:text-3xl font-extrabold tracking-tight">What would you like to improve?</h2>
      <p class="text-[15px] text-[#525B54] mt-1">고민을 모두 골라 주세요 (여러 개 선택 가능)</p>
      <div class="grid grid-cols-2 lg:grid-cols-3 gap-3 mt-6">
        ${CONCERNS.map(c => {
          const on = state.concerns.includes(c.id);
          return `
          <button onclick="Consult.toggle('${c.id}')" aria-pressed="${on}"
            class="relative text-left p-5 rounded-2xl border-2 transition ${on ? "border-[#4E6B52] bg-[#EEF3EE]" : "border-[#E8E4DB] bg-white hover:border-[#A3ADA5]"}">
            <span class="absolute top-4 right-4 w-6 h-6 rounded-full border-2 flex items-center justify-center text-[13px] font-bold ${on ? "bg-[#4E6B52] border-[#4E6B52] text-white" : "border-[#D5CEBE] text-transparent"}">✓</span>
            <div class="text-2xl">${c.icon}</div>
            <div class="text-lg font-extrabold mt-1">${c.en}</div>
            <div class="text-[15px] font-bold text-[#4E6B52]">${c.ko}</div>
          </button>`;
        }).join("")}
      </div>
      <div class="mt-6 hidden lg:flex flex-wrap gap-2">
        ${btn("← Back 이전", "Consult.start()")}
        ${state.skin ? btn("Skip concerns 고민 건너뛰기 →", "Consult.showGuide()") : ""}
        ${btn(`See my guide 가이드 보기${n ? ` (${n})` : ""} →`, "Consult.showGuide()", true, !n)}
      </div>`, 2);
  }

  function ingredientCard(i) {
    const e = i.easy;
    return `
      <button onclick="selectIngredient('${esc(i.name)}')" class="text-left p-4 rounded-xl bg-white border border-[#E8E4DB] hover:border-[#4E6B52] transition">
        <div class="text-[16px] font-extrabold">${esc(i.name)}</div>
        <div class="text-[12.5px] text-[#737D76]">${esc(i.en)}</div>
        ${e && e.effect ? `<div class="text-[14px] font-bold text-[#314634] mt-2">${esc(e.effect[0])}</div>
          <div class="text-[13px] text-[#525B54]">${esc(e.effect[1])}</div>` : ""}
        ${i.caution ? `<div class="mt-2 text-[12.5px] font-bold text-[#9A3434]">⚠ ${esc(i.caution[1])}<br>${esc(i.caution[0])}</div>` : ""}
      </button>`;
  }

  function showGuide() {
    if (!state.concerns.length && !state.skin) return showConcerns();
    productIndex = buildProductIndex();
    const g = buildGuide(appData, state.skin, state.concerns, { recommendedIds: getRecommendedProductIds() });
    const st = g.skinType ? SKIN_TYPES[g.skinType] : null;
    const chip = t => `<span class="px-3 py-1.5 rounded-full bg-white border border-[#D5E0D5] text-[14px] font-bold text-[#314634]">${t}</span>`;
    const today = new Date().toLocaleDateString("ko-KR");
    mount(`${stepper(3)}
      <div class="rounded-2xl bg-[#EEF3EE] border border-[#D5E0D5] p-6 md:p-8">
        <div class="text-[13px] font-bold tracking-widest uppercase text-[#4E6B52]">Your personal skincare guide · ${today}</div>
        <h2 class="text-2xl md:text-4xl font-extrabold tracking-tight mt-1">맞춤 스킨케어 가이드</h2>
        <div class="flex flex-wrap gap-2 mt-4">
          ${chip(st ? `${st.en} · ${st.ko}` : "Skin type skipped · 타입 미선택")}
          ${g.concerns.map(c => chip(`${c.icon} ${c.en} · ${c.ko}`)).join("")}
        </div>
        <p class="text-[13px] text-[#4E6B52] font-bold mt-3">손님이 산 제품은 <b>구매</b> 버튼으로 체크해 두세요 — 맨 아래 상담 기록에 모입니다.</p>
        ${jumpButtonHTML()}
      </div>

      ${g.topPicks.length ? `
      <section class="mt-10">
        <div class="text-[13px] font-bold tracking-wider uppercase text-[#4E6B52]">Best match for you</div>
        <h3 class="text-xl font-extrabold">가장 잘 맞는 제품</h3>
        <div class="divide-y divide-[#EFEBE2]">
          ${g.topPicks.map(p => consultRow(p, `
              <div class="-mt-2 pb-3 pl-32 flex flex-wrap gap-1.5">
                ${g.coveredBy(p).map(c => `<span class="text-[12.5px] px-2 py-0.5 rounded bg-[#EEF3EE] text-[#314634] font-bold">${c.icon} ${c.en}</span>`).join("")}
              </div>`)).join("")}
        </div>
      </section>` : ""}

      ${g.sections.map((s, n) => `
      <section class="mt-12 pt-8 border-t-2 border-[#E8E4DB]">
        <div class="text-[13px] font-bold tracking-wider uppercase text-[#4E6B52]">${String(n + 1).padStart(2, "0")} · ${s.concern.en}</div>
        <h3 class="text-xl md:text-2xl font-extrabold">${s.concern.icon} ${s.concern.ko}</h3>
        <div class="mt-4 text-[14px] font-bold text-[#525B54]">Key ingredients 핵심 성분</div>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mt-2">${s.ingredients.map(ingredientCard).join("")}</div>
        <div class="mt-6 text-[14px] font-bold text-[#525B54]">Recommended products 추천 제품</div>
        <div class="divide-y divide-[#EFEBE2]">${s.products.map(p => consultRow(p)).join("") || '<p class="py-6 text-[#737D76]">추천 제품 없음</p>'}</div>
      </section>`).join("")}

      ${g.routine.length ? `
      <section class="mt-12 pt-8 border-t-2 border-[#E8E4DB]">
        <div class="text-[13px] font-bold tracking-wider uppercase text-[#4E6B52]">Your daily routine</div>
        <h3 class="text-xl md:text-2xl font-extrabold">바르는 순서</h3>
        <ol class="mt-4 space-y-3">
          ${g.routine.map((r, i) => `
            <li class="flex items-center gap-3 p-3 rounded-xl bg-white border border-[#E8E4DB]">
              <span class="w-9 h-9 shrink-0 rounded-full bg-[#4E6B52] text-white font-extrabold flex items-center justify-center">${i + 1}</span>
              <span class="w-14 h-14 shrink-0 rounded-md overflow-hidden bg-[#F1EDE5]">${productImg(r.product)}</span>
              <span class="min-w-0 flex-grow">
                <span class="block text-[13px] font-bold text-[#4E6B52]">${r.en} · ${r.step}</span>
                <span class="block text-[15px] font-bold truncate">${esc(r.product.name)}</span>
              </span>
              ${buyButton(r.product, "mini")}
            </li>`).join("")}
        </ol>
      </section>` : ""}

      ${recordSectionHTML()}

      <div class="mt-10 mb-4 flex flex-wrap gap-2">
        ${btn("← 고민 수정 Edit", "Consult.editConcerns()")}
        ${btn("↺ 새 손님 New customer", "Consult.reset()", true)}
      </div>`, 3);
    renderRecent();
  }

  // ---------------- 구매 체크 · 손님 상담 기록 (고민상담 DB) ----------------
  let productIndex = new Map();
  function buildProductIndex() {
    const map = new Map();
    Object.values(appData.ingredients || {}).forEach(meta => (meta.products || []).forEach(p => map.set(p.id, p)));
    (appData.sun_products || []).forEach(p => map.set(p.id, p));
    (appData.all_products || []).forEach(p => map.set(p.id, p));
    return map;
  }
  const nationClass = on => `px-3 py-2 rounded-lg border text-[14px] font-bold transition ${on ? "bg-[#4E6B52] border-[#4E6B52] text-white" : "bg-white border-[#E8E4DB] text-[#525B54] hover:border-[#4E6B52]"}`;
  const buyRowClass = on => `buy-toggle shrink-0 w-12 h-12 mt-4 self-start rounded-xl border-2 flex flex-col items-center justify-center gap-0.5 transition ${on ? "bg-[#4E6B52] border-[#4E6B52] text-white" : "bg-white border-[#D5CEBE] text-[#A3ADA5] hover:border-[#4E6B52]"}`;
  const buyRowInner = on => `<span class="text-[16px] font-extrabold leading-none">${on ? "✓" : "+"}</span><span class="text-[10px] font-bold leading-none">구매</span>`;
  const buyMiniClass = on => `buy-toggle shrink-0 w-9 h-9 rounded-lg border-2 flex items-center justify-center text-[15px] font-extrabold transition ${on ? "bg-[#4E6B52] border-[#4E6B52] text-white" : "bg-white border-[#D5CEBE] text-[#A3ADA5] hover:border-[#4E6B52]"}`;
  const buyMiniInner = on => (on ? "✓" : "+");

  // 같은 제품이 여러 섹션에 나와도 ID로 체크 상태가 같이 바뀐다.
  function buyButton(p, variant) {
    const on = state.bought.has(p.id);
    const mini = variant === "mini";
    return `<button type="button" data-buy-id="${esc(p.id)}" data-buy-variant="${mini ? "mini" : "row"}"
      aria-pressed="${on}" aria-label="${esc(p.name)} 구매 체크"
      onclick="event.stopPropagation(); Consult.toggleBought('${esc(p.id)}')"
      class="${mini ? buyMiniClass(on) : buyRowClass(on)}">${mini ? buyMiniInner(on) : buyRowInner(on)}</button>`;
  }

  function consultRow(p, extra = "") {
    return `<div class="flex items-start gap-2">
      ${buyButton(p)}
      <div class="min-w-0 flex-grow">${productRow(p)}${extra}</div>
    </div>`;
  }

  function buySummaryHTML() {
    const list = [...state.bought].map(id => productIndex.get(id)).filter(Boolean);
    if (!list.length) return `<p class="text-[13.5px] text-[#737D76]">아직 체크한 제품이 없어요. 위 추천 제품의 <b>구매</b> 버튼을 눌러 주세요.</p>`;
    const ings = boughtIngredients(list);
    return `<div class="flex flex-col gap-1.5">${list.map(p => `<div class="text-[14px] font-bold text-[#1E2420]">• ${esc(p.name)}${p.brand ? ` <span class="text-[12px] font-medium text-[#737D76]">${esc(p.brand)}</span>` : ""}</div>`).join("")}</div>
      <div class="mt-3 text-[12px] font-bold text-[#4E6B52]">핵심 성분 ${ings.length}개</div>
      <div class="mt-1 flex flex-wrap gap-1.5">${ings.map(n => `<span class="px-2 py-1 rounded-md bg-white border border-[#D5E0D5] text-[12.5px] font-bold text-[#314634]">${esc(n)}</span>`).join("")}</div>`;
  }

  // 가이드 맨 위에서 상담 기록 섹션으로 내려가는 버튼 (구매 체크 개수를 함께 보여 준다)
  function jumpButtonHTML() {
    return `<button type="button" id="consultJumpBtn" onclick="Consult.jumpToRecord()" aria-controls="consultRecord"
      class="mt-4 w-full sm:w-auto inline-flex items-center justify-center px-4 py-2.5 rounded-xl bg-white border border-[#D5E0D5] text-[14px] font-bold text-[#314634] hover:bg-[#F7FAF7] hover:border-[#4E6B52] active:scale-[0.99] transition">
      <span id="consultJumpLabel">${esc(recordJumpLabel(state.bought.size))}</span>
    </button>`;
  }

  function renderBuySummary() {
    const box = document.getElementById("consultBuySummary");
    if (box) box.innerHTML = buySummaryHTML();
    const count = document.getElementById("consultBuyCount");
    if (count) count.textContent = String(state.bought.size);
    const jumpLabel = document.getElementById("consultJumpLabel");
    if (jumpLabel) jumpLabel.textContent = recordJumpLabel(state.bought.size);
  }

  function recordSectionHTML() {
    return `
      <section id="consultRecord" class="mt-12 pt-8 border-t-2 border-[#E8E4DB]">
        <div class="text-[13px] font-bold tracking-wider uppercase text-[#4E6B52]">Customer record</div>
        <h3 class="text-xl md:text-2xl font-extrabold">손님 상담 기록</h3>
        <p class="text-[14px] text-[#525B54] mt-1">구매한 제품을 체크하고 국적·특이사항을 적은 뒤 저장하면 노션 고민상담 DB에 기록됩니다.</p>

        <div class="mt-5">
          <div class="text-[14px] font-bold">국적 · Nationality</div>
          <div class="flex flex-wrap gap-2 mt-2">
            ${NATIONS.map(n => `<button type="button" data-nation="${esc(n)}" onclick="Consult.setNationality('${esc(n)}')" class="${nationClass(state.nationality === n)}">${esc(n)}</button>`).join("")}
          </div>
          <input id="consultNationality" value="${esc(state.nationality)}" oninput="Consult.setNationality(this.value)"
            placeholder="직접 입력 (예: 베트남, 홍콩, 프랑스)"
            class="mt-2 w-full bg-white border border-[#E8E4DB] rounded-lg px-3 py-2.5 text-[16px] focus:outline-none focus:border-[#4E6B52]">
        </div>

        <div class="mt-5">
          <div class="text-[14px] font-bold">특이사항 · Notes</div>
          <textarea id="consultNotes" rows="3" oninput="Consult.setNotes(this.value)" placeholder="예: 임신 중이라 레티놀 제외 / 향료에 예민 / 시술 후 2주"
            class="mt-2 w-full bg-white border border-[#E8E4DB] rounded-lg px-3 py-2.5 text-[16px] leading-relaxed focus:outline-none focus:border-[#4E6B52]">${esc(state.notes)}</textarea>
        </div>

        <div class="mt-5 rounded-xl border border-[#D5E0D5] bg-[#F7FAF7] p-4">
          <div class="text-[14px] font-bold">구매 제품 <span id="consultBuyCount">${state.bought.size}</span>개 · 핵심 성분</div>
          <div id="consultBuySummary" class="mt-2">${buySummaryHTML()}</div>
        </div>

        <div class="mt-4 flex flex-wrap items-center gap-2">
          <button type="button" onclick="Consult.saveLog()" class="px-5 py-3 rounded-xl bg-[#4E6B52] text-white text-[15px] font-bold hover:bg-[#314634]">고민상담 DB에 저장</button>
          <span id="consultSaveStatus" class="text-[13px] font-bold text-[#525B54]"></span>
        </div>

        <div class="mt-7">
          <div class="flex items-center justify-between gap-2">
            <div class="text-[14px] font-bold">최근 기록 <span class="text-[12px] font-medium text-[#737D76]">이 기기에 저장</span></div>
            <button type="button" onclick="Consult.exportCsv()" class="px-3 py-1.5 rounded-lg bg-[#F4F0E8] border border-[#E8E4DB] text-[12.5px] font-bold text-[#4E6B52]">CSV 내보내기</button>
          </div>
          <div id="consultRecentList" class="mt-2 divide-y divide-[#EFEBE2]"></div>
        </div>
      </section>`;
  }

  // ---------------- 이 기기 기록 (서버 노션 연동 전에도 남는다) ----------------
  function loadLogs() {
    try {
      const value = JSON.parse(localStorage.getItem(LOG_STORAGE_KEY) || "[]");
      return Array.isArray(value) ? value : [];
    } catch (e) { return []; }
  }
  function saveLogs(list) {
    try { localStorage.setItem(LOG_STORAGE_KEY, JSON.stringify(list.slice(0, 200))); } catch (e) {}
  }
  function addLog(record) {
    const list = loadLogs();
    list.unshift(record);
    saveLogs(list);
    return list;
  }
  function formatWhen(iso) {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    return d.toLocaleString("ko-KR", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
  }
  function renderRecent() {
    const box = document.getElementById("consultRecentList");
    if (!box) return;
    const list = loadLogs();
    if (!list.length) {
      box.innerHTML = `<p class="py-3 text-[13px] text-[#737D76]">저장된 기록이 아직 없어요.</p>`;
      return;
    }
    box.innerHTML = list.slice(0, 5).map(r => `
      <div class="py-2.5">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[13.5px] font-bold">${esc(r.nationality || "국적 미입력")} · ${esc((r.concerns || []).join(", ") || r.skinType || "고민 미선택")}</span>
          <span class="text-[12px] text-[#737D76] shrink-0">${esc(formatWhen(r.date))}${r.saved === "notion" ? " · 노션" : ""}</span>
        </div>
        <div class="text-[12.5px] text-[#525B54]">${esc((r.boughtProducts || []).map(p => p.name).join(" / ") || "구매 제품 없음")}</div>
      </div>`).join("");
  }

  async function saveLog() {
    const status = document.getElementById("consultSaveStatus");
    const setStatus = (text, tone) => {
      if (!status) return;
      status.textContent = text;
      status.className = `text-[13px] font-bold ${tone === "error" ? "text-[#9A3434]" : tone === "ok" ? "text-[#2F6B3A]" : "text-[#525B54]"}`;
    };
    const bought = [...state.bought].map(id => productIndex.get(id)).filter(Boolean);
    const payload = buildConsultPayload({ skinTypeId: state.skin, concernIds: state.concerns, products: bought, nationality: state.nationality, notes: state.notes });
    const record = { ...payload, savedAt: new Date().toISOString(), saved: "local" };
    setStatus("저장 중…");
    try {
      const res = await fetch("/api/consult-log", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      let data = null;
      try { data = await res.json(); } catch (e) {}
      if (res.ok && data && data.ok) {
        record.saved = "notion";
        record.pageUrl = data.url || data.pageUrl || "";
      } else if (res.status !== 501) {
        record.serverError = (data && (data.code || data.message)) || `HTTP ${res.status}`;
      }
    } catch (e) {
      record.serverError = String((e && e.message) || e);
    }
    addLog(record);
    renderRecent();
    if (record.saved === "notion") setStatus("노션 고민상담 DB에 저장했어요 ✓", "ok");
    else if (record.serverError) setStatus(`기기에 저장했어요 · 노션 전송 실패(${record.serverError})`, "error");
    else setStatus("기기에 저장했어요 · 노션 연동 설정 전", "");
  }

  function exportCsv() {
    const list = loadLogs();
    if (!list.length) return;
    const cell = v => `"${String(v == null ? "" : v).replace(/"/g, '""')}"`;
    const head = ["상담일시", "국적", "피부타입", "피부고민", "구매제품", "구매성분", "특이사항"];
    const rows = list.map(r => [
      r.date, r.nationality, r.skinType, (r.concerns || []).join(" / "),
      (r.boughtProducts || []).map(p => `${p.brand || ""} ${p.name || ""}`.trim()).join(" / "),
      (r.boughtIngredients || []).join(" / "), r.notes
    ].map(cell).join(","));
    const csv = "\ufeff" + [head.map(cell).join(","), ...rows].join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    const now = new Date();
    const stamp = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    a.download = `owm-consult-${stamp}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  Object.assign(api, {
    start: showSkin,
    pickSkin(id) { state.skin = id; showConcerns(); },
    toggle(id) {
      const i = state.concerns.indexOf(id);
      i < 0 ? state.concerns.push(id) : state.concerns.splice(i, 1);
      showConcerns();
    },
    showGuide,
    editConcerns: showConcerns,
    reset() { state.skin = null; state.concerns = []; state.bought = new Set(); state.nationality = ""; state.notes = ""; showSkin(); },
    toggleBought(id) {
      if (state.bought.has(id)) state.bought.delete(id); else state.bought.add(id);
      const on = state.bought.has(id);
      const attr = String(id).replace(/"/g, '\\"');
      document.querySelectorAll(`[data-buy-id="${attr}"]`).forEach(el => {
        const mini = el.getAttribute("data-buy-variant") === "mini";
        el.setAttribute("aria-pressed", String(on));
        el.className = mini ? buyMiniClass(on) : buyRowClass(on);
        el.innerHTML = mini ? buyMiniInner(on) : buyRowInner(on);
      });
      renderBuySummary();
    },
    // 가이드 맨 위 버튼 → 맨 아래 '손님 상담 기록'으로 부드럽게 이동
    jumpToRecord() {
      const el = document.getElementById("consultRecord");
      if (!el) return;
      el.scrollIntoView({ behavior: "smooth", block: "start" });
      el.classList.remove("consult-jump-flash");
      void el.offsetWidth;
      el.classList.add("consult-jump-flash");
      setTimeout(() => el.classList.remove("consult-jump-flash"), 1300);
    },
    setNationality(value) {
      state.nationality = String(value || "");
      const input = document.getElementById("consultNationality");
      if (input && input.value !== state.nationality) input.value = state.nationality;
      document.querySelectorAll("[data-nation]").forEach(b => {
        const on = b.getAttribute("data-nation") === state.nationality;
        b.className = nationClass(on);
        b.setAttribute("aria-pressed", String(on));
      });
    },
    setNotes(value) { state.notes = String(value || ""); },
    saveLog,
    exportCsv,
    loadLogs,
    LOG_STORAGE_KEY
  });
})(typeof window !== "undefined" ? window : globalThis);
