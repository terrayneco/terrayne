/* Exact Momentum scores for map squares are paid data. The public data/tiles.json only holds each square's band; the exact
   score comes from the `score` Edge Function, which checks the visitor's plan, a bought report or the free postcode checks.
   tyScore.tile(T, key, opts): T is the public tiles document. A file that still carries scores (before the switch-over, or
   Manchester's until its private copy exists) is used as it is. opts: {pc, lat, lon, level:"full"|"basic", session}. */
(function () {
  async function token() {
    try { if (window.__tySB) { var s = await window.__tySB.auth.getSession(); if (s.data.session) return s.data.session.access_token; } } catch (e) {}
    try {
      for (var i = 0; i < localStorage.length; i++) {
        var k = localStorage.key(i);
        if (/^sb-.*-auth-token$/.test(k)) { var v = JSON.parse(localStorage.getItem(k)); if (v && v.access_token && (!v.expires_at || v.expires_at * 1000 > Date.now())) return v.access_token; }
      }
    } catch (e) {}
    return null;
  }
  async function get(opts) {
    var C = window.TERRAYNE || {};
    if (!C.supabaseUrl || !C.supabaseAnonKey) return { error: "offline" };
    try {
      var r = await fetch(C.supabaseUrl + "/functions/v1/score", { method: "POST",
        headers: { "Content-Type": "application/json", apikey: C.supabaseAnonKey, Authorization: "Bearer " + ((await token()) || C.supabaseAnonKey) },
        body: JSON.stringify(opts || {}) });
      var j = await r.json().catch(function () { return {}; });
      if (r.status === 429 || j.limited) return { limited: true };
      if (!r.ok || j.error) return { error: j.error || r.status };
      return j;
    } catch (e) { return { error: "network" }; }
  }
  async function tile(T, key, opts) {
    var t = T && T.tiles && T.tiles[key];
    if (!t) return { tile: null };
    if ("s" in t) return { tile: t };
    return get(opts);
  }
  var MID = [40, 57, 72, 86];
  /* A square's score for colouring the map: its band's representative score, never the exact one. */
  function shade(t) { return t ? ("b" in t ? MID[t.b] || 40 : (t.s >= 80 ? 86 : t.s >= 65 ? 72 : t.s >= 50 ? 57 : 40)) : 40; }
  window.tyScore = { get: get, tile: tile, shade: shade };
})();
