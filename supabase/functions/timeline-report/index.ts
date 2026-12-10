// Terrayne Timeline Report: comparable past schemes for a site, from the private scheme list
// (scripts/timeline.py uploads private-data/timeline/timeline-schemes.json). Deploy with --no-verify-jwt.
// POST { postcode, borough, homes, session? }
//   allowed if: the Stripe Checkout session paid for a Timeline Report for this postcode (kind "timeline", 30 days),
//   or the signed-in user's plan is Team, or they have a data licence (profiles.api_access).
//   -> { ok: true, comps: [...10 nearest completed schemes in the same borough and size band...], site: {lat, lon} }
import { admin, cors, json, stripe, currentUser } from "../_shared/common.ts";

let cache: { at: number; s: any[] } | null = null;
async function schemes() {
  if (cache && Date.now() - cache.at < 30 * 60 * 1000) return cache.s;
  const { data, error } = await admin.storage.from("private-data").download("timeline/timeline-schemes.json");
  if (error || !data) return null;
  const s = JSON.parse(await data.text()).schemes ?? [];
  cache = { at: Date.now(), s };
  return s;
}
const band = (h: number) => (h < 50 ? "10-49" : h < 150 ? "50-149" : h < 500 ? "150-499" : "500+");
const km = (a: number, b: number, c: number, d: number) => {
  const r = Math.PI / 180, x = (d - b) * r * Math.cos(((a + c) / 2) * r), y = (c - a) * r;
  return Math.sqrt(x * x + y * y) * 6371;
};

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const b = await req.json().catch(() => ({}));
  const pc = String(b.postcode || "").toUpperCase().replace(/\s+/g, " ").trim();
  if (!/^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$/.test(pc)) return json({ ok: false, error: "Please give the site’s full postcode." }, 400);
  let allowed = false;
  if (/^cs_[A-Za-z0-9_]+$/.test(String(b.session || ""))) {
    try {
      const s = await stripe.checkout.sessions.retrieve(String(b.session));
      allowed = s.payment_status === "paid" && s.metadata?.kind === "timeline" && s.metadata?.postcode === pc && Date.now() / 1000 - s.created < 30 * 86400;
    } catch (_) { /* not allowed */ }
  }
  if (!allowed) {
    const me = await currentUser(req);
    if (me) {
      const { data } = await admin.rpc("effective_plan", { uid: me.profile.id });
      allowed = data === "enterprise" || !!me.profile.api_access;
    }
  }
  if (!allowed) return json({ ok: false, error: "This report hasn’t been paid for." }, 403);
  const g = await fetch("https://api.postcodes.io/postcodes/" + encodeURIComponent(pc)).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  const lat = g?.result?.latitude, lon = g?.result?.longitude;
  const all = await schemes();
  if (!all) return json({ ok: true, comps: [], site: { lat, lon }, note: "Comparables are not available right now." });
  const bd = band(Math.max(10, Number(b.homes) || 10));
  const borough = String(b.borough || "");
  const done = (s: any) => s.build_d != null && s.prestart_d != null;
  let pool = all.filter((s: any) => s.lpa === borough && s.band === bd && done(s));
  if (pool.length < 6) pool = all.filter((s: any) => s.lpa === borough && done(s));
  if (pool.length < 6) pool = all.filter((s: any) => s.band === bd && done(s));
  const comps = pool
    .map((s: any) => ({ ...s, dist: lat != null && s.lat != null ? km(lat, lon, s.lat, s.lon) : null }))
    .sort((x: any, y: any) => (x.dist ?? 999) - (y.dist ?? 999) || String(y.decision).localeCompare(String(x.decision)))
    .slice(0, 10)
    .map((s: any) => ({ ref: s.ref, lpa: s.lpa, site: s.site, homes: s.homes, tall: s.tall, decision: s.decision, start: s.start, complete: s.complete,
      planning_d: s.planning_d, prestart_d: s.prestart_d, build_d: s.build_d, km: s.dist != null ? Math.round(s.dist * 10) / 10 : null }));
  return json({ ok: true, comps, site: { lat, lon } });
});
