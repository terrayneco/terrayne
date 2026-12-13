// Terrayne site engine data for signed-in customers (deploy with --no-verify-jwt).
// POST { mode: "readiness", ref? , lat?, lon? }       -> free, no sign-in: the permissions at a site (by planning reference, or
//                                                     within 300 m) with what stands between each and a start
// POST { mode: "precedent", lat, lon | ref, homes?, tall? } -> decisions on comparable schemes nearby (approved and refused,
//                                                     with refusal reasons and appeal results): 5 free, 15 signed in on a paid plan
// POST { mode: "supply", district?, lpa? }           -> Supply Outlook detail (paid): a postcode district's forecast by quarter and
//                                                     the schemes behind a district or borough
// POST { mode: "stalled" }                         -> the full Stalled Sites list (Pro, Team or a data licence)
// POST { mode: "exit", lat, lon, finish }          -> named competing for-sale schemes within 1.5 km finishing within a
//                                                     year of `finish` (Pro, Team or a data licence; the free /exit/ page
//                                                     shows the totals from data/exit.json)
// Source files are written weekly by scripts/sites.py to private-data/sites/.
import { admin, cors, json, currentUser } from "../_shared/common.ts";

const cache = new Map<string, { at: number; v: any }>();
async function file(name: string) {
  const c = cache.get(name);
  if (c && Date.now() - c.at < 30 * 60 * 1000) return c.v;
  const { data, error } = await admin.storage.from("private-data").download(`sites/${name}`);
  if (error || !data) return null;
  const v = JSON.parse(await data.text());
  cache.set(name, { at: Date.now(), v });
  return v;
}
const km = (a: number, b: number, c: number, d: number) => {
  const r = Math.PI / 180, x = (d - b) * r * Math.cos(((a + c) / 2) * r), y = (c - a) * r;
  return Math.sqrt(x * x + y * y) * 6371;
};

// Free lookups (readiness, precedent) are limited per visitor per day so the private records can't be scraped.
const FREE_PER_DAY = Number(Deno.env.get("SITES_FREE_PER_DAY") ?? "60");
async function sha(s: string) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s + (Deno.env.get("SUPABASE_URL") ?? "")));
  return [...new Uint8Array(d)].map((x) => x.toString(16).padStart(2, "0")).join("").slice(0, 32);
}
async function allow(req: Request) {
  const me = await currentUser(req);
  if (me) {
    const { data: plan } = await admin.rpc("effective_plan", { uid: me.profile.id });
    if ((plan && plan !== "free") || me.profile.api_access) return true;
  }
  const ip = (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
  const id = "s:" + await sha(ip + new Date().toISOString().slice(0, 10));
  const { data } = await admin.from("score_usage").select("n").eq("id", id).maybeSingle();
  const n: number = data?.n ?? 0;
  if (n >= FREE_PER_DAY) return false;
  await admin.from("score_usage").upsert({ id, n: n + 1, keys: [], updated_at: new Date().toISOString() });
  return true;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const b = await req.json().catch(() => ({}));
  if ((b.mode === "readiness" || b.mode === "precedent") && !(await allow(req)))
    return json({ ok: false, error: "You’ve reached today’s limit of free lookups. Sign in to a paid plan for more, or try again tomorrow." }, 429);
  if (b.mode === "readiness") {
    const f = await file("schemes.json");
    if (!f) return json({ ok: false, error: "Not available right now. Please try again shortly." }, 503);
    const norm = (x: string) => String(x || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    const pick = (r: any, dist: number | null) => ({ ref: r.ref, lpa: r.lpa, site: r.site, postcode: r.postcode, homes: r.homes, type: r.type, status: r.status,
      decision: r.decision, expiry: r.expiry, expiry_src: r.expiry_src, start: r.start, complete: r.complete, intended_start: r.intended_start,
      intended_finish: r.intended_finish, s106: r.s106, tall: r.tall, affordable_pct: r.affordable_pct, superseded: r.superseded, superseded_by: r.superseded_by,
      lapsed: r.lapsed, desc: (r.desc || "").slice(0, 300), readiness: r.readiness ?? null, km: dist });
    let out: any[] = [];
    const ref = norm(b.ref || "");
    if (ref.length >= 4) {
      out = f.schemes.filter((r: any) => norm(r.ref) === ref).map((r: any) => pick(r, null));
    } else {
      const lat = Number(b.lat), lon = Number(b.lon);
      if (!(lat > 51.2 && lat < 51.75 && lon > -0.6 && lon < 0.4)) return json({ ok: false, error: "bad input" }, 400);
      out = f.schemes.filter((r: any) => r.lat != null && r.decision >= "2016-01-01" && km(lat, lon, r.lat, r.lon) <= 0.3)
        .map((r: any) => pick(r, Math.round(km(lat, lon, r.lat, r.lon) * 1000) / 1000))
        .sort((x: any, y: any) => (x.complete ? 1 : 0) - (y.complete ? 1 : 0) || x.km - y.km).slice(0, 8);
    }
    return json({ ok: true, generated: f.generated, permissions: out.slice(0, 8) });
  }
  if (b.mode === "precedent") {
    const f = await file("decisions.json");
    if (!f) return json({ ok: false, error: "Not available right now. Please try again shortly." }, 503);
    let lat = Number(b.lat), lon = Number(b.lon), homes = Number(b.homes) || 0, tall = !!b.tall, self: any = null;
    const norm = (x: string) => String(x || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (b.ref) {
      self = f.decisions.find((x: any) => norm(x.ref) === norm(b.ref));
      if (!self) {
        const sc = await file("schemes.json");
        self = sc?.schemes.find((x: any) => norm(x.ref) === norm(b.ref) && x.lat != null) ?? null;
      }
      if (!self) return json({ ok: true, permissions: [], found: false });
      lat = self.lat; lon = self.lon; homes = homes || self.homes; tall = tall || !!self.tall;
    }
    if (!(lat > 51.2 && lat < 51.75 && lon > -0.6 && lon < 0.4)) return json({ ok: false, error: "bad input" }, 400);
    const since = new Date(Date.now() - 8 * 365 * 864e5).toISOString().slice(0, 10);
    const scored = f.decisions
      .filter((x: any) => x.date >= since && (!self || norm(x.ref) !== norm(self.ref)))
      .map((x: any) => { const dk = km(lat, lon, x.lat, x.lon); return { x, dk, sc: dk / 1.2 + (homes ? Math.abs(Math.log(Math.max(10, homes) / x.homes)) : 0) + (x.tall !== tall ? 0.6 : 0) }; })
      .filter((o: any) => o.dk <= 2.5).sort((p: any, q: any) => p.sc - q.sc);
    const me = await currentUser(req);
    let paid = false;
    if (me) { const { data: plan } = await admin.rpc("effective_plan", { uid: me.profile.id }); paid = plan === "pro" || plan === "enterprise" || plan === "investor" || !!me.profile.api_access; }
    const top = scored.slice(0, 40), lim = paid ? 15 : 5;
    const pick = top.slice(0, lim).map((o: any) => ({ ...o.x, km: Math.round(o.dk * 100) / 100 }));
    const n = top.slice(0, 20).map((o: any) => o.x);
    const themes: Record<string, number> = {};
    n.filter((x: any) => x.outcome === "refused").forEach((x: any) => x.themes.forEach((t: string) => { themes[t] = (themes[t] || 0) + 1; }));
    return json({ ok: true, generated: f.generated, paid, more: Math.max(0, Math.min(15, top.length) - lim), self: self ? { ref: self.ref, lpa: self.lpa, site: self.site, homes: self.homes } : null,
      summary: { compared: n.length, approved: n.filter((x: any) => x.outcome === "approved").length, refused: n.filter((x: any) => x.outcome === "refused").length,
        appealed: n.filter((x: any) => x.appeal === "allowed" || x.appeal === "dismissed").length, allowed: n.filter((x: any) => x.appeal === "allowed").length, themes },
      decisions: pick });
  }
  const me = await currentUser(req);
  if (!me) return json({ ok: false, error: "signin" }, 401);
  const { data: plan } = await admin.rpc("effective_plan", { uid: me.profile.id });
  const paid = plan === "pro" || plan === "enterprise" || plan === "investor" || !!me.profile.api_access;
  if (!paid) return json({ ok: false, error: "plan" }, 403);
  if (b.mode === "stalled") {
    const f = await file("stalled.json");
    if (!f) return json({ ok: false, error: "Not available right now. Please try again shortly." }, 503);
    return json({ ok: true, generated: f.generated, sites: f.sites.map((s: any) => { const { desc, ...rest } = s; return { ...rest, desc: (desc || "").slice(0, 300) }; }) });
  }
  if (b.mode === "supply") {
    const f = await file("supply.json");
    if (!f) return json({ ok: false, error: "Not available right now." }, 503);
    const dist = String(b.district || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 4), lpa = String(b.lpa || "");
    const dOf = (pc: string) => (String(pc || "").toUpperCase().match(/^([A-Z]{1,2}\d[A-Z\d]?)\s*\d[A-Z]{2}$/) || [])[1] || "";
    const schemes = f.schemes.filter((x: any) => (dist ? dOf(x.postcode) === dist : x.lpa === lpa)).sort((x: any, y: any) => x.exp < y.exp ? -1 : 1).slice(0, 200);
    return json({ ok: true, generated: f.generated, quarters: f.quarters, series: dist ? (f.districts[dist] ?? null) : null, schemes });
  }
  if (b.mode === "exit") {
    const lat = Number(b.lat), lon = Number(b.lon), fin = String(b.finish || "");
    if (!(lat > 51.2 && lat < 51.75 && lon > -0.6 && lon < 0.4) || !/^\d{4}-\d{2}-\d{2}$/.test(fin)) return json({ ok: false, error: "bad input" }, 400);
    const f = await file("pipeline.json");
    if (!f) return json({ ok: false, error: "Not available right now." }, 503);
    const t = Date.parse(fin), yr = 365 * 864e5;
    const named = f.schemes
      .filter((p: any) => p.sale >= 10 && Math.abs(Date.parse(p.exp) - t) <= yr && km(lat, lon, p.lat, p.lon) <= 1.5)
      .map((p: any) => ({ ref: p.ref, lpa: p.lpa, site: p.site, postcode: p.postcode, sale: p.sale, rent: p.rent, est: p.est, exp: p.exp, worst: p.worst,
        state: p.state, w: p.w, intended_finish: p.intended_finish, km: Math.round(km(lat, lon, p.lat, p.lon) * 100) / 100 }))
      .sort((x: any, y: any) => y.sale - x.sale).slice(0, 25);
    return json({ ok: true, generated: f.generated, named });
  }
  return json({ ok: false, error: "unknown mode" }, 400);
});
