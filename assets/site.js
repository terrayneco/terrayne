/* Terrayne site data: planning constraints, designations and public transport access for a London point.
   Reads data/site/<x>_<y>.json (built weekly by scripts/sitedata.py from planning.data.gov.uk, the London Datastore and TfL).
   tySite.get(lat, lon) -> facts; tySite.html(facts) -> panel HTML; tySite.render(el, lat, lon) appends the panel to el. */
(function () {
  var Z = 13, cache = {}, idx = null, grid, epc, bor, biz, nbs, base = (document.querySelector('script[src*="assets/site.js"]') || {}).src || "";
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
    var f = { inside: {}, lb: [], bf: [], sh: [], sc: [], har: [], sw: [], no2: null, ptal: null, generated: idx.generated, layers: idx.layers || {} };
    Object.keys((here.poly) || {}).forEach(function (k) {
      here.poly[k].forEach(function (o) { if (o.g.some(function (rs) { return inPoly(lon, lat, rs); })) (f.inside[k] = f.inside[k] || []).push(o); });
    });
    var best = 1e9, bestN = 1e9;
    all.forEach(function (d) {
      ((d.pt || {}).lb || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 250) f.lb.push({ d: dd, g: p[2], n: p[3] }); });
      ((d.pt || {}).bf || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 800) f.bf.push({ d: dd, n: p[2], ha: p[3], homes: p[4], st: p[5] }); });
      ((d.pt || {}).har || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 250) f.har.push({ d: dd, n: p[2] }); });
      ((d.pt || {}).sw || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 500) f.sw.push({ d: dd, k: p[2], date: p[3] }); });
      (d.no2 || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd < bestN) { bestN = dd; f.no2 = p[2]; } });
      ((d.pt || {}).sc || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 1000) f.sc.push({ d: dd, n: p[2], ph: p[3], of: p[4], pl: p[5], roll: p[6] }); });
      ((d.pt || {}).sh || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd <= 800) f.sh.push({ d: dd, n: p[2], homes: p[3] }); });
      (d.ptal || []).forEach(function (p) { var dd = m(lat, lon, p[0], p[1]); if (dd < best) { best = dd; f.ptal = p[2]; } });
    });
    if (best > 150) f.ptal = null;
    if (bestN > 300) f.no2 = null;
    if (grid && grid.substations) {
      f.grid = grid.substations.map(function (g) { return { d: m(lat, lon, g.lat, g.lon), s: g }; }).filter(function (o) { return o.s.d != null || o.s.rag; })
        .sort(function (a, b) { return a.d - b.d; }).slice(0, 2);
      f.gridDate = grid.generated;
    }
    try { // surface-water flood risk (Environment Agency RoFSW), 128 x 128 grid per tile, run-length encoded
      var sw = await J(base + "data/swf/" + t[0] + "_" + t[1] + ".json");
      if (sw && sw.r) {
        var N = sw.n, g = new Uint8Array(N * N), i = 0;
        for (var q = 0; q < sw.r.length; q += 2) { g.fill(sw.r[q], i, i + sw.r[q + 1]); i += sw.r[q + 1]; }
        var nn = Math.pow(2, Z), rr = lat * Math.PI / 180,
          fx = ((lon + 180) / 360 * nn - t[0]) * N, fy = ((1 - Math.log(Math.tan(rr) + 1 / Math.cos(rr)) / Math.PI) / 2 * nn - t[1]) * N,
          cx = Math.floor(fx), cy = Math.floor(fy), at = g[cy * N + cx] || 0, mh = 0, all = 0;
        for (var yy = cy - 2; yy <= cy + 2; yy++) for (var xx = cx - 2; xx <= cx + 2; xx++) if (xx >= 0 && yy >= 0 && xx < N && yy < N) { all++; if (g[yy * N + xx] >= 2) mh++; }
        f.swf = { at: at, share: all ? Math.round(mh / all * 100) : 0 };
      }
    } catch (e) { }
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
      if (bor === undefined) bor = await J(base + "data/borough.json");
      if (biz === undefined) biz = await J(base + "data/business.json");
      if (nbs === undefined) nbs = await J(base + "data/newbuild.json");
      var sec = String(p.postcode || "").toUpperCase().slice(0, -2).trim(), e = epc && epc.sectors && epc.sectors[sec];
      if (!a && !e && !(bor && bor.boroughs && bor.boroughs[lad])) return null;
      var bz = biz && biz.sectors && biz.sectors[sec], nb = nbs && nbs.sectors && nbs.sectors[sec];
      return Object.assign({ name: p.lsoa21 || p.lsoa || "", code: ls, epc: e ? Object.assign({ sector: sec }, e) : null, epcLondon: epc && epc.london,
        biz: bz ? { sector: sec, live: bz[0], n12: bz[1], p12: bz[2] } : null, bizLondon: biz && biz.london,
        nb: nb ? { sector: sec, n: nb[0], med: nb[1], rn: nb[2], rmed: nb[3], window: nbs.window } : null,
        bor: bor && bor.boroughs && bor.boroughs[lad] ? Object.assign({ code: lad }, bor.boroughs[lad]) : null, borLondon: bor && bor.london }, a || {});
    } catch (e) { return null; }
  }
  function dec(v) { return v == null ? "–" : v + '<em>' + (v <= 2 ? "among the most deprived 20% in England" : v <= 4 ? "more deprived than average" : v <= 6 ? "around the middle" : v <= 8 ? "less deprived than average" : "among the least deprived 20%") + '</em>'; }
  function areaHtml(a, o) {
    if (!a || (a.imd == null && a.own == null && a.off == null && !a.epc && !a.biz && !a.nb)) return "";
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
    if (a.biz && a.biz.live >= 10) { var gr = a.biz.p12 ? Math.round((a.biz.n12 - a.biz.p12) / a.biz.p12 * 100) : null;
      h += '<div class="tys-k"><span>New businesses (postcode sector ' + esc(a.biz.sector) + ')</span><b>' + a.biz.n12 + ' companies registered in the last year<em>' + (gr != null ? (gr > 0 ? '+' : '') + gr + '% on the year before · ' : '') + a.biz.live.toLocaleString("en-GB") + ' live companies here</em></b><i>Companies House; formation-agent addresses left out.</i></div>'; }
    if (a.nb && a.nb.n) { var gbp = function (v) { return v == null ? "–" : "£" + (v >= 1e6 ? (v / 1e6).toFixed(2) + "m" : Math.round(v / 1000) + "k"); },
        prem = a.nb.med && a.nb.rmed && a.nb.n >= 5 && a.nb.rn >= 10 ? Math.round((a.nb.med - a.nb.rmed) / a.nb.rmed * 100) : null;
      h += '<div class="tys-k"><span>New-build home sales (postcode sector ' + esc(a.nb.sector) + ')</span><b>' + a.nb.n + ' sold over two years, median ' + gbp(a.nb.med)
        + (prem != null ? '<em>' + (prem > 0 ? '+' : '') + prem + '% vs resales here (median ' + gbp(a.nb.rmed) + ')</em>' : '') + '</b>'
        + '<i>HM Land Registry, standard sales ' + esc(a.nb.window || '') + '. New-build sales are registered months after completion, so the latest six months are left out.</i></div>'; }
    h += '</div><p class="note" style="margin-top:10px;font-size:12px">For the small census area (about 1,500 people) around this point. Sources: English Indices of Deprivation 2025 (MHCLG), Census 2021 (ONS via Nomis), VOA business rates property counts, commercial EPCs (MHCLG), Companies House. Information, not advice.</p></div>';
    return h;
  }

  function borHtml(a, o) {
    var b = a && a.bor; if (!b) return "";
    var light = o && o.light, L = a.borLondon || {}, k = [];
    function money(v) { return "£" + Math.round(v).toLocaleString("en-GB"); }
    if (b.price) k.push(['Average home price (' + esc(b.price_month || "") + ')', money(b.price), (b.price_12m != null ? (b.price_12m > 0 ? '+' : '') + b.price_12m.toFixed(1) + '% in a year' : '') + (L.price ? ' · London ' + money(L.price) : '')]);
    if (b.new_price) k.push(['New-build average (' + esc(b.new_month || "") + ')', money(b.new_price), (b.new_sales != null ? b.new_sales + ' new-build sales that month' : '')]);
    if (b.land_res_ha) k.push(['Residential land value (MHCLG 2023)', money(b.land_res_ha) + ' per hectare', 'Official estimate for appraisal, with planning permission']);
    if (b.pop_now) { var pg = Math.round((b.pop_10y - b.pop_now) / b.pop_now * 1000) / 10; k.push(['Population, now and in 10 years (GLA)', b.pop_now.toLocaleString("en-GB") + ' → ' + b.pop_10y.toLocaleString("en-GB"), (pg > 0 ? '+' : '') + pg + '% expected']); }
    if (b.waiting_list != null) k.push(['Households on the housing waiting list', b.waiting_list.toLocaleString("en-GB"), 'Council register, ' + esc(b.waiting_year || "")]);
    if (b.vacant_long != null) k.push(['Long-term empty homes', b.vacant_long.toLocaleString("en-GB"), 'Empty 6+ months, ' + esc(b.vacant_year || "") + (b.vacant != null ? ' · ' + b.vacant.toLocaleString("en-GB") + ' empty in all' : '')]);
    if (L.bank_rate != null) k.push(['Bank of England Bank Rate', L.bank_rate + '%', 'A year ago ' + L.bank_rate_1y + '% · drives development finance costs']);
    if (!k.length) return "";
    var h = light ? '<div class="tysite light"><h2>The borough: ' + esc(b.name) + '</h2>' : '<div class="panel tysite" style="margin-top:18px"><small class="mono" style="color:#9fb0c8;font-size:11px">THE BOROUGH · ' + esc(b.name).toUpperCase() + '</small>';
    h += '<div class="tys-g">' + k.map(function (r) { return '<div class="tys-k"><span>' + r[0] + '</span><b>' + r[1] + (r[2] ? '<em>' + r[2] + '</em>' : '') + '</b></div>'; }).join("") + '</div>';
    var links = [];
    if (b.heat_zone_map) links.push('<a href="' + esc(/^https?:\/\//i.test(b.heat_zone_map || '') ? b.heat_zone_map : '#') + '" target="_blank" rel="noopener" style="color:var(--accent)">Heat network zone map</a> (new buildings in a zone may have to connect)');
    if (b.ifs) links.push('<a href="' + esc(/^https?:\/\//i.test(b.ifs || '') ? b.ifs : '#') + '" target="_blank" rel="noopener" style="color:var(--accent)">Infrastructure funding statement</a> (CIL and section 106 collected and spent)');
    if (links.length) h += '<p class="tys-no">' + links.join(' · ') + '</p>';
    h += '<p class="note" style="margin-top:10px;font-size:12px">Sources: HM Land Registry UK House Price Index, MHCLG land value estimates, vacant dwellings and housing statistics, GLA 2024 housing-led projections, Bank of England, DESNZ, planning.data.gov.uk. Information, not advice.</p></div>';
    return h;
  }

  var PTAL = { "0": "very poor", "1a": "very poor", "1b": "very poor", "2": "poor", "3": "moderate", "4": "good", "5": "very good", "6a": "excellent", "6b": "excellent" };
  var ROWS = [
    ["ca", "Conservation area", "Extra design scrutiny; demolition needs consent."],
    ["a4", "Article 4 direction", "Some permitted development rights removed, often office-to-home (Class MA)."],
    ["fz", "Flood risk zone", "A flood risk assessment and sequential test are usually needed."],
    ["gb", "Green belt", "New building is refused except in very special circumstances."],
    ["mol", "Metropolitan Open Land", "Protected like green belt: new building is refused except in very special circumstances."],
    ["pv", "Protected view", "Taller buildings must not harm the protected view."],
    ["lv", "LVMF protected vista", "Part of a London View Management Framework vista: tall buildings are tested against it."],
    ["lgs", "Local green space", "Protected from development like green belt."],
    ["sssi", "Site of Special Scientific Interest", "Nationally protected for wildlife or geology; Natural England must be consulted."],
    ["lnr", "Local nature reserve", "Protected for wildlife; development is resisted."],
    ["aw", "Ancient woodland", "Loss or damage is refused except in wholly exceptional cases."],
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
    if (f.swf) {
      var SWB = ["Very low or none", "Low", "Medium", "High"], sh = f.swf.share;
      h += '<div class="tys-k' + (f.swf.at >= 2 || sh >= 20 ? ' on' : '') + '"><span>Surface water flood risk</span><b>' + SWB[f.swf.at] + ' at the postcode point' + (sh >= 20 ? ' <em>medium or high across about ' + sh + '% of the land within 50 m</em>' : sh > 0 ? ' <em>some medium or high patches within 50 m</em>' : '') + '</b><i>Environment Agency surface water map: high is more than a 3.3% chance each year, medium 1% to 3.3%, low 0.1% to 1%. Indicative, not for a single property; councils may ask for a drainage strategy where it is medium or high.</i></div>';
    }
    h += '<div class="tys-k"><span>Public transport access (PTAL)</span><b>' + (f.ptal ? esc(f.ptal) + ' <em>' + (PTAL[f.ptal] || "") + '</em>' : '–') + '</b></div>';
    var on = ROWS.filter(function (r) { return f.inside[r[0]]; }), off = ROWS.filter(function (r) { var L = (f.layers || {})[r[0]]; return !f.inside[r[0]] && L && L.count > 0; });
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
    if (f.har.length) h += '<div class="tys-k on"><span>Heritage at risk</span><b>' + f.har.length + ' within 250 m<em>' + esc(tc(f.har[0].n)) + ', ' + Math.round(f.har[0].d) + ' m</em></b><i>On Historic England’s at-risk register: its setting gets extra scrutiny.</i></div>';
    if (f.no2 != null) h += '<div class="tys-k' + (f.no2 > 40 ? ' on' : '') + '"><span>Air quality (NO₂, annual mean)</span><b>' + f.no2 + ' µg/m³<em>' + (f.no2 > 40 ? 'above the legal limit of 40' : f.no2 > 30 ? 'below the legal limit of 40, above WHO guidance' : 'below the legal limit of 40') + '</em></b><i>GLA projection for 2025.</i></div>';
    if (f.sw.length) { var c = { s: 0, h: 0, c: 0, k: 0, p: 0 }; f.sw.forEach(function (o) { c[o.k] = (c[o.k] || 0) + 1; });
      var parts = [c.s ? c.s + ' scaffolding' : '', c.h ? c.h + ' hoarding' : '', c.c ? c.c + ' crane' : '', c.k ? c.k + ' site compound' : '', c.p ? c.p + ' skip' : ''].filter(Boolean);
      h += '<div class="tys-k"><span>Building work on the street (last 3 months, within 500 m)</span><b>' + f.sw.length + ' licences<em>' + parts.join(' · ') + '</em></b><i>Highway licences from DfT Street Manager: a live sign of construction and refurbishment.</i></div>'; }
    if (f.sc.length) {
      var pr = f.sc.filter(function (o) { return o.ph === "p"; }), se = f.sc.filter(function (o) { return o.ph === "s"; });
      h += '<div class="tys-k"><span>Schools within 1 km</span><b>' + pr.length + ' primary, ' + se.length + ' secondary<em>nearest: ' + esc(f.sc[0].n) + ', ' + Math.round(f.sc[0].d) + ' m' + (f.sc[0].of ? ' · Ofsted ' + esc(f.sc[0].of) : '') + '</em></b></div>';
      var cap = function (L) { var pl = 0, ro = 0, k = 0; L.forEach(function (o) { if (o.pl > 0 && o.roll != null) { pl += o.pl; ro += o.roll; k++; } }); return k ? { pl: pl, sp: pl - ro, k: k } : null; },
        cp = cap(pr), cs = cap(se), pc = function (c) { return c.sp >= 0 ? c.sp.toLocaleString("en-GB") + ' spare places (' + Math.round(c.sp / c.pl * 100) + '% of ' + c.pl.toLocaleString("en-GB") + ')' : 'over capacity by ' + (-c.sp).toLocaleString("en-GB") + ' pupils'; };
      if (cp || cs) h += '<div class="tys-k' + ((cp && cp.sp < 0.02 * cp.pl) || (cs && cs.sp < 0.02 * cs.pl) ? ' on' : '') + '"><span>School places within 1 km</span><b>' + (cp ? 'Primary: ' + pc(cp) : '') + (cp && cs ? '<br>' : '') + (cs ? 'Secondary: ' + pc(cs) : '') + '</b><i>DfE school capacity survey, latest year. Few spare places can mean a bigger education contribution in a section 106 agreement.</i></div>';
    }
    if (f.sh.length) { var tot = f.sh.reduce(function (a, o) { return a + (+o.homes || 0); }, 0); h += '<div class="tys-k"><span>London Plan housing sites (SHLAA)</span><b>' + f.sh.length + ' within 800 m' + (tot ? ' <em>about ' + tot.toLocaleString("en-GB") + ' homes of capacity; nearest ' + (f.sh[0].n && !isRef(f.sh[0].n) ? esc(tc(f.sh[0].n)) + ', ' : '') + Math.round(f.sh[0].d) + ' m</em>' : '') + '</b></div>'; }
    h += '</div>';
    if (off.length) h += '<p class="tys-no">Not in: ' + off.map(function (r) { return esc(r[1].toLowerCase().replace("lvmf", "LVMF")); }).join(", ") + '.</p>';
    h += '<p class="note" style="margin-top:10px;font-size:12px">From council and government records on planning.data.gov.uk, GLA London Plan maps, the GLA 2026 housing land availability assessment and TfL PTAL (2015 grid), DfE school records, UK Power Networks, Historic England, Natural England, GLA air quality and DfT Street Manager, updated weekly (' + esc(f.generated || "") + '). Some councils’ records are incomplete, so check the council’s own map before relying on this. Information, not advice.</p></div>';
    return h;
  }

  function css() {
    if (document.getElementById("tysite-css")) return;
    var s = document.createElement("style"); s.id = "tysite-css";
    s.textContent = ".tys-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px;margin-top:12px}" +
      ".tys-k{border:1px solid #24365a;border-radius:10px;padding:10px 12px;display:flex;flex-direction:column;gap:3px}" +
      ".tys-k span{font-size:12px;color:#9fb0c8}.tys-k b{font-size:15px;color:#fff;font-weight:600}" +
      ".tys-k b em{display:block;font-style:normal;font-weight:400;font-size:13px;color:#c9d3e3;margin-top:2px}" +
      ".tys-k i{font-style:normal;font-size:12px;color:#9fb0c8}.tys-k.on{border-color:var(--accent,#F5B544)}" +
      ".tys-no{font-size:13px;color:#9fb0c8;margin:12px 0 0}" +
      ".tysite.light .tys-k{border-color:#e2d9c6}.tysite.light .tys-k span,.tysite.light .tys-k i,.tysite.light .tys-no{color:#5a6475}" +
      ".tysite.light .tys-k b{color:#0e1a2e}.tysite.light .tys-k b em{color:#3c4658}.tysite.light .tys-k.on{border-color:#8A5A08}" +
      ".tysite.light{margin-top:26px}.tysite.light h2{font-size:17px;margin:0 0 4px}";
    document.head.appendChild(s);
  }

  async function render(el, lat, lon, o) {
    if (!el) return;
    try {
      var r = await Promise.all([get(lat, lon), area(lat, lon)]), f = r[0], a = r[1]; if (!f && !a) return; css();
      var d = document.createElement("div"); d.innerHTML = html(f, o) + areaHtml(a, o) + borHtml(a, o);
      while (d.firstChild) { if (o && o.before) el.insertBefore(d.firstChild, o.before); else el.appendChild(d.firstChild); }
    } catch (e) { }
  }
  window.tySite = { get: get, area: area, html: html, areaHtml: areaHtml, borHtml: borHtml, render: render, css: css };
})();
