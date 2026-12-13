// Terrayne AI. Every answer is written only from Terrayne's own data (planning feed, Class MA odds, Momentum Index),
// and every claim about a scheme cites its council reference. Needs the ANTHROPIC_API_KEY function secret.
//
// POST { mode: "verdict",   postcode, radius, session? }          -> { text }            full Postcode Report access
// POST { mode: "translate", lang, texts: string[], postcode, session? } -> { texts }      full Postcode Report access
// POST { mode: "appraisal", postcode, radius, session? }          -> { appraisal }       Team, or a bought Planning Appraisal
// POST { mode: "ask", question }                                  -> { answer, rows, total }   Team only
//
// Access: the sample postcode (CR0 1LF) is open to all; otherwise a signed-in paid plan (Authorization header) or a paid
// Stripe Checkout session for this postcode (report.html passes ?session=). Answers are cached in ai_cache
// (supabase/2026-12-ai.sql); Ask is limited per user per day via ai_usage. Both tables are optional: without them it still works.
import { admin, cors, currentUser, json, SITE, stripe } from "../_shared/common.ts";

const KEY = Deno.env.get("ANTHROPIC_API_KEY");
const MODEL = Deno.env.get("AI_MODEL") ?? "claude-sonnet-5-5";
const FAST = Deno.env.get("AI_MODEL_FAST") ?? "claude-haiku-5-5";
const SAMPLE = "CR0 1LF";
const ASK_PER_DAY = Number(Deno.env.get("AI_ASK_PER_DAY") ?? 40);
// Chosen for London's overseas buyers and the agents who sell to them: Hong Kong, Singapore, mainland China, the Gulf,
// India and Pakistan, Malaysia and Indonesia, Thailand, Turkey, Europe, Russia and the CIS, Japan, Korea and Latin America.
// Keep in step with LANGS in assets/i18n.js.
const LANGS: Record<string, string> = {
  "zh-Hans": "Simplified Chinese", "zh-Hant": "Traditional Chinese (Hong Kong usage)", ar: "Arabic (Modern Standard, as used in the Gulf)",
  hi: "Hindi", ur: "Urdu", ms: "Malay (Bahasa Melayu)", id: "Indonesian", th: "Thai", tr: "Turkish", fr: "French", it: "Italian",
  es: "Spanish", pt: "Portuguese", de: "German", ru: "Russian", ja: "Japanese", ko: "Korean",
};
const SITE_PER_IP = Number(Deno.env.get("AI_SITE_PER_IP") ?? 4000);    // new strings one visitor can have translated per day
const SITE_PER_DAY = Number(Deno.env.get("AI_SITE_PER_DAY") ?? 30000); // new strings across all visitors per day
const KIND: Record<string, string> = { ma: "office-to-home (Class MA)", major: "major scheme", res: "new homes", com: "commercial space" };

const RULES = `You are Terrayne's analyst. Terrayne is London property intelligence: planning applications from the GLA Planning London Datahub plus the Terrayne Momentum Index (planning, station use, population and resale-price signals, 0-100), mapped planning designations (planning.data.gov.uk, GLA), the borough's official planning statistics (MHCLG), Planning Inspectorate appeals, Terrayne Timeline delivery times and the Terrayne London Delivery and Construction Activity Indexes.
Rules:
- Use ONLY the facts provided. Never invent schemes, numbers, policies, prices or heights. If something is not in the facts, say it is not in Terrayne's data.
- When you mention a scheme, cite its council reference in square brackets, e.g. [24/01234/FUL].
- British English, plain words, short sentences. No hype. Write "office-to-home (Class MA)", never "office-to-resi".
- This is information, not planning, legal or investment advice: never tell anyone to buy, sell or apply.`;

/* ---------- data, read from the public site ---------- */
const memo: Record<string, unknown> = {};
async function site<T>(path: string, ttl = 3600): Promise<T | null> {
  const hit = memo[path] as { t: number; v: T } | undefined;
  if (hit && Date.now() - hit.t < ttl * 1000) return hit.v;
  try {
    const r = await fetch(`${SITE}/${path}`);
    if (!r.ok) return null;
    const v = await r.json() as T;
    memo[path] = { t: Date.now(), v };
    return v;
  } catch (_) { return null; }
}
/* Full map scores are paid data, kept in private storage (scripts/private_data.py); the public tiles.json has bands only.
   Falls back to the public file while that private copy doesn't exist yet. */
async function fullTiles(): Promise<any> {
  const hit = memo["tiles:full"] as { t: number; v: any } | undefined;
  if (hit && Date.now() - hit.t < 600 * 1000) return hit.v;
  try {
    const { data } = await admin.storage.from("private-data").download("tiles/london-tiles.json");
    if (data) { const v = JSON.parse(await data.text()); memo["tiles:full"] = { t: Date.now(), v }; return v; }
  } catch (_) { /* bucket not set up yet */ }
  return await site<any>("data/tiles.json");
}
type Row = [number, number, number, number, string, string, string, string, string, string, string];
const km = (a: number, b: number, c: number, d: number) => Math.hypot((d - b) * 111.32 * Math.cos((a + c) / 2 * Math.PI / 180), (c - a) * 110.57);
const tileOf = (lat: number, lon: number) => { const n = 8192; return [Math.floor((lon + 180) / 360 * n), Math.floor((1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * n)]; };
// Same rule as NOISE in assets/report-core.js (and scripts/publish.py), so AI counts match the report's own boxes.
const NOISE = /pursuant to|details of condition|discharge of|\bs106\b|section 106|section 73|variation of condition|deed of|certificate of lawful|lawful development|advertisement|illuminated|signage|fascia|shopfront|cladding|solar panel|\btrees?\b|telecom|street hub|pre-application|ductwork|\bplant\b|air.?condition|extract(ion)? (duct|system|flue)|\bflues?\b|aerials?|antenna|lighting scheme|temporary use|seasonal|market stalls|balustrade/i;
const noise = (r: Row) => (r[2] || 0) <= 0 && NOISE.test(r[10] || "");
const normPC = (pc: unknown) => String(pc ?? "").toUpperCase().replace(/\s+/g, " ").trim();
const boroughKey = (s: string) => s.toLowerCase().replace(/ and /g, " & ").replace(/^city of /, "").trim();

async function geo(pc: string) {
  const r = await fetch("https://api.postcodes.io/postcodes/" + encodeURIComponent(pc));
  if (!r.ok) return null;
  const d = (await r.json()).result;
  return { lat: d.latitude as number, lon: d.longitude as number, postcode: d.postcode as string, ward: d.admin_ward as string, district: d.admin_district as string };
}
async function rowsNear(lat: number, lon: number, R: number) {
  const dLat = R / 110.57, dLon = R / (111.32 * Math.cos(lat * Math.PI / 180));
  const a = tileOf(lat + dLat, lon - dLon), b = tileOf(lat - dLat, lon + dLon);
  const jobs: Promise<Row[] | null>[] = [];
  for (let x = a[0]; x <= b[0]; x++) for (let y = a[1]; y <= b[1]; y++) jobs.push(site<Row[]>(`data/pts/${x}_${y}.json`, 21600).then((r) => r ?? site<Row[]>(`data/pts/${x}_${y}.json`, 21600)));
  return (await Promise.all(jobs)).flatMap((r) => r ?? []).map((r) => ({ r, d: km(lat, lon, r[0], r[1]) })).filter((o) => o.d <= R);
}
async function allRows(): Promise<Row[]> {
  const idx = await site<string[]>("data/pts-index.json", 21600);
  if (!idx) return [];
  const out: Row[] = [];
  for (let i = 0; i < idx.length; i += 12) {  // a few at a time, with one retry, so no tile is silently missed
    const got = await Promise.all(idx.slice(i, i + 12).map(async (f) =>
      (await site<Row[]>(`data/pts/${f}`, 21600)) ?? (await site<Row[]>(`data/pts/${f}`, 21600))));
    got.forEach((r) => r && out.push(...r));
  }
  return out;
}
const line = (r: Row, d?: number) =>
  `[${r[7]}] ${r[9] || "Site"}, ${r[8]} | ${KIND[r[4]] ?? r[4]} | ${r[2] > 0 ? r[2] + " homes" : r[2] < 0 ? r[2] + " homes (net loss)" : "no new homes"}${r[3] ? ", " + r[3] + " m² commercial" : ""} | ${r[5]} | filed ${r[6]}${d != null ? ` | ${Math.round(d * 1000)} m away` : ""} | ${String(r[10] || "").slice(0, 220)}`;


/* ---------- site, borough and delivery facts (same files the site's own panels use) ---------- */
const norm = (s: string) => String(s || "").toLowerCase().replace(/&/g, "and").replace(/^(london borough of|royal borough of|city of)\s+/, "").replace(/\s+/g, " ").trim();
const pick = (o: any, name: string) => { if (!o) return null; const n = norm(name); if (Array.isArray(o)) return o.find((x: any) => norm(x.name ?? x.borough) === n) ?? null; const k = Object.keys(o).find((x) => norm(x) === n); return k ? o[k] : null; };
const LAYER: Record<string, string> = {
  ca: "conservation area (extra design scrutiny; demolition needs consent)", a4: "Article 4 direction (some permitted development rights removed, often office-to-home)",
  fz: "flood risk zone (flood risk assessment and sequential test usually needed)", gb: "green belt (new building refused except in very special circumstances)",
  mol: "Metropolitan Open Land (protected like green belt)", pv: "protected view (taller buildings must not harm it)", lv: "LVMF protected vista (tall buildings tested against it)",
  lgs: "local green space", sssi: "Site of Special Scientific Interest", lnr: "local nature reserve", aw: "ancient woodland",
  sil: "Strategic Industrial Land (protected for industry; homes usually refused)", caz: "Central Activities Zone (offices and central uses protected)",
  oa: "London Plan Opportunity Area (priority for growth and density)", hz: "Housing Zone", tpz: "tree preservation zone", sm: "scheduled monument", pg: "registered park or garden", aq: "Air Quality Management Area",
};
const metres = (a: number, b: number, c: number, d: number) => km(a, b, c, d) * 1000;
function inRing(x: number, y: number, r: number[][]) { let c = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) c = !c; } return c; }
const inPoly = (x: number, y: number, rs: number[][][]) => inRing(x, y, rs[0]) && !rs.slice(1).some((h) => inRing(x, y, h));
const days = (v: number | undefined, f: number) => v == null ? "n/a" : `${Math.round(v * f / 30.44)} months`;

async function contextFacts(lat: number, lon: number, district: string): Promise<string[]> {
  const out: string[] = [];
  // Site constraints at the postcode point, and what is close by.
  const [tx, ty] = tileOf(lat, lon);
  const S = await site<any>(`data/site/${tx}_${ty}.json`, 21600);
  if (S) {
    const inside = Object.keys(S.poly ?? {}).filter((k) => (S.poly[k] ?? []).some((o: any) => (o.g ?? []).some((rs: number[][][]) => inPoly(lon, lat, rs))));
    out.push(inside.length ? `Planning designations at the postcode point: ${inside.map((k) => LAYER[k] ?? k).join("; ")}.` : "Planning designations at the postcode point: none of the mapped designations (conservation area, Article 4, flood zone, green belt, SIL, protected views and others) apply.");
    let ptal: string | null = null, best = 150;
    (S.ptal ?? []).forEach((p: any[]) => { const d = metres(lat, lon, p[0], p[1]); if (d < best) { best = d; ptal = p[2]; } });
    if (ptal) out.push(`Public transport access level (PTAL): ${ptal} (0 worst to 6b best).`);
    const pt = S.pt ?? {};
    const lb = (pt.lb ?? []).filter((p: any[]) => metres(lat, lon, p[0], p[1]) <= 50);
    if (lb.length) out.push(`Listed buildings within 50 m: ${lb.length} (grades ${[...new Set(lb.map((p: any[]) => p[2]))].join(", ")}).`);
    const sh = (pt.sh ?? []).filter((p: any[]) => metres(lat, lon, p[0], p[1]) <= 800);
    if (sh.length) out.push(`London Plan housing sites (SHLAA) within 800 m: ${sh.length}, about ${sh.reduce((a: number, p: any[]) => a + (+p[3] || 0), 0)} homes of capacity.`);
    const bf = (pt.bf ?? []).filter((p: any[]) => metres(lat, lon, p[0], p[1]) <= 800);
    if (bf.length) out.push(`Brownfield register sites within 800 m: ${bf.length}.`);
  }
  // The borough's official planning record (MHCLG statistics), appeals and Delivery Index.
  const [O, A, IX, TL] = await Promise.all([site<any>("data/official.json", 21600), site<any>("data/appeals.json", 21600), site<any>("data/indexes.json", 21600), site<any>("data/timeline.json", 21600)]);
  const ob = pick(O?.boroughs, district);
  if (ob) {
    const md = ob.major_dwellings_2y, am = ob.all_majors_2y, hd = ob.hdt, ap = ob.appeals_overturned_2y;
    out.push(`${district} official planning record (MHCLG, ${O.ps2_period ?? "latest"}): ` + [
      md?.decided ? `major housing applications approved ${Math.round(md.approval * 100)}% of ${md.decided} decided in 2 years` : "",
      am?.in_time != null ? `major decisions on time ${Math.round(am.in_time * 100)}%` : "",
      ap?.pct != null ? `${ap.pct.toFixed(1)}% of major decisions overturned at appeal` : "",
      hd?.measurement != null ? `Housing Delivery Test ${hd.year}: ${Math.round(hd.measurement * 100)}% of need delivered, consequence: ${hd.consequence || "none"}${/presumption/i.test(hd.consequence || "") ? " (the presumption in favour of sustainable development applies, so housing schemes are harder to refuse)" : ""}` : "",
    ].filter(Boolean).join("; ") + ".");
  }
  const ab = pick(A?.boroughs, district);
  if (ab) out.push(`Planning appeals in ${district} (Planning Inspectorate, ${A.window ?? "recent years"}): ${ab.appeals} appeals, ${Math.round((ab.allowed ?? 0) * 100)}% allowed (London ${Math.round((A.london?.allowed ?? 0) * 100)}%)${ab.major_housing ? `; major housing appeals ${ab.major_housing}, ${ab.major_allowed != null ? Math.round(ab.major_allowed * 100) + "% allowed" : "rate n/a"}` : ""}.`);
  const di = pick(IX?.delivery?.boroughs, district), ai = pick(IX?.activity?.boroughs, district);
  if (di) out.push(`Terrayne London Delivery Index (how reliably the borough turns planning into finished homes, 0-100): ${di.score}, rank ${di.rank} of ${IX.delivery.boroughs.length}.`);
  if (ai) out.push(`Terrayne London Construction Activity Index: ${ai.score}, rank ${ai.rank} of ${IX.activity.boroughs.length}.`);
  const tb = pick(TL?.boroughs, district), f = TL?.calibration?.p50_factor ?? 1;
  if (tb) out.push(`Typical times for London schemes of 10+ homes in ${district} (Terrayne Timeline, calibrated): planning ${days(tb.planning?.p50, f)}, approval to start ${days(tb.prestart?.p50, f)}, build ${days(tb.build?.p50, f)}; ${tb.start_rate_3y != null ? Math.round(tb.start_rate_3y * 100) + "% of approved schemes started within 3 years" : ""} (London ${TL.london?.start_rate_3y != null ? Math.round(TL.london.start_rate_3y * 100) + "%" : "n/a"}).`);
  // Planning precedent: the closest decisions on 10+ homes in the last 8 years, with recorded refusal reasons and appeals
  // (private-data/sites/decisions.json, written weekly by scripts/sites.py).
  try {
    const { data } = await admin.storage.from("private-data").download("sites/decisions.json");
    if (data) {
      const D = JSON.parse(await data.text()), since = new Date(Date.now() - 8 * 365 * 864e5).toISOString().slice(0, 10);
      const near = (D.decisions ?? []).filter((x: any) => x.date >= since && metres(lat, lon, x.lat, x.lon) <= 1500)
        .sort((a: any, b: any) => metres(lat, lon, a.lat, a.lon) - metres(lat, lon, b.lat, b.lon)).slice(0, 10);
      if (near.length) {
        const ref = near.filter((x: any) => x.outcome === "refused");
        out.push(`Planning precedent within 1.5 km (decisions on 10+ homes since ${since.slice(0, 4)}, closest first): ${near.length - ref.length} approved, ${ref.length} refused. ` +
          near.map((x: any) => `[${x.ref}] ${x.site || ""}: ${x.homes} homes${x.storeys ? `, ${x.storeys} storeys` : ""}, ${x.outcome} ${String(x.date).slice(0, 7)}${x.appeal ? `, appeal ${x.appeal}` : ""}${x.outcome === "refused" && x.reasons ? `; reasons recorded: ${String(x.reasons).slice(0, 220)}` : ""}`).join(" | "));
      }
    }
  } catch (_) { /* precedent is optional context */ }
  return out;
}

/* Everything the AI may say about a postcode, as plain text facts. */
async function facts(pc: string, R: number) {
  const g = await geo(pc);
  if (!g) return { error: "We couldn't find that postcode." };
  if (!(g.lat > 51.28 && g.lat < 51.70 && g.lon > -0.52 && g.lon < 0.34)) return { error: "AI reports cover London postcodes." };
  const near = (await rowsNear(g.lat, g.lon, R)).filter((o) => !noise(o.r)).sort((p, q) => (q.r[2] - p.r[2]) || (q.r[3] - p.r[3]));
  const live = near.filter((o) => o.r[5] !== "Refused" && o.r[5] !== "Withdrawn");
  const refused = near.filter((o) => o.r[5] === "Refused");
  const T = await fullTiles();
  const t = tileOf(g.lat, g.lon), ts = T?.tiles?.["13/" + t[0] + "/" + t[1]] ?? null;
  const CM = await site<any>("data/classma.json");
  const bk = boroughKey(g.district || "");
  const bm = (CM?.boroughs ?? []).find((b: any) => boroughKey(b.borough) === bk);
  const homes = live.reduce((s, o) => s + Math.max(0, o.r[2]), 0), com = live.reduce((s, o) => s + Math.max(0, o.r[3]), 0);
  const approvedHomes = live.filter((o) => /Approved|Started|permission/.test(o.r[5])).reduce((s, o) => s + Math.max(0, o.r[2]), 0);
  const sigs = ts && T?.labels ? T.labels.map((l: string, i: number) => `${l}: ${ts.x?.[i] ?? "n/a"}/100${ts.tr?.[i] ? ` (12-month trend ${({ u: "rising", f: "flat", d: "falling" } as any)[ts.tr[i]] ?? ts.tr[i]})` : ""}`).join("; ") : "";
  const txt = [
    `Postcode ${g.postcode}, ${[g.ward, g.district].filter(Boolean).join(", ")}. Catchment radius ${Math.round(R * 1000)} m. Data updated ${T?.generated ?? "recently"}.`,
    ts ? `Momentum score for the surrounding area: ${ts.s}/100${ts.c12 != null ? `, ${ts.c12 > 0 ? "up" : ts.c12 < 0 ? "down" : "unchanged"} ${Math.abs(ts.c12)} points over 12 months` : ""}. Price headroom ${ts.hd ?? "n/a"}/100 (cheaper than that % of London). Data confidence ${ts.cf?.[0] ?? "n/a"}. Signals: ${sigs}.` : "No Momentum score for this exact area (too little activity).",
    `Within the catchment (last 24 months, live or approved): ${live.length} significant schemes, ${homes} net new homes proposed, ${approvedHomes} of them approved or started, ${com} m² new commercial space. ${refused.length} refused.`,
    ...(await contextFacts(g.lat, g.lon, g.district || "")),
    bm ? `${bm.borough} office-to-home (Class MA): ${bm.approval_rate != null ? Math.round(bm.approval_rate * 100) + "% of decided applications approved" : "too few decisions to give a rate"} (London ${CM?.london?.approval_rate != null ? Math.round(CM.london.approval_rate * 100) : "n/a"}%), median ${bm.median_days ?? "n/a"} days to decide, ${bm.filed_12m} filed in 12 months, ${bm.pending} pending.` : "",
    "Schemes nearby (largest first):", ...live.slice(0, 40).map((o) => line(o.r, o.d)),
    refused.length ? "Refused nearby:" : "", ...refused.slice(0, 15).map((o) => line(o.r, o.d)),
  ].filter(Boolean).join("\n");
  return { g, txt, live: live.length, refused: refused.length, borough: g.district };
}

/* ---------- Claude ---------- */
// Newer models may think before they write, which uses up max_tokens; so allow plenty of room, and if a reply still
// comes back with no text, try once more with double the room. An empty answer is an error, never a result.
async function claude(system: string, user: string, model = MODEL, max = 1200): Promise<string> {
  if (!KEY) throw new Error("ai_off");
  for (const room of [Math.max(max * 4, 4000), Math.max(max * 8, 8000)]) {
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": KEY, "anthropic-version": "2023-06-01", "content-type": "application/json" },
      body: JSON.stringify({ model, max_tokens: room, system, messages: [{ role: "user", content: user }] }),
    });
    if (!r.ok) throw new Error("ai_error " + r.status + " " + (await r.text()).slice(0, 300));
    const d = await r.json();
    const text = (d.content ?? []).filter((c: { type?: string }) => c.type === "text").map((c: { text?: string }) => c.text ?? "").join("").trim();
    if (text) return text;
    console.error("empty AI reply", model, d.stop_reason, JSON.stringify(d.content ?? []).slice(0, 200));
  }
  throw new Error("ai_empty");
}
function parseJSON(s: string) {
  const m = s.match(/\{[\s\S]*\}|\[[\s\S]*\]/);
  try { return m ? JSON.parse(m[0]) : null; } catch (_) { return null; }
}

/* ---------- cache, limits, access ---------- */
async function sha(s: string) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
}
async function cached<T>(key: string, make: () => Promise<T>): Promise<T> {
  try {
    key = "v3:" + key;  // bump to ignore answers cached by an earlier version
    const { data } = await admin.from("ai_cache").select("value").eq("key", key).maybeSingle();
    if (data?.value) return data.value as T;
  } catch (_) { /* table not created yet */ }
  const v = await make();
  const empty = v == null || (typeof v === "string" && !v.trim()) || (typeof v === "object" && !Object.keys(v as object).length);
  if (!empty) try { await admin.from("ai_cache").upsert({ key, value: v }); } catch (_) { /* optional */ }
  return v;
}
async function underLimit(uid: string) {
  try {
    const since = new Date(Date.now() - 86400000).toISOString();
    const { count } = await admin.from("ai_usage").select("id", { count: "exact", head: true }).eq("user_id", uid).gte("created_at", since);
    if ((count ?? 0) >= ASK_PER_DAY) return false;
    await admin.from("ai_usage").insert({ user_id: uid, mode: "ask" });
  } catch (_) { /* table not created yet */ }
  return true;
}
async function planOf(req: Request) {
  const u = await currentUser(req);
  if (!u) return { uid: null as string | null, plan: "free" };
  const { data } = await admin.rpc("effective_plan", { uid: u.user.id });
  return { uid: u.user.id, plan: (data as string) || "free" };
}
async function bought(session: unknown, pc: string, kind: "report" | "appraisal") {
  if (!/^cs_[A-Za-z0-9_]+$/.test(String(session || ""))) return false;
  try {
    const s = await stripe.checkout.sessions.retrieve(String(session));
    const k = s.metadata?.kind || "report";
    const fresh = Date.now() / 1000 - s.created < 30 * 86400;
    return s.payment_status === "paid" && s.metadata?.postcode === pc && fresh && (k === kind || k === "appraisal");
  } catch (_) { return false; }
}

/* ---------- modes ---------- */
async function verdict(pc: string, R: number) {
  const f = await facts(pc, R);
  if ("error" in f) return f;
  const T = await fullTiles();
  return { text: await cached(`verdict3:${pc}:${R}:${T?.generated}`, () => claude(RULES,
    `${f.txt}\n\nWrite "Terrayne's read" for the top of this Postcode Report: 3 or 4 sentences, under 110 words, no heading, no bullet points. Say what kind of change is happening around this postcode, how big the pipeline is and how much is approved, the single most important scheme (with its reference), and the one thing a buyer, investor or developer should check next (a planning designation at the postcode, if any, is often that thing). End with nothing else.`, MODEL, 400)) };
}
async function appraisal(pc: string, R: number) {
  const f = await facts(pc, R);
  if ("error" in f) return f;
  const T = await fullTiles();
  const out = await cached(`appraisal3:${pc}:${R}:${T?.generated}`, async () => {
    const raw = await claude(RULES, `${f.txt}

Write a Planning Appraisal of this site's catchment for a developer or planning consultant deciding whether to pursue a scheme here.
Return ONLY a JSON object with these keys (strings unless stated; cite references in square brackets):
"verdict": one of "Supportive", "Mixed", "Challenging", "Too little evidence" for residential-led development here, judged only from these decisions;
"summary": 3-4 sentences, taking account of the site's planning designations and the borough's official record;
"constraints": 2-3 sentences on the planning designations at the postcode and what they mean for a scheme (say plainly if none apply), plus PTAL if given;
"borough_record": 2-3 sentences on the borough's official planning record, appeals, Housing Delivery Test position and Delivery Index, and typical timescales;
"precedents": array of up to 5 objects {"ref","what","why_it_matters"} for the most relevant approved or pending schemes;
"refusals": array of up to 4 objects {"ref","what","lesson"} (empty if none; use the recorded refusal reasons from the planning precedent facts where given, otherwise describe only what was refused, e.g. its scale or use, and say the reasons weren't recorded);
"precedent": 2-3 sentences on the planning precedent within 1.5 km: how many comparable decisions were approved or refused, the recorded refusal reasons that recur, and any appeal results (say plainly if there is little precedent);
"scale": 2-3 sentences on the largest and densest schemes nearby (homes, commercial floorspace) as a guide to what has been proposed or approved; do not state heights, which are not in the data;
"class_ma": 1-2 sentences on the borough's office-to-home (Class MA) record;
"market": 2 sentences on the Momentum signals and their trend;
"risks": array of 3-5 short strings;
"next_steps": array of 3-5 short strings, e.g. documents to read on the council register;
"confidence": one sentence on how much evidence this is based on.`, MODEL, 2500);
    return parseJSON(raw) ?? { summary: raw };
  });
  return { appraisal: out, postcode: f.g.postcode, area: [f.g.ward, f.g.district].filter(Boolean).join(", "), schemes: f.live, refused: f.refused };
}
async function translate(lang: string, texts: string[]) {
  const name = LANGS[lang];
  if (!name) return { error: "Unsupported language." };
  const clean = texts.map((t) => String(t ?? "").slice(0, 2000)).slice(0, 600);
  const uniq = [...new Set(clean)];  // repeated phrases ("Approved", scheme types) are translated once
  const system = `You translate a London property report from English into ${name} for an overseas buyer or investor. Translate every string. Keep numbers, units (m², km), postcodes, council reference numbers, scheme and street names, and the product names "Terrayne", "TERRAYNE / AI", "Momentum", "Postcode Report" exactly as written. Always translate the label "ref" (council reference), status words and scheme types, consistently every time they appear. Use the natural, professional property vocabulary of ${name}. You will get a JSON array of strings. Return ONLY a JSON array of strings with exactly the same number of items, in the same order.`;
  // One batch: saved only when the model returns the right number of strings; otherwise split it in half and try again.
  async function batch(part: string[]): Promise<string[]> {
    try {
      return await cached(`tr3:${lang}:${await sha(JSON.stringify(part))}`, async () => {
        const arr = parseJSON(await claude(system, JSON.stringify(part), FAST, 2000));
        if (!Array.isArray(arr) || arr.length !== part.length) throw new Error("tr_mismatch");
        return arr.map(String);
      });
    } catch (e) {
      if (part.length === 1 || String((e as Error).message) === "ai_off") return part;
      const h = Math.ceil(part.length / 2);
      return [...await batch(part.slice(0, h)), ...await batch(part.slice(h))];
    }
  }
  const parts: string[][] = [];
  for (let i = 0; i < uniq.length; i += 30) parts.push(uniq.slice(i, i + 30));
  const done = (await Promise.all(parts.map(batch))).flat();
  const map = new Map(uniq.map((u, i) => [u, done[i] ?? u]));
  return { texts: clean.map((c) => map.get(c) ?? c) };
}
/* Whole-website translation (assets/i18n.js): public, so every string is cached on its own and shared by every
   visitor; only strings nobody has asked for yet cost anything, and those are capped per visitor and per day. */
async function siteTranslate(lang: string, texts: string[], req: Request) {
  const name = LANGS[lang];
  if (!name) return { error: "Unsupported language." };
  const clean = [...new Set(texts.map((t) => String(t ?? "").trim()).filter((t) => t && t.length <= 800))].slice(0, 200);
  const keys = await Promise.all(clean.map(async (c) => `s1:${lang}:${await sha(c)}`));
  const got = new Map<string, string>();
  try {
    const { data } = await admin.from("ai_cache").select("key,value").in("key", keys);
    (data ?? []).forEach((r: { key: string; value: unknown }) => typeof r.value === "string" && got.set(r.key, r.value));
  } catch (_) { /* table not created yet */ }
  const missing = clean.filter((_, i) => !got.has(keys[i]));
  let limited = false;
  if (missing.length) {
    const day = new Date().toISOString().slice(0, 10);
    const ip = await sha((req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim() + day);
    let allow = missing.length;
    try {
      const { data } = await admin.from("ai_site").select("ip,n").eq("day", day).in("ip", [ip, "*"]);
      const mine = data?.find((r: { ip: string }) => r.ip === ip)?.n ?? 0, all = data?.find((r: { ip: string }) => r.ip === "*")?.n ?? 0;
      allow = Math.max(0, Math.min(missing.length, SITE_PER_IP - mine, SITE_PER_DAY - all));
      if (allow) await admin.from("ai_site").upsert([{ ip, day, n: mine + allow }, { ip: "*", day, n: all + allow }]);
    } catch (_) { /* table not created yet: rely on the Anthropic spend limit */ }
    limited = allow < missing.length;
    const todo = missing.slice(0, allow);
    const system = `You translate the website of Terrayne, a London property intelligence service (planning applications, neighbourhood scores, reports for developers, agents and investors), from English into ${name}. Each item is one piece of a web page: a heading, sentence, button, label or table cell. Translate every item naturally and concisely for property professionals and overseas buyers. Keep numbers, prices (£), units, postcodes, council reference numbers, street and place names, email addresses and URLs exactly as written. Keep these product names in English: "Terrayne", "TERRAYNE / AI", "Monday Brief", "Postcode Report", "Planning Appraisal", "Momentum Index", "Momentum score", "Class MA", "Pro", "Team". You get a JSON array of strings; return ONLY a JSON array of strings with exactly the same number of items, in the same order.`;
    async function run(part: string[]): Promise<string[]> {
      try {
        const arr = parseJSON(await claude(system, JSON.stringify(part), FAST, 2000));
        if (!Array.isArray(arr) || arr.length !== part.length) throw new Error("tr_mismatch");
        return arr.map(String);
      } catch (e) {
        if (part.length === 1 || String((e as Error).message) === "ai_off") return part.map(() => "");
        const h = Math.ceil(part.length / 2);
        return [...await run(part.slice(0, h)), ...await run(part.slice(h))];
      }
    }
    const parts: string[][] = [];
    for (let i = 0; i < todo.length; i += 40) parts.push(todo.slice(i, i + 40));
    const done = (await Promise.all(parts.map(run))).flat();
    const rows: { key: string; value: string }[] = [];
    todo.forEach((s, i) => {
      if (!done[i]) return;
      const k = keys[clean.indexOf(s)];
      got.set(k, done[i]);
      rows.push({ key: k, value: done[i] });
    });
    if (rows.length) try { await admin.from("ai_cache").upsert(rows); } catch (_) { /* optional */ }
  }
  const out: Record<string, string> = {};
  clean.forEach((c, i) => { const v = got.get(keys[i]); if (v) out[c] = v; });
  return { map: out, limited };
}
const ASK_SCHEMA = `Turn the user's question about London planning applications into ONE JSON filter. Keys (all optional):
"boroughs": array of London borough names; "kinds": array of "ma" (office-to-home / Class MA), "major" (major scheme), "res" (new homes), "com" (commercial);
"status": array of "Approved","Pending","Refused","Withdrawn","At appeal"; "min_homes","max_homes","min_m2": numbers;
"since","until": "YYYY-MM-DD" (date filed; data covers the last 24 months); "words": array of keywords that must all appear in the description or site name (e.g. "hotel", "student", "co-living");
"near_postcode": a UK postcode; "radius_m": number (default 800 with near_postcode);
"sort": "homes" | "m2" | "newest" (default "homes"). Return ONLY the JSON object.`;
async function ask(question: string) {
  const q = question.trim().slice(0, 400);
  const f = parseJSON(await claude(RULES, `${ASK_SCHEMA}\nToday is ${new Date().toISOString().slice(0, 10)}.\nQuestion: ${q}`, FAST, 400)) ?? {};
  let rows = await allRows();
  if (!rows.length) return { answer: "The planning data couldn't be loaded just now. Please try again in a minute.", rows: [], total: 0 };
  const has = (a: unknown) => Array.isArray(a) && a.length > 0;
  if (has(f.boroughs)) { const B = f.boroughs.map((b: string) => boroughKey(b)); rows = rows.filter((r) => B.includes(boroughKey(r[8]))); }
  if (has(f.kinds)) rows = rows.filter((r) => f.kinds.includes(r[4]));
  if (has(f.status)) rows = rows.filter((r) => f.status.includes(r[5]));
  if (f.min_homes != null) rows = rows.filter((r) => r[2] >= Number(f.min_homes));
  if (f.max_homes != null) rows = rows.filter((r) => r[2] <= Number(f.max_homes));
  if (f.min_m2 != null) rows = rows.filter((r) => r[3] >= Number(f.min_m2));
  if (f.since) rows = rows.filter((r) => r[6] && r[6] >= f.since);
  if (f.until) rows = rows.filter((r) => r[6] && r[6] <= f.until);
  if (has(f.words)) rows = rows.filter((r) => f.words.every((w: string) => (r[9] + " " + r[10]).toLowerCase().includes(String(w).toLowerCase())));
  let dist: Map<Row, number> | null = null;
  if (f.near_postcode) {
    const g = await geo(normPC(f.near_postcode));
    if (g) { const R = (Number(f.radius_m) || 800) / 1000; dist = new Map(); rows = rows.filter((r) => { const d = km(g.lat, g.lon, r[0], r[1]); dist!.set(r, d); return d <= R; }); }
  }
  rows.sort(f.sort === "newest" ? (a, b) => (b[6] || "").localeCompare(a[6] || "") : f.sort === "m2" ? (a, b) => b[3] - a[3] : (a, b) => b[2] - a[2] || b[3] - a[3]);
  const total = rows.length, homes = rows.reduce((s, r) => s + Math.max(0, r[2]), 0), m2 = rows.reduce((s, r) => s + Math.max(0, r[3]), 0);
  const byStatus: Record<string, number> = {}; rows.forEach((r) => byStatus[r[5]] = (byStatus[r[5]] ?? 0) + 1);
  const top = rows.slice(0, 30);
  const answer = await claude(RULES, `Question: ${q}
Filter applied: ${JSON.stringify(f)}
Matching applications: ${total} (statuses: ${JSON.stringify(byStatus)}), ${homes} net new homes, ${m2} m² commercial.
Top matches:
${top.map((r) => line(r, dist?.get(r))).join("\n") || "(none)"}

Answer the question in 2-5 sentences from these results only, citing references in square brackets. If the filter can't fully answer it (for example it asks about heights, refusal reasons, prices of homes or applicants, which aren't in the data), say so briefly. If there are no matches, say so and suggest a broader question.`, MODEL, 700);
  return {
    answer, total, filter: f,
    rows: top.map((r) => ({ ref: r[7], borough: r[8], site: r[9], kind: KIND[r[4]] ?? r[4], homes: r[2], m2: r[3], status: r[5], filed: r[6], desc: String(r[10] || "").slice(0, 200), dist: dist?.get(r) != null ? Math.round(dist.get(r)! * 1000) : null })),
  };
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (!KEY) return json({ error: "AI isn't switched on yet." }, 503);
  const b = await req.json().catch(() => ({}));
  const mode = String(b.mode || "");
  try {
    if (mode === "site") return json(await siteTranslate(String(b.lang || ""), Array.isArray(b.texts) ? b.texts : [], req));
    if (mode === "ask") {
      const p = await planOf(req);
      if (p.plan !== "enterprise") return json({ error: "Ask Terrayne is part of the Team plan." }, 403);
      if (!(await underLimit(p.uid!))) return json({ error: `You've reached today's limit of ${ASK_PER_DAY} questions. It resets in 24 hours.` }, 429);
      return json(await ask(String(b.question || "")));
    }
    const pc = normPC(b.postcode);
    if (!/^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$/.test(pc)) return json({ error: "Please enter a full UK postcode." }, 400);
    const R = [400, 800, 1600].includes(Number(b.radius)) ? Number(b.radius) / 1000 : 0.8;
    const sample = pc === SAMPLE;
    if (mode === "appraisal") {
      const ok = sample || (await planOf(req)).plan === "enterprise" || await bought(b.session, pc, "appraisal");
      if (!ok) return json({ error: "locked" }, 403);
      return json(await appraisal(pc, R));
    }
    const ok = sample || (await planOf(req)).plan !== "free" || await bought(b.session, pc, "report");
    if (!ok) return json({ error: "locked" }, 403);
    if (mode === "verdict") return json(await verdict(pc, R));
    if (mode === "translate") return json(await translate(String(b.lang || ""), Array.isArray(b.texts) ? b.texts : []));
    return json({ error: "Unknown mode." }, 400);
  } catch (e) {
    console.error(e);
    return json({ error: "The AI couldn't answer just now. Please try again." }, 502);
  }
});
