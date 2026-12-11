/* Terrayne site data: planning constraints, designations and public transport access for a London point.
   Reads data/site/<x>_<y>.json (built weekly by scripts/sitedata.py from planning.data.gov.uk, the London Datastore and TfL).
   tySite.get(lat, lon) -> facts; tySite.html(facts) -> panel HTML; tySite.render(el, lat, lon) appends the panel to el. */
(function () {
  var Z = 13, cache = {}, idx = null, grid, epc, base = (document.querySelector('script[src*="assets/site.js"]') || {}).src || "";
  base = base ? base.replace(/assets\/site\.js.*$/, "") : "/";
  function tile(lat, lon) { var n = Math.pow(2, Z), r = lat * Math.PI / 180; return [Math.floor((lon + 180) / 360 * n), Math.floor((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * n)]; }
  function J(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  function load(x, y) { var k = x + "_" + y; if (!(k in cache)) cache[k] = (idx && idx.tiles.indexOf(k) < 0) ? Promise.resolve(null) : J(base + "data/site/" + k + ".json"); return cache[k]; }
  function m(lat1, lon1, lat2, lon2) { var dy = (lat2 - lat1) * 111320, dx = (lon2 - lon1) * 111320 * Math.cos(lat1 * Math.PI / 180); return Math.sqrt(dx * dx + dy * dy); }
  function inRing(lon, lat, r) { var c = false; for (var i = 0, j = r.length - 1; i < r.length; j = i++) { var xi = r[i][0], yi = r[i][1], xj = r[j][0], yj = r[j][1]; if (((yi > lat) !== (yj > lat)) && (lon < (xj - xi) * (lat - yi) / (yj - yi) + xi)) c = !c; } return c; }
  function inPoly(lon, lat, rs) { if (!inRing(lon, lat, rs[0])) return false; for (var i = 1; i < rs.length; i++) if (inRing(lon, lat, rs[i])) return false; return true; }
  function tc(s) { s = String(s || ""); return s === s.toUpperCase() ? s.toLowerCase().replace(/(^|[\s'(-])([a-z])/g, function (a, b, c) { return b + c.toUpperCase(); }) : s; }
  function isRef(s) { s = String(s || "").trim(); return /\d{2,}[\/\-]/.test(s) || /^[\d\s.\-]+$/.test(s) || s.length < 3; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  async function get(lat, lon) {
    if (!idx) idx = await J(base + "data/site/index.json");
    if (grid === undefined) grid = await J(base + "data/grid.json");
    if (!idx) return null;
    var t = tile(lat, lon), ts = [], dLat = 0.0075, dLon = 0.0075 / Math.cos(lat * Math.PI / 180),
      a = tile(lat + dLat, lon - dLon), b = tile(lat - dLat, lon + dLon);
    for (var x = a[0]; x <= b[0]; x++) for (var y = a[1]; y <= b[1]; y++) ts.push(load(x, y));
    var all = (await Promise.all(ts)).filter(Boolean), here = (await load(t[0], t[1])) || {};
    var f = { inside: {}, lb: [], bf: [], sh: [], sc: [], ptal: null, generated: idx.generated, layers: idx.layers || {} };
    Object.keys((here.poly) || {}).forEach(function (k) {
      here.poly[k].forEach(function (o) { if (o.g.some(function (rs) { return inPoly(lon, lat, rs); })) (f.inside[k] = f.inside[k] || []).push(o); });
    });
    var best = 1e9;
    all.forEach(function (d) {
      ((d.pt || {}).lb || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 250) f.lb.push({ d: dd, g: p[2], n: p[3] }); });
      ((d.pt || {}).bf || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 800) f.bf.push({ d: dd, n: p[2], ha: p[3], homes: p[4], st: p[5] }); });
      ((d.pt || {}).sc || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 1000) f.sc.push({ d: dd, n: p[2], ph: p[3], of: p[4] }); });
      ((d.pt || {}).sh || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 800) f.sh.push({ d: dd, n: p[2], homes: p[3] }); });
      (d.ptal || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd < best) { best = dd; f.ptal = p[2]; } });
    });
    if (best > 150) f.ptal = null;
    if (grid && grid.substations) {
      f.grid = grid.substations.map(function (g) { return { d: m(lat, lon, g.lat, g.lon), s: g }; }).filter(function (o) { return o.s.d != null || o.s.rag; })
        .sort(function (a, b) { return a.d - b.d; }).slice(0, 2);
      f.gridDate = grid.generated;
    }
    f.lb.sort(function (a, b) { return a.d - b.d; }); f.bf.sort(function (a, b) { return a.d - b.d; }); f.sh.sort(function (a, b) { return a.d - b.d; }); f.sc.sort(function (a, b) { return a.d - b.d; });
    return f;
  }

  async function area(lat, lon) {
    try {
      var r = await fetch("https://api.postcodes.io/postcodes?lon=" + lon + "&lat=" + lat + "&radius=300&limit=1"), j = r.ok ? await r.json() : null, p = j && j.result && j.result[0];
      if (!p || !p.codes) return null;
      var lad = p.codes.admin_district, ls = p.codes.lsoa21 || p.codes.lsoa, d = await J(base + "data/area/" + lad + ".json");
      var a = d && (d[ls] || d[p.codes.lsoa]);
      if (epc === undefined) epc = await J(base + "data/epc.json");
      var sec = String(p.postcode || "").toUpperCase().slice(0, -2).trim(), e = epc && epc.sectors && epc.sectors[sec];
      if (!a && !e) return null;
      return Object.assign({ name: p.lsoa21 || p.lsoa || "", code: ls, epc: e ? Object.assign({ sector: sec }, e) : null, epcLondon: epc && epc.london }, a || {});
    } catch (e) { return null; }
  }
  function dec(v) { return v == null ? "–" : v + '<em>' + (v <= 2 ? "among the most deprived 20% in England" : v <= 4 ? "more deprived than average" : v <= 6 ? "around the middle" : v <= 8 ? "less deprived than average" : "among the least deprived 20%") + '</em>'; }
  function areaHtml(a, o) {
    if (!a) return "";
    var light = o && o.light, h = light ? '<div class="tysite light"><h2>The neighbourhood</h2><small style="color:#5a6475;font-size:11px;letter-spacing:.08em">SMALL AREA ' + esc(a.name) + '</small>'
      : '<div class="panel tysite" style="margin-top:18px"><small class="mono" style="color:#9fb0c8;font-size:11px">THE NEIGHBOURHOOD · SMALL AREA ' + esc(a.name).toUpperCase() + '</small>';
    h += '<div class="tys-g">';
    h += '<div class="tys-k"><span>Deprivation (1 = most deprived, 10 = least)</span><b>' + dec(a.imd) + '</b></div>';
    if (a.crime != null) h += '<div class="tys-k"><span>Crime (same scale)</span><b>' + dec(a.crime) + '</b></div>';
    if (a.env != null) h += '<div class="tys-k"><span>Living environment (housing quality, air, traffic)</span><b>' + dec(a.env) + '</b></div>';
    if (a.own != null) h += '<div class="tys-k"><span>Homes by tenure (Census 2021)</span><b>' + a.own + '% owned<em>' + a.prs + '% private rent · ' + a.social + '% social rent</em></b></div>';
    if (a.off != null) { var ch = a.off0 ? Math.round((a.off - a.off0) / a.off0 * 100) : null; h += '<div class="tys-k"><span>Office properties (VOA)</span><b>' + a.off + (ch != null ? '<em>' + (ch > 0 ? "+" : "") + ch + '% in ten years' + (ch <= -15 ? ', a sign of office-to-home conversion' : '') + '</em>' : '') + '</b></div>'; }
    if (a.shop != null) h += '<div class="tys-k"><span>Shops and industrial units (VOA)</span><b>' + a.shop + ' shops<em>' + (a.ind != null ? a.ind + ' industrial units' : '') + '</em></b></div>';
    if (a.epc && a.epc.n >= 5) { var lo = Math.round((a.epc.e + a.epc.fg) / a.epc.n * 100), L = a.epcLondon, ll = L ? Math.round((L.e + L.fg) / L.n * 100) : null;
      h += '<div class="tys-k' + (ll != null && lo >= ll + 5 ? ' on' : '') + '"><span>Commercial energy ratings (postcode sector ' + esc(a.epc.sector) + ')</span><b>' + lo + '% rated E or below<em>' + a.epc.n + ' commercial buildings certified in the last 5 years, ' + a.epc.fg + ' rated F or G' + (ll != null ? '; London ' + ll + '% E or below' : '') + '</em></b><i>F and G can’t be newly let and E is at risk as standards tighten, so these buildings are often refurbished, sold or converted.</i></div>'; }
    h += '</div><p class="note" style="margin-top:10px;font-size:12px">For the small census area (about 1,500 people) around this point. Sources: English Indices of Deprivation 2025 (MHCLG), Census 2021 (ONS via Nomis), VOA business rates property counts, commercial EPCs (MHCLG). Information, not advice.</p></div>';
    return h;
  }

  var PTAL = { "0": "very poor", "1a": "very poor", "1b": "very poor", "2": "poor", "3": "moderate", "4": "good", "5": "very good", "6a": "excellent", "6b": "excellent" };
  var ROWS = [
    ["ca", "Conservation area", "Extra design scrutiny; demolition needs consent."],
    ["a4", "Article 4 direction", "Some permitted development rights removed, often office-to-home (Class MA)."],
    ["fz", "Flood risk zone", "A flood risk assessment and sequential test are usually needed."],
    ["gb", "Green belt", "New building is refused except in very special circumstances."],
    ["sil", "Strategic Industrial Land", "Protected for industry; homes are usually refused."],
    ["caz", "Central Activities Zone", "Offices and central uses are protected."],
    ["oa", "Opportunity Area", "London Plan priority for growth and density."],
    ["hz", "Housing Zone", "GLA-backed area for accelerated housing delivery."],
    ["sm", "Scheduled monument", "Works need Historic England consent."],
    ["pg", "Registered park or garden", "Heritage setting is a planning consideration."],
    ["tpz", "Tree preservation zone", "Protected trees need consent to fell or prune."],
    ["aq", "Air quality management area", "An air quality assessment is usually needed."]
  ];

  function html(f, o) {
    if (!f) return "";
    o = o || {};
    var h = o.light ? '<div class="tysite light"><h2>Site constraints and designations</h2><small style="color:#5a6475;font-size:11px;letter-spacing:.08em">AT THE POSTCODE POINT</small>'
      : '<div class="panel tysite" style="margin-top:18px"><small class="mono" style="color:#9fb0c8;font-size:11px">SITE CONSTRAINTS AND DESIGNATIONS · AT THIS POINT</small>';
    h += '<div class="tys-g">';
    h += '<div class="tys-k"><span>Public transport access (PTAL)</span><b>' + (f.ptal ? esc(f.ptal) + ' <em>' + (PTAL[f.ptal] || "") + '</em>' : '–') + '</b></div>';
    var on = ROWS.filter(function (r) { return f.inside[r[0]]; }), off = ROWS.filter(function (r) { return !f.inside[r[0]]; });
    on.forEach(function (r) {
      var names = f.inside[r[0]].map(function (o) { return r[0] === "caz" ? "" : tc(o.n); }).filter(function (v, i, a) { return v && a.indexOf(v) === i; }).slice(0, 2).join(", ");
      h += '<div class="tys-k on"><span>' + esc(r[1]) + '</span><b>Yes' + (names && names !== r[1] ? ' <em>' + esc(names) + '</em>' : '') + '</b><i>' + esc(r[2]) + '</i></div>';
    });
    var lb50 = f.lb.filter(function (o) { return o.d <= 40; });
    h += '<div class="tys-k' + (lb50.length ? ' on' : '') + '"><span>Listed buildings</span><b>' + (lb50.length ? 'On or next to the site <em>' + esc(tc(lb50[0].n)) + (lb50[0].g ? ' · Grade ' + esc(lb50[0].g) : '') + '</em>' : f.lb.length ? f.lb.length + ' within 250 m <em>nearest ' + Math.round(f.lb[0].d) + ' m</em>' : 'None within 250 m') + '</b></div>';
    h += '<div class="tys-k"><span>Brownfield register sites</span><b>' + (f.bf.length ? f.bf.length + ' within 800 m' + ' <em>nearest ' + (f.bf[0].n && !isRef(f.bf[0].n) ? esc(tc(f.bf[0].n)) + ', ' : '') + Math.round(f.bf[0].d) + ' m' + (f.bf[0].homes ? ', up to ' + esc(f.bf[0].homes) + ' homes' : '') + '</em>' : 'None within 800 m') + '</b></div>';
    if (f.grid && f.grid.length) {
      var g0 = f.grid[0], hd = g0.s.d, low = (hd != null && hd < 5) || /red/i.test(g0.s.rag || "");
      h += '<div class="tys-k' + (low ? ' on' : '') + '"><span>Electricity network (nearest substation)</span><b>' + (hd != null ? hd + ' MVA spare for new demand' : esc(g0.s.rag || "–")) + (g0.s.rag ? ' · ' + esc(String(g0.s.rag).toLowerCase()) : '') +
        '<em>' + esc(tc(g0.s.n) || "Substation") + (g0.s.v ? ' · ' + esc(g0.s.v) : '') + ', ' + (g0.d < 1000 ? Math.round(g0.d) + ' m' : (g0.d / 1000).toFixed(1) + ' km') + '</em></b>' +
        (low ? '<i>Little spare capacity: a large scheme may need network reinforcement, which can take years.</i>' : '<i>UK Power Networks long-term development statement.</i>') + '</div>';
    }
    if (f.sc.length) {
      var pr = f.sc.filter(function (o) { return o.ph === "p"; }), se = f.sc.filter(function (o) { return o.ph === "s"; });
      h += '<div class="tys-k"><span>Schools within 1 km</span><b>' + pr.length + ' primary, ' + se.length + ' secondary<em>nearest: ' + esc(f.sc[0].n) + ', ' + Math.round(f.sc[0].d) + ' m' + (f.sc[0].of ? ' · Ofsted ' + esc(f.sc[0].of) : '') + '</em></b></div>';
    }
    if (f.sh.length) { var tot = f.sh.reduce(function (a, o) { return a + (+o.homes || 0); }, 0); h += '<div class="tys-k"><span>London Plan housing sites (SHLAA)</span><b>' + f.sh.length + ' within 800 m' + (tot ? ' <em>about ' + tot.toLocaleString("en-GB") + ' homes of capacity; nearest ' + (f.sh[0].n && !isRef(f.sh[0].n) ? esc(tc(f.sh[0].n)) + ', ' : '') + Math.round(f.sh[0].d) + ' m</em>' : '') + '</b></div>'; }
    h += '</div>';
    if (off.length) h += '<p class="tys-no">Not in: ' + off.map(function (r) { return esc(r[1].toLowerCase()); }).join(", ") + '.</p>';
    h += '<p class="note" style="margin-top:10px;font-size:12px">From council and government records on planning.data.gov.uk, GLA London Plan maps, the GLA 2026 housing land availability assessment and TfL PTAL (2015 grid), DfE school records and UK Power Networks, updated weekly (' + esc(f.generated || "") + '). Some councils’ records are incomplete, so check the council’s own map before relying on this. Information, not advice.</p></div>';
    return h;
  }

  function css() {
    if (document.getElementById("tysite-css")) return;
    var s = document.createElement("style"); s.id = "tysite-css";
    s.textContent = ".tys-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;margin-top:12px}" +
      ".tys-k{border:1px solid #24365a;border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:3px}" +
      ".tys-k span{font-size:12px;color:#9fb0c8}.tys-k b{font-size:15px;color:#fff;font-weight:600}" +
      ".tys-k b em{display:block;font-style:normal;font-weight:400;font-size:13px;color:#c9d3e3;margin-top:2px}" +
      ".tys-k i{font-style:normal;font-size:12px;color:#9fb0c8}.tys-k.on{border-color:var(--accent,#f5b544)}" +
      ".tys-no{font-size:13px;color:#9fb0c8;margin:12px 0 0}" +
      ".tysite.light .tys-k{border-color:#e2d9c6}.tysite.light .tys-k span,.tysite.light .tys-k i,.tysite.light .tys-no{color:#5a6475}" +
      ".tysite.light .tys-k b{color:#0e1a2e}.tysite.light .tys-k b em{color:#3c4658}.tysite.light .tys-k.on{border-color:#8a5a08}" +
      ".tysite.light{margin-top:26px}.tysite.light h2{font-size:17px;margin:0 0 4px}";
    document.head.appendChild(s);
  }

  async function render(el, lat, lon, o) {
    if (!el) return;
    try {
      var r = await Promise.all([get(lat, lon), area(lat, lon)]), f = r[0], a = r[1]; if (!f && !a) return; css();
      var d = document.createElement("div"); d.innerHTML = html(f, o) + areaHtml(a, o);
      while (d.firstChild) { if (o && o.before) el.insertBefore(d.firstChild, o.before); else el.appendChild(d.firstChild); }
    } catch (e) { }
  }
  window.tySite = { get: get, area: area, html: html, areaHtml: areaHtml, render: render, css: css };
})();
