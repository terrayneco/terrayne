// Terrayne Index & API. Deploy with --no-verify-jwt (API keys are checked here). Needs supabase/2026-12-api.sql.
//
// Data calls (GET or POST), with the key in the header  x-api-key: ty_live_...  (or Authorization: Bearer ty_live_...):
//   ?resource=index[&city=london]      every tracked neighbourhood: score, 30-day and 12-month change, signals, confidence
//   ?resource=tiles[&city=london]      every map square with its exact score and signals
//   ?resource=timeline                 Timeline aggregates (planning, pre-start and build times by borough and size)
//   ?resource=live                     approval odds for the largest pending schemes, with the model's test record
//   ?resource=classma                  office-to-home (Class MA) approval rates by borough
//   ?resource=supply                   Supply Outlook: forecast completions by quarter, London, borough and postcode district
//   ?resource=usage                    this key's calls today and its daily limit
// Key management (signed-in user's token, from account.html): POST { action: "create", name } | { action: "list" } | { action: "revoke", id }
// Keys: Team plan members, or anyone an admin gives profiles.api_access = true (a data licence).
import { admin, json, currentUser, SITE } from "../_shared/common.ts";

const headers = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-api-key, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "GET, POST, OPTIONS" };
const out = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...headers, "Content-Type": "application/json", "Cache-Control": "no-store" } });

async function hash(s: string) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
}
function newKey() {
  const a = new Uint8Array(24); crypto.getRandomValues(a);
  return "ty_live_" + [...a].map((x) => x.toString(36).padStart(2, "0")).join("").slice(0, 40);
}
const cache: Record<string, { at: number; v: unknown }> = {};
async function cached(k: string, f: () => Promise<unknown>) {
  const c = cache[k]; if (c && Date.now() - c.at < 10 * 60 * 1000) return c.v;
  const v = await f(); cache[k] = { at: Date.now(), v }; return v;
}
async function publicFile(path: string) {
  return cached(path, async () => { const r = await fetch(`${SITE}/data/${path}`); return r.ok ? await r.json() : null; });
}
async function privateFile(path: string) {
  return cached("p:" + path, async () => {
    const { data, error } = await admin.storage.from("private-data").download(path);
    return error || !data ? null : JSON.parse(await data.text());
  });
}
async function canHaveKeys(profile: any) {
  if (profile.api_access) return true;
  const { data } = await admin.rpc("effective_plan", { uid: profile.id });
  return data === "enterprise";
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers });
  const url = new URL(req.url);
  const body = req.method === "POST" ? await req.json().catch(() => ({})) : {};
  const key = (req.headers.get("x-api-key") ?? "").trim() || ((req.headers.get("Authorization") ?? "").replace(/^Bearer /, "").startsWith("ty_live_") ? (req.headers.get("Authorization") ?? "").replace(/^Bearer /, "") : "");

  // ---- key management (signed-in user) ----
  if (body.action && !key) {
    const me = await currentUser(req);
    if (!me) return out({ error: "Please sign in." }, 401);
    if (body.action === "list") {
      const { data } = await admin.from("api_keys").select("id,name,prefix,daily_limit,revoked,created_at,last_used").eq("owner", me.profile.id).order("created_at");
      return out({ keys: data ?? [], allowed: await canHaveKeys(me.profile) });
    }
    if (body.action === "create") {
      if (!(await canHaveKeys(me.profile))) return out({ error: "API keys are part of Team or a data licence." }, 403);
      const { count } = await admin.from("api_keys").select("id", { count: "exact", head: true }).eq("owner", me.profile.id).eq("revoked", false);
      if ((count ?? 0) >= 5) return out({ error: "You can have up to 5 active keys. Revoke one first." }, 400);
      const k = newKey();
      const { error } = await admin.from("api_keys").insert({ owner: me.profile.id, name: String(body.name ?? "").slice(0, 60), prefix: k.slice(0, 14), key_hash: await hash(k) });
      if (error) return out({ error: error.message }, 500);
      return out({ key: k });
    }
    if (body.action === "revoke") {
      await admin.from("api_keys").update({ revoked: true }).eq("id", Number(body.id)).eq("owner", me.profile.id);
      return out({ ok: true });
    }
    return out({ error: "Unknown action." }, 400);
  }

  // ---- data calls (API key) ----
  if (!key) return out({ error: "Add your API key in the x-api-key header. Get one in your Terrayne account (Team)." }, 401);
  const { data: k } = await admin.from("api_keys").select("id,owner,daily_limit,revoked").eq("key_hash", await hash(key)).maybeSingle();
  if (!k || k.revoked) return out({ error: "Invalid or revoked API key." }, 401);
  const { data: prof } = await admin.from("profiles").select("id,api_access").eq("id", k.owner).single();
  if (!prof || !(await canHaveKeys(prof))) return out({ error: "This key's plan no longer includes API access." }, 403);
  const { data: ok } = await admin.rpc("api_count", { k: k.id });
  if (!ok) return out({ error: `Daily limit of ${k.daily_limit} calls reached. It resets at midnight UTC.` }, 429);

  const resource = String(url.searchParams.get("resource") ?? body.resource ?? "");
  const city = String(url.searchParams.get("city") ?? body.city ?? "london").toLowerCase();
  if (!["london", "manchester"].includes(city)) return out({ error: "city must be london or manchester." }, 400);
  const meta = { source: "Terrayne (terrayne.co)", licence: "Terrayne data licence: see terrayne.co/terms.html. Credit Terrayne when you publish it." };
  if (resource === "usage") {
    const { data: u } = await admin.from("api_usage").select("n").eq("key_id", k.id).eq("day", new Date().toISOString().slice(0, 10)).maybeSingle();
    return out({ ...meta, calls_today: u?.n ?? 0, daily_limit: k.daily_limit });
  }
  if (resource === "index") {
    if (city !== "london") return out({ ...meta, data: await publicFile(`${city}/momentum.json`) });
    const { data } = await admin.from("snapshots").select("generated,data").order("generated", { ascending: false }).limit(1).maybeSingle();
    return data ? out({ ...meta, generated: data.generated, data: data.data }) : out({ error: "No snapshot yet." }, 503);
  }
  if (resource === "tiles") {
    const t = await privateFile(`tiles/${city}-tiles.json`);
    return t ? out({ ...meta, data: t }) : out({ error: "Tiles are not available right now." }, 503);
  }
  if (resource === "timeline") return out({ ...meta, data: await publicFile("timeline.json") });
  if (resource === "live") return out({ ...meta, data: await publicFile("live.json") });
  if (resource === "classma") return out({ ...meta, data: await publicFile("classma.json") });
  if (resource === "supply") {
    const { data } = await admin.storage.from("private-data").download("sites/supply.json");
    const pub = await publicFile("supply.json");
    return out({ ...meta, data: { ...((pub as Record<string, unknown>) ?? {}), districts: data ? JSON.parse(await data.text()).districts : undefined } });
  }
  return out({ error: "resource must be one of: index, tiles, timeline, live, classma, supply, usage." }, 400);
});
