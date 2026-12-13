// Terrayne site engine data for signed-in customers (deploy with --no-verify-jwt).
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

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const b = await req.json().catch(() => ({}));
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
