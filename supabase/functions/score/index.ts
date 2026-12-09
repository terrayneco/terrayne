// Exact Momentum score for one map square. The public site only has each square's band (exact scores are paid data);
// this function reads the full scores from private storage (scripts/private_data.py, supabase/2026-12-scores.sql).
//
// POST { city?: "london"|"manchester", pc?: "SE1 7PB", lat?, lon?, level?: "basic"|"full", session?: "cs_..." }
//   level "basic" -> { tile: { s, c12, cf, hd } }   the score itself, as on the free report preview (rate-limited)
//   level "full"  -> { tile: {...every field} }      signals, trends, raw counts: for paid plans, a bought report
//                                                   (session), the sample postcode, or a free postcode check
//                                                   (FREE_PER_MONTH squares per visitor per month, counted here)
//   -> { limited: true } when the free checks are used up; { tile: null } where there's no score.
// Deploy with --no-verify-jwt (anyone can check a postcode; a signed-in user's token is checked with their sign-in).
import { admin, cors, currentUser, json, stripe } from "../_shared/common.ts";

const FREE_PER_MONTH = Number(Deno.env.get("SCORE_FREE_PER_MONTH") ?? 6);   // the page says 3; this allows for shared office connections
const BASIC_PER_DAY = Number(Deno.env.get("SCORE_BASIC_PER_DAY") ?? 300);
const SAMPLE_PC = "CR0 1LF";
const DEMO_AREAS = ["Croydon", "Ilford", "Stratford"];   // the "Try:" examples, which don't use up free checks
const CITIES: Record<string, { box: [number, number, number, number] }> = {
  london: { box: [51.28, 51.70, -0.52, 0.34] },
  manchester: { box: [53.33, 53.70, -2.75, -1.90] },
};

const cache: Record<string, { at: number; t: any }> = {};
async function tilesFor(city: string) {
  const c = cache[city];
  if (c && Date.now() - c.at < 10 * 60 * 1000) return c.t;
  const { data, error } = await admin.storage.from("private-data").download(`tiles/${city}-tiles.json`);
  if (error || !data) return null;
  const t = JSON.parse(await data.text());
  cache[city] = { at: Date.now(), t };
  return t;
}
const tileOf = (lat: number, lon: number) => {
  const n = 8192;
  return [Math.floor((lon + 180) / 360 * n), Math.floor((1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * n)];
};
const cityOf = (lat: number, lon: number) =>
  Object.keys(CITIES).find((k) => { const b = CITIES[k].box; return lat > b[0] && lat < b[1] && lon > b[2] && lon < b[3]; }) ?? null;
const normPC = (pc: unknown) => String(pc ?? "").trim().toUpperCase().replace(/\s+/g, " ").slice(0, 10);

async function geo(pc: string) {
  if (!/^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$/.test(pc)) return null;
  const r = await fetch("https://api.postcodes.io/postcodes/" + encodeURIComponent(pc));
  if (!r.ok) return null;
  const d = (await r.json()).result;
  return { lat: d.latitude as number, lon: d.longitude as number };
}
async function sha(s: string) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s + (Deno.env.get("SUPABASE_URL") ?? "")));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("").slice(0, 32);
}
async function bought(session: unknown, pc: string) {
  if (!/^cs_[A-Za-z0-9_]+$/.test(String(session || ""))) return false;
  try {
    const s = await stripe.checkout.sessions.retrieve(String(session));
    return s.payment_status === "paid" && s.metadata?.postcode === pc && Date.now() / 1000 - s.created < 30 * 86400;
  } catch (_) { return false; }
}
function demoKeys(T: any) {
  const out = new Set<string>();
  for (const a of T?.areas ?? []) {
    if (!DEMO_AREAS.includes(a.n)) continue;
    const [x, y] = tileOf(a.lat, a.lon);
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) out.add(`13/${x + dx}/${y + dy}`);
  }
  return out;
}
async function count(id: string, key: string | null, limit: number) {
  // Returns true if this visitor may have one more (a key already counted is free to look at again).
  const { data } = await admin.from("score_usage").select("n,keys").eq("id", id).maybeSingle();
  const keys: string[] = data?.keys ?? [], n: number = data?.n ?? 0;
  if (key && keys.includes(key)) return true;
  if ((key ? keys.length : n) >= limit) return false;
  await admin.from("score_usage").upsert({ id, n: n + 1, keys: key ? [...keys, key] : keys, updated_at: new Date().toISOString() });
  return true;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ error: "POST only" }, 405);
  const b = await req.json().catch(() => ({}));
  const level = b.level === "full" ? "full" : "basic";
  const pc = normPC(b.pc);
  let lat = Number(b.lat), lon = Number(b.lon), located = false;   // located: the square is the postcode's own
  if (pc) { const g = await geo(pc); if (g) { lat = g.lat; lon = g.lon; located = true; } }
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return json({ error: "Give a postcode or a location." }, 400);
  const city = cityOf(lat, lon);
  if (!city) return json({ tile: null });
  const T = await tilesFor(city);
  if (!T) return json({ error: "unavailable" }, 503);
  const [x, y] = tileOf(lat, lon), key = `13/${x}/${y}`;
  const ts = T.tiles?.[key];
  if (!ts) return json({ tile: null, generated: T.generated });

  const ip = (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
  if (level === "basic") {
    const day = new Date().toISOString().slice(0, 10);
    if (!(await count("b:" + await sha(ip + day), null, BASIC_PER_DAY))) return json({ limited: true }, 429);
    return json({ tile: { s: ts.s, c12: ts.c12 ?? null, cf: ts.cf ?? null, hd: ts.hd ?? null }, level, generated: T.generated });
  }

  let ok = false, why = "free";
  const me = await currentUser(req);
  if (me) {
    const { data: plan } = await admin.rpc("effective_plan", { uid: me.profile.id });
    if (plan && plan !== "free") { ok = true; why = "plan"; }
  }
  if (!ok && located && pc === SAMPLE_PC) { ok = true; why = "sample"; }
  if (!ok && located && b.session && await bought(b.session, pc)) { ok = true; why = "bought"; }
  if (!ok && demoKeys(T).has(key)) { ok = true; why = "example"; }
  if (!ok) {
    const month = new Date().toISOString().slice(0, 7);
    ok = await count("f:" + await sha(ip + month), key, FREE_PER_MONTH);
    if (!ok) return json({ limited: true });
  }
  return json({ tile: ts, level, why, generated: T.generated });
});
