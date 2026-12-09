// 손님 맞춤 상담(고민상담) 기록을 노션 DB에 페이지로 저장하는 Vercel Serverless Function.
//
// 필요한 환경 변수 (Vercel > Settings > Environment Variables):
//   NOTION_TOKEN          노션 내부 통합(Internal Integration) 시크릿 토큰
//   NOTION_CONSULT_DB_ID  고민상담 DB의 database id (통합에 DB를 Connections로 공유해야 함)
// 둘 중 하나라도 없으면 501 { ok: false, code: "not_configured" }를 돌려주고,
// 웹앱은 같은 기록을 localStorage에 남긴다.
//
// 노션 DB 속성은 다음 이름을 기대한다 (없는 속성은 건너뛰고 warnings에 남긴다):
//   상담일시 · 국적 · 피부타입 · 피부고민 · 구매제품 · 구매성분 · 특이사항

"use strict";

const NOTION_VERSION = "2022-06-28";
const NOTION_API = "https://api.notion.com/v1";
const PROPS = {
  date: "상담일시",
  nationality: "국적",
  skinType: "피부타입",
  concerns: "피부고민",
  boughtProducts: "구매제품",
  boughtIngredients: "구매성분",
  notes: "특이사항",
};

function text(value) {
  return String(value == null ? "" : value).slice(0, 1900);
}

// rich_text/title 은 2000자 제한이 있어 1900자 단위로 나눠 담는다.
function richText(value) {
  const raw = String(value == null ? "" : value);
  if (!raw) return [];
  const parts = [];
  for (let i = 0; i < raw.length && parts.length < 20; i += 1900) {
    parts.push({ type: "text", text: { content: raw.slice(i, i + 1900) } });
  }
  return parts;
}

function productLines(products) {
  return (products || [])
    .map(p => {
      if (typeof p === "string") return p;
      const brand = p && p.brand ? `${p.brand} ` : "";
      const name = (p && p.name) || "";
      const category = p && p.category ? ` (${p.category})` : "";
      return `${brand}${name}${category}`.trim();
    })
    .filter(Boolean);
}

function listText(items) {
  return (items || []).filter(Boolean).join(", ");
}

// ISO 문자열을 매장 시간(Asia/Seoul) 기준 'YYYY-MM-DD HH:MM'으로.
function dateLabel(iso) {
  const d = new Date(iso);
  if (isNaN(d.getTime())) return String(iso || "");
  const parts = new Intl.DateTimeFormat("ko-KR", {
    timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hour12: false,
  }).formatToParts(d).reduce((acc, p) => (acc[p.type] = p.value, acc), {});
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}`;
}

// 값 하나를 노션 속성 JSON으로. schema에 없는 이름은 null을 돌려준다.
function buildProperty(name, schema, value) {
  if (!schema) return null;
  const type = schema.type;
  switch (type) {
    case "title":
      return { title: richText(value) };
    case "rich_text":
      return { rich_text: richText(value) };
    case "select": {
      const v = text(value);
      if (!v) return null;
      return { select: { name: v.slice(0, 100) } };
    }
    case "multi_select":
      return { multi_select: (Array.isArray(value) ? value : String(value || "").split(",")).map(v => String(v).trim()).filter(Boolean).slice(0, 100).map(name => ({ name: name.slice(0, 100) })) };
    case "date": {
      if (!value) return null;
      return { date: { start: value } };
    }
    case "number": {
      const n = Number(value);
      return Number.isFinite(n) ? { number: n } : null;
    }
    case "checkbox":
      return { checkbox: Boolean(value) };
    case "url":
      return value ? { url: String(value) } : null;
    default:
      // people, relation, formula, rollup 등은 직접 쓸 수 없다.
      return null;
  }
}

function readBody(req) {
  let body = req.body;
  if (typeof body === "string") {
    try { body = JSON.parse(body); } catch (e) { body = null; }
  }
  return body && typeof body === "object" ? body : null;
}

async function notion(path, token, init) {
  const res = await fetch(`${NOTION_API}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      "Notion-Version": NOTION_VERSION,
      "Content-Type": "application/json",
      ...(init && init.headers),
    },
  });
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  return { ok: res.ok, status: res.status, data };
}

module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");

  if (req.method === "OPTIONS") {
    res.setHeader("Allow", "POST, OPTIONS");
    res.status(204).end();
    return;
  }
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST, OPTIONS");
    res.status(405).json({ ok: false, code: "method_not_allowed", message: "POST만 지원합니다." });
    return;
  }

  const token = process.env.NOTION_TOKEN;
  const databaseId = process.env.NOTION_CONSULT_DB_ID;
  if (!token || !databaseId) {
    res.status(501).json({
      ok: false,
      code: "not_configured",
      message: "NOTION_TOKEN / NOTION_CONSULT_DB_ID가 설정되지 않아 노션에 저장하지 못했습니다.",
    });
    return;
  }

  const body = readBody(req);
  if (!body) {
    res.status(400).json({ ok: false, code: "invalid_body", message: "JSON 본문이 필요합니다." });
    return;
  }

  const payload = {
    date: body.date || new Date().toISOString(),
    nationality: body.nationality || "",
    skinType: body.skinType || "",
    concerns: listText(Array.isArray(body.concerns) ? body.concerns : [body.concerns]),
    boughtProducts: productLines(body.boughtProducts),
    boughtIngredients: listText(Array.isArray(body.boughtIngredients) ? body.boughtIngredients : [body.boughtIngredients]),
    notes: body.notes || "",
  };

  // 1) DB 스키마를 읽어 제목(title) 속성 이름과 각 속성 타입을 확인한다.
  const meta = await notion(`/databases/${encodeURIComponent(databaseId)}`, token, { method: "GET" });
  if (!meta.ok) {
    res.status(502).json({
      ok: false,
      code: "notion_database_unavailable",
      message: "노션 DB를 읽지 못했습니다. NOTION_CONSULT_DB_ID와 DB 공유(Connections)를 확인해 주세요.",
      notion: meta.data,
    });
    return;
  }

  const schema = (meta.data && meta.data.properties) || {};
  const titleName = Object.keys(schema).find(key => schema[key] && schema[key].type === "title");
  const properties = {};
  const warnings = [];

  const setProp = (key, value) => {
    const name = PROPS[key];
    const prop = buildProperty(name, schema[name], value);
    if (prop) properties[name] = prop;
    else warnings.push(`${name} 속성을 ${schema[name] ? "이 타입으로는" : "DB에서 찾지 못해"} 건너뛰었습니다`);
  };

  // 상담일시: DB의 제목 속성이 '상담일시'가 아니면 그 제목 속성에 날짜 문자열을 넣는다.
  const label = dateLabel(payload.date);
  if (titleName && titleName !== PROPS.date) {
    properties[titleName] = { title: richText(label) };
    warnings.push(`제목 속성 '${titleName}'에 상담일시를 넣었습니다`);
  } else if (!schema[PROPS.date] && titleName) {
    properties[titleName] = { title: richText(label) };
  }

  const dateSchema = schema[PROPS.date];
  if (dateSchema && dateSchema.type === "title") {
    properties[PROPS.date] = { title: richText(label) };
  } else {
    setProp("date", payload.date);
  }
  setProp("nationality", payload.nationality);
  setProp("skinType", payload.skinType);
  setProp("concerns", payload.concerns);
  setProp("boughtProducts", payload.boughtProducts.join("\n"));
  setProp("boughtIngredients", payload.boughtIngredients);
  setProp("notes", payload.notes);

  if (!Object.keys(properties).length) {
    res.status(502).json({
      ok: false,
      code: "no_matching_properties",
      message: "노션 DB에서 상담 기록 속성을 찾지 못했습니다.",
      expected: PROPS,
      found: Object.keys(schema),
    });
    return;
  }

  // 2) 페이지 생성.
  const pageBody = {
    parent: { database_id: databaseId },
    properties,
  };
  // 사람이 읽기 좋은 본문도 함께 남긴다.
  pageBody.children = [
    { object: "block", type: "heading_3", heading_3: { rich_text: richText("구매 제품") } },
    ...(payload.boughtProducts.length
      ? payload.boughtProducts.map(line => ({
          object: "block", type: "bulleted_list_item",
          bulleted_list_item: { rich_text: richText(line) },
        }))
      : [{ object: "block", type: "paragraph", paragraph: { rich_text: richText("없음") } }]),
    { object: "block", type: "heading_3", heading_3: { rich_text: richText("메모") } },
    { object: "block", type: "paragraph", paragraph: { rich_text: richText(payload.notes || "없음") } },
  ];

  const created = await notion("/pages", token, { method: "POST", body: JSON.stringify(pageBody) });
  if (!created.ok) {
    res.status(502).json({
      ok: false,
      code: "notion_create_failed",
      message: "노션 페이지를 만들지 못했습니다.",
      warnings,
      notion: created.data,
    });
    return;
  }

  res.status(200).json({
    ok: true,
    id: created.data && created.data.id,
    url: created.data && created.data.url,
    warnings,
  });
};
