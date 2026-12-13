/* Terrayne Monitor (Team): a loan book on top of saved places.
   account.html calls tyMonitor(places, isTeam) after the saved-places pane renders. With Early Warning
   (supabase/2026-12-early-warning.sql) each site also carries finish, planning_ref, borrower and company_number, and the
   morning check (scripts/early_warning.py) is read from site_checks and site_warnings. Each place can carry
   homes, stage, tall, loan and rate (supabase/2026-12-monitor.sql); the grade and timeline are worked out here
   from /data/timeline.json with the same method as the /timeline/ calculator, and grade changes are saved. */
(function () {
  var T = null;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] }) }
  function gbp(x) { return "£" + (x >= 10000 ? Math.round(x / 1000) * 1000 : Math.round(x)).toLocaleString("en-GB") }
  function bandOf(h) { return h < 50 ? "10-49" : h < 150 ? "50-149" : h < 500 ? "150-499" : "500+" }
  function boroughName(d) { if (!d) return null; return d.replace(/ and /g, " & ").replace(/ upon Thames$/, "").replace(/^City of Westminster$/, "Westminster") }
  function pick(stage, b, bd, tall) {
    var B = T.boroughs[b], g = null;
    if (B && B.bands && B.bands[bd] && B.bands[bd][stage] && B.bands[bd][stage].n >= 8) g = B.bands[bd][stage];
    else if (B && B[stage] && B[stage].n >= 10) g = B[stage];
    else if (T.bands[bd] && T.bands[bd][stage] && T.bands[bd][stage].n >= 8) g = T.bands[bd][stage];
    else g = T.london[stage];
    if (tall && T.tall && T.tall.tall && T.tall.tall[stage] && T.tall.tall[stage].n >= 8 && T.tall.tall[stage].p50 > g.p50) g = T.tall.tall[stage];
    return g;
  }
  function cal(g) { var C = (T && T.calibration) || {}, f = C.p50_factor || 1, k = C.spread_factor || 1; return { p50: g.p50 * f, p90: f * (g.p50 + k * (g.p90 - g.p50)), n: g.n } }
  /* Same method as /timeline/: typical = sum of stage P50s; worst = P50 + root-sum-square of (P90 − P50). */
  function calc(x) {
    if (!T || !x.homes || !x.stage) return null;
    var b = x.borough, bd = bandOf(x.homes), skip = { pre: 0, approved: 1, building: 3 }[x.stage], P = 0, V = 0, L50 = 0, LV = 0;
    [["planning", 0], ["prestart", 1], ["build", 3]].forEach(function (s) {
      if (s[1] < skip) return;
      var g = cal(pick(s[0], b, bd, x.tall)), h = (s[0] === "build" && x.stage === "building") ? .5 : 1;
      P += g.p50 * h; V += Math.pow((g.p90 - g.p50) * h, 2);
      var l = cal((T.bands[bd] && T.bands[bd][s[0]] && T.bands[bd][s[0]].n >= 8) ? T.bands[bd][s[0]] : T.london[s[0]]);
      L50 += l.p50 * h; LV += Math.pow((l.p90 - l.p50) * h, 2);
    });
    var P90 = P + Math.sqrt(V), L90 = L50 + Math.sqrt(LV), r = L90 ? P90 / L90 : 1, gi = r <= 0.92 ? 0 : r <= 1.08 ? 1 : r <= 1.3 ? 2 : 3;
    var B = T.boroughs[b], sr = B && B.start_rate_3y, Ls = T.london.start_rate_3y;
    if (x.stage !== "building" && sr != null && Ls != null && sr < Ls - 0.1) gi = Math.min(3, gi + 1);
    var cost = (+x.loan || 0) * (+x.rate || 0) / 100 / 12;
    return { grade: "ABCD"[gi], m50: Math.round(P / 30.44), m90: Math.round(P90 / 30.44), cost: cost, slip: cost * (P90 - P) / 30.44 };
  }
  var GC = { A: "#3ddc97", B: "#D8C9A3", C: "#F5B544", D: "#ff8a7a" };
  function csvParse(t) {
    t = t.replace(/^\ufeff/, "");
    var first = t.split(/\r?\n/)[0] || "", D = first.indexOf(",") < 0 && first.indexOf(";") >= 0 ? ";" : first.indexOf(",") < 0 && first.indexOf("\t") >= 0 ? "\t" : ",";
    var rows = [], row = [], f = "", q = false;
    for (var i = 0; i < t.length; i++) {
      var c = t[i];
      if (q) { if (c === '"') { if (t[i + 1] === '"') { f += '"'; i++ } else q = false } else f += c }
      else if (c === '"') q = true; else if (c === D) { row.push(f); f = "" } else if (c === "\n" || c === "\r") { if (c === "\r" && t[i + 1] === "\n") i++; row.push(f); rows.push(row); row = []; f = "" } else f += c;
    }
    if (f || row.length) { row.push(f); rows.push(row) }
    return rows.filter(function (r) { return r.some(function (c) { return c.trim() }) });
  }
  function dl(name, rows) {
    var t = rows.map(function (r) { return r.map(function (c) { c = String(c == null ? "" : c); return /[",\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c }).join(",") }).join("\n");
    var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([t], { type: "text/csv" })); a.download = name; a.click();
  }
  async function lookup(pcs) {
    var out = {};
    for (var i = 0; i < pcs.length; i += 100) {
      var r = await fetch("https://api.postcodes.io/postcodes", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ postcodes: pcs.slice(i, i + 100) }) }).then(function (r) { return r.ok ? r.json() : null }).catch(function () { return null });
      ((r && r.result) || []).forEach(function (x) { if (x.result) out[x.query.toUpperCase().replace(/\s+/g, "")] = x.result });
    }
    return out;
  }
  var LV = ["act", "watch", "info", "good"], LC = { act: "#ff8a7a", watch: "#F5B544", info: "#8FA3C4", good: "#3ddc97" }, LN = { act: "Act", watch: "Watch", info: "Note", good: "Good" };
  function coNum(v) { v = String(v || "").trim().toUpperCase().replace(/\s+/g, ""); if (!v) return null; if (/^\d{1,8}$/.test(v)) v = ("00000000" + v).slice(-8); return /^[A-Z0-9]{8}$/.test(v) ? v : null }
  function finishOf(v) { v = String(v || "").trim(); var m; if ((m = v.match(/^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?$/))) return m[1] + "-" + ("0" + m[2]).slice(-2) + "-" + (m[3] ? ("0" + m[3]).slice(-2) : "28"); if ((m = v.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/))) return m[3] + "-" + ("0" + m[2]).slice(-2) + "-" + ("0" + m[1]).slice(-2); if ((m = v.match(/^(\d{1,2})\/(\d{4})$/))) return m[2] + "-" + ("0" + m[1]).slice(-2) + "-28"; return null }
  var LAST = null;
  function say(t, ok) { LAST = [t, ok]; var m = document.getElementById("mon-msg"); if (!m) return; m.textContent = t || ""; m.className = "msg" + (t ? " on " + (ok ? "ok" : "err") : "") }
  window.tyMonitor = async function (places, team, ctx) {
    ctx = ctx || {};
    var host = document.getElementById("pl-body"); if (!host) return;
    var box = document.createElement("div"); box.className = "card"; box.id = "mon"; box.style.marginBottom = "16px";
    host.insertBefore(box, host.firstChild);
    if (!team) {
      box.innerHTML = '<span class="pill">Team</span><h3 style="margin-top:10px">Monitor and Early Warning: your whole loan book on one screen</h3><p class="note" style="margin:0 0 12px">Team adds deal details to every saved place and shows each site’s Terrayne Grade, expected finish and delay cost. Early Warning checks every site and borrower each morning, emails what changed and builds a portfolio PDF.</p><a class="btn" href="#billing">See Team</a>';
      return;
    }
    if (!T) T = await fetch("/data/timeline.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : null }).catch(function () { return null });
    var sb = ctx.sb, has = !places.length || ("homes" in places[0]);
    // fill missing boroughs once
    var need = places.filter(function (p) { return has && !p.borough });
    if (need.length) {
      var g = await lookup(need.map(function (p) { return p.postcode }));
      for (var i = 0; i < need.length; i++) { var r = g[need[i].postcode.toUpperCase().replace(/\s+/g, "")]; if (r) { need[i].borough = boroughName(r.admin_district); await sb.from("saved_places").update({ borough: need[i].borough }).eq("id", need[i].id) } }
    }
    var today = new Date().toISOString().slice(0, 10), rows = [];
    for (var k = 0; k < places.length; k++) {
      var p = places[k], c = has ? calc(p) : null;
      if (c && c.grade !== p.grade) { var upd = { grade: c.grade, grade_prev: p.grade || null, grade_at: today }; await sb.from("saved_places").update(upd).eq("id", p.id); p.grade_prev = p.grade; p.grade = c.grade; p.grade_at = today }
      rows.push([p, c]);
    }
    var book = rows.reduce(function (s, r) { return s + (+r[0].loan || 0) }, 0), atrisk = rows.filter(function (r) { return r[1] && (r[1].grade === "C" || r[1].grade === "D") }).length;
    /* Early Warning (supabase/2026-12-early-warning.sql; written each morning by scripts/early_warning.py) */
    var ew = has && (!places.length || ("company_number" in places[0])), CK = {}, WN = {}, lastCk = null;
    if (ew && places.length) {
      var ids = places.map(function (p) { return p.id });
      var qa = await sb.from("site_checks").select("*").in("place_id", ids), qb = await sb.from("site_warnings").select("*").in("place_id", ids).is("cleared_at", null);
      if (qa.error || qb.error) ew = false;
      ((qa.data) || []).forEach(function (c) { CK[c.place_id] = c; if (!lastCk || c.checked_at > lastCk) lastCk = c.checked_at });
      ((qb.data) || []).forEach(function (w) { (WN[w.place_id] = WN[w.place_id] || []).push(w) });
      Object.keys(WN).forEach(function (k) { WN[k].sort(function (a, b) { return LV.indexOf(a.level) - LV.indexOf(b.level) || String(b.dated || "").localeCompare(String(a.dated || "")) }) });
    }
    var nAct = 0, nWatch = 0, expo = 0, exHigh = 0;
    places.forEach(function (p) { var w = WN[p.id] || [], a = w.some(function (x) { return x.level === "act" }), v = w.some(function (x) { return x.level === "watch" }); if (a) nAct++; else if (v) nWatch++; if (a || v) expo += (+p.loan || 0); var c = CK[p.id]; if (c && c.exit && (c.exit.band === "high" || c.exit.band === "very high")) exHigh++ });
    var ewSum = !ew ? (has && places.length ? '<p class="note" style="margin:10px 0 0">Early Warning needs a one-off database update (supabase/2026-12-early-warning.sql). Ask your administrator.</p>' : '') :
      '<div style="margin:14px 0 0;padding:12px 14px;border:1px solid rgba(245,181,68,.35);border-radius:12px;background:rgba(245,181,68,.05);display:flex;gap:14px;flex-wrap:wrap;align-items:center;justify-content:space-between"><div><b>Early Warning</b> <span class="note">' + (lastCk ? 'checked ' + new Date(lastCk).toLocaleDateString("en-GB", { day: "numeric", month: "short" }) : 'every site is checked each morning; new sites appear after the next check') + '</span><div style="margin-top:4px">' +
      '<b style="color:#ff8a7a">' + nAct + ' to act on</b> · <b style="color:#F5B544">' + nWatch + ' to watch</b>' + (expo ? ' · ' + gbp(expo) + ' lent on them' : '') + (exHigh ? ' · ' + exHigh + ' with high exit pressure (beta)' : '') + '</div></div>' +
      '<a class="btn sm" href="/early-warning/report/" target="_blank" rel="noopener">Portfolio report (PDF)</a></div>';
    function stressRun(k) {
      var now = Date.now(), MO = 30.44 * 864e5, BAND = ["low", "moderate", "high", "very high"], out = [], tot = 0, late = 0, lateLoan = 0, exN = 0, exLoan = 0;
      rows.forEach(function (r) {
        var p = r[0], c = r[1]; if (!c) return;
        var add = k === "6" ? 6 : k === "12" ? 12 : k === "worst" ? Math.max(0, (c.m90 || 0) - (c.m50 || 0)) : 0;
        var cost = add * (c.cost || 0), loan = +p.loan || 0, fin = p.finish ? Date.parse(p.finish) : null;
        var end = now + ((c.m50 || 0) + add) * MO, after = fin ? end > fin : null, ex = (CK[p.id] || {}).exit, exB = null;
        if (k === "exit" && ex && ex.band) { exB = BAND[Math.min(3, BAND.indexOf(ex.band) + 1)]; if (exB === "high" || exB === "very high") { exN++; exLoan += loan } }
        tot += cost; if (after) { late++; lateLoan += loan }
        out.push({ p: p, add: add, cost: cost, after: after, end: end, exB: exB, exA: ex && ex.band });
      });
      var el = box.querySelector("#mon-st-out"); if (!el) return;
      if (k === "exit") {
        out.sort(function (a, b) { return (+b.p.loan || 0) - (+a.p.loan || 0) });
        var hit = out.filter(function (o) { return o.exB === "high" || o.exB === "very high" });
        el.innerHTML = '<p style="margin:10px 0 6px"><b>' + exN + ' of ' + out.length + ' sites</b> would face high or very high exit pressure (beta), with <b>' + gbp(exLoan) + '</b> lent on them' + (book ? ' (' + Math.round(exLoan / book * 100) + '% of the book)' : '') + '.</p>' +
          (hit.length ? '<div style="overflow-x:auto"><table><thead><tr><th>Site</th><th>Loan</th><th>Exit pressure now</th><th>One band higher</th></tr></thead><tbody>' + hit.slice(0, 8).map(function (o) { return '<tr><td>' + esc(o.p.label || o.p.postcode) + '</td><td style="font-family:var(--mono)">' + gbp(+o.p.loan || 0) + '</td><td>' + esc(o.exA || "–") + '</td><td><b>' + esc(o.exB) + '</b></td></tr>' }).join("") + '</tbody></table></div>' : '') +
          '<p class="note">Uses each site’s exit pressure from Early Warning (beta). Sites without an exit read aren’t counted.</p>';
        return;
      }
      out.sort(function (a, b) { return b.cost - a.cost });
      el.innerHTML = '<p style="margin:10px 0 6px">Extra interest across the book: <b>' + gbp(tot) + '</b>' + (book ? ' (' + (tot / book * 100).toFixed(1) + '% of ' + gbp(book) + ' lent)' : '') + '. ' +
        (out.some(function (o) { return o.after != null }) ? '<b>' + late + '</b> site' + (late === 1 ? '' : 's') + ' would finish after your finish date (' + gbp(lateLoan) + ' lent).' : 'Add your finish dates to see which sites would run past them.') + '</p>' +
        '<div style="overflow-x:auto"><table><thead><tr><th>Most exposed</th><th>Loan</th><th>Extra months</th><th>Extra interest</th><th>Finish</th></tr></thead><tbody>' +
        out.slice(0, 8).map(function (o) { return '<tr><td>' + esc(o.p.label || o.p.postcode) + '</td><td style="font-family:var(--mono)">' + gbp(+o.p.loan || 0) + '</td><td style="font-family:var(--mono)">' + o.add + '</td><td style="font-family:var(--mono)">' + gbp(o.cost) + '</td><td>' + new Date(o.end).toLocaleDateString("en-GB", { month: "short", year: "numeric" }) + (o.after ? ' <b style="color:#ff8a7a">after yours</b>' : o.after === false ? ' <span style="color:#3ddc97">before yours</span>' : '') + '</td></tr>' }).join("") +
        '</tbody></table></div><p class="note">Extra interest = extra months × each loan’s monthly interest (loan × rate). ' + (k === "worst" ? 'Worst case = each site’s Terrayne worst-case finish instead of its typical finish.' : 'Applies the same delay to every site.') + ' Illustration from Terrayne’s own figures, not a forecast of losses.</p>';
    }
    function ewCell(p) {
      var w = WN[p.id] || [], k = CK[p.id];
      if (!k && !w.length) return '<span class="note">Next check</span>';
      var a = w.filter(function (x) { return x.level === "act" }).length, v = w.filter(function (x) { return x.level === "watch" }).length;
      var top = w[0] && (w[0].level === "act" || w[0].level === "watch") ? '<div class="note" style="max-width:260px">' + esc(w[0].title) + '</div>' : '';
      return (a ? '<b style="color:#ff8a7a">' + a + ' act</b> ' : '') + (v ? '<b style="color:#F5B544">' + v + ' watch</b>' : '') + (!a && !v ? '<span style="color:#3ddc97">Nothing to flag</span>' : '') + top;
    }
    function ewDetail(p) {
      var w = WN[p.id] || [], k = CK[p.id] || {}, m = k.match, pr = k.programme, bo = k.borrower, ex = k.exit, h = '';
      if (m) h += '<p style="margin:0 0 8px"><b>Permission</b>: ' + esc(m.site || "") + ' · ref <span style="font-family:var(--mono)">' + esc(m.ref) + '</span> (' + esc(m.lpa) + ') · ' + esc(m.homes) + ' homes · decided ' + esc(m.decision) + ' · ' + (m.complete ? 'completed ' + esc(m.complete) : m.start ? 'start recorded ' + esc(m.start) : 'no start recorded, ' + (m.expiry_src === "recorded" ? "recorded" : "estimated") + ' expiry ' + esc(m.expiry)) + ' <span class="note">(' + esc({ exact: "matched by your reference", strong: "strong match", likely: "likely match", possible: "possible match, add the reference" }[m.confidence] || m.confidence) + (m.distance_m ? ', ' + m.distance_m + ' m' : '') + ')</span></p>';
      else h += '<p class="note" style="margin:0 0 8px">No approved scheme of 10+ homes found within 200 m. Add the planning reference to the deal to check it.</p>';
      var rd = m && m.readiness;
      if (rd) h += '<p style="margin:0 0 8px"><b>Readiness</b>: ' + esc(rd.label) + (rd.discharges ? ' · ' + rd.discharges + ' condition discharge' + (rd.discharges > 1 ? 's' : '') + ' (' + rd.approved + ' approved' + (rd.refused ? ', ' + rd.refused + ' refused' : '') + (rd.pending ? ', ' + rd.pending + ' pending' : '') + ')' : '') + (rd.pre ? ' · ' + rd.pre + ' pre-start conditions in the permission' : '') + (rd.s106 ? ' · section 106 agreement' : '') + ' · <a href="/readiness/?ref=' + encodeURIComponent(m.ref) + '" target="_blank" rel="noopener">full readiness →</a></p>';
      if (pr) h += '<p style="margin:0 0 8px"><b>Terrayne finish</b>: expected ' + esc(pr.exp.slice(0, 7)) + ', worst case ' + esc(pr.worst.slice(0, 7)) + (p.finish ? ' · yours ' + esc(p.finish.slice(0, 7)) : '') + '</p>';
      if (bo && bo.name) h += '<p style="margin:0 0 8px"><b>Borrower</b>: <a href="' + esc(bo.url) + '" target="_blank" rel="noopener">' + esc(bo.name) + '</a> · ' + esc(bo.status || "") + (bo.charges ? ' · ' + bo.charges.outstanding + ' of ' + bo.charges.total + ' charges outstanding' : '') + '</p>';
      if (ex && ex.band) h += '<p style="margin:0 0 8px"><b>Exit pressure (beta)</b>: ' + esc(ex.band) + ' · ' + Number(ex.competing).toLocaleString("en-GB") + ' competing for-sale homes within 1.5 km around ' + esc(String(ex.finish).slice(0, 7)) + ', against about ' + Number(ex.sold_per_year).toLocaleString("en-GB") + ' new-build sales a year' + (ex.named && ex.named.length ? '. Largest: ' + ex.named.slice(0, 3).map(function (n) { return esc(n.site || n.ref) + ' (' + n.sale + ')' }).join(", ") : '') + ' · <a href="/exit/" target="_blank" rel="noopener">how it works</a></p>';
      h += w.length ? w.map(function (x) { return '<div style="border-top:1px solid var(--line);padding:8px 0"><b style="color:' + LC[x.level] + ';font-size:11px;letter-spacing:.08em;text-transform:uppercase;margin-right:6px">' + LN[x.level] + '</b><b>' + esc(x.title) + '</b>' + (x.detail ? '<div class="note" style="margin-top:2px">' + esc(x.detail) + '</div>' : '') + '<div class="note">' + esc(x.source || "") + (x.dated ? ' · ' + esc(x.dated) : '') + ' · first seen ' + esc(String(x.first_seen).slice(0, 10)) + (x.url ? ' · <a href="' + esc(x.url) + '" target="_blank" rel="noopener">source →</a>' : '') + '</div></div>' }).join("") : '<p class="note">Nothing flagged.</p>';
      return h + '<p class="note" style="margin:8px 0 0">No start recorded doesn’t mean not started; a charge at Companies House may not relate to this site. Information, not advice.</p>';
    }
    box.innerHTML = '<div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center"><div><h3 style="margin:0">Monitor · your loan book</h3><p class="note" style="margin:4px 0 0">' + rows.length + ' sites' + (book ? ' · ' + gbp(book) + ' lent' : '') + ' · ' + atrisk + ' graded C or D. Grades and timelines use the <a href="/timeline/" target="_blank" rel="noopener">Timeline</a> method. Information, not advice.</p></div>' +
      '<div class="mon-act" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"><span style="position:relative;display:inline-flex;overflow:hidden;border-radius:8px"><span class="btn ghost sm" id="mon-up" style="pointer-events:none">Upload CSV</span><input type="file" id="mon-csv" accept=".csv,text/csv,text/plain,application/vnd.ms-excel" title="Upload CSV" aria-label="Upload CSV" style="position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;font-size:40px"></span><button type="button" class="btn ghost sm" id="mon-paste">Paste rows</button><button type="button" class="btn ghost sm" id="mon-exp">Export CSV</button><a class="btn ghost sm" href="data:text/csv;charset=utf-8,' + encodeURIComponent("label,postcode,homes,stage,tall,loan,rate,finish,planning_ref,borrower,company_number\nPlot 1 High St,CR0 1LF,120,approved,no,8000000,9.5,2029-06,22/01234/FUL,Example Homes Ltd,01234567\n") + '" download="terrayne-monitor-template.csv">Template</a></div></div><div class="msg" id="mon-msg" style="margin:16px 0 0"></div>' + ewSum +
      (has ? '' : '<p class="note">Deal details need a one-off database update (supabase/2026-12-monitor.sql). Ask your administrator.</p>') +
      (rows.length ? '<div class="tw" style="margin-top:12px"><table><thead><tr><th>Site</th><th>Deal</th><th>Grade</th><th>Finish, typical / worst</th><th>Delay cost / month</th>' + (ew ? '<th>Early Warning</th>' : '') + '<th></th></tr></thead><tbody>' + rows.map(function (r) {
        var p = r[0], c = r[1], ch = (p.grade_prev && p.grade_prev !== p.grade) ? ' <span class="note" style="color:' + ("ABCD".indexOf(p.grade) > "ABCD".indexOf(p.grade_prev) ? "#ff8a7a" : "#3ddc97") + '">' + ("ABCD".indexOf(p.grade) > "ABCD".indexOf(p.grade_prev) ? "▼" : "▲") + ' from ' + esc(p.grade_prev) + '</span>' : '';
        return '<tr><td><b>' + esc(p.label || p.postcode) + '</b><div class="note">' + esc(p.postcode) + (p.borough ? ' · ' + esc(p.borough) : '') + '</div></td>' +
          '<td>' + (p.homes ? p.homes + ' homes · ' + ({ pre: "awaiting decision", approved: "approved", building: "building" }[p.stage] || "–") + (p.tall ? ' · tall' : '') + (p.loan ? '<div class="note">' + gbp(+p.loan) + (p.rate ? ' at ' + p.rate + '%' : '') + '</div>' : '') : '<span class="note">Add details</span>') + '</td>' +
          '<td>' + (c ? '<b style="font-family:var(--mono);color:' + GC[c.grade] + '">' + c.grade + '</b>' + ch : '–') + '</td>' +
          '<td style="font-family:var(--mono)">' + (c ? c.m50 + ' / ' + c.m90 + ' mo' : '–') + '</td>' +
          '<td style="font-family:var(--mono)">' + (c && c.cost ? gbp(c.cost) : '–') + '</td>' +
          (ew ? '<td>' + ewCell(p) + '</td>' : '') +
          '<td style="text-align:right;white-space:nowrap">' + (ew && (WN[p.id] || CK[p.id]) ? '<button class="btn ghost sm" data-ew="' + p.id + '">Warnings</button> ' : '') + '<button class="btn ghost sm" data-ed="' + p.id + '">Details</button></td></tr>';
      }).join("") + '</tbody></table></div>' +
      '<div style="margin:16px 0 0;padding:14px;border:1px solid var(--line);border-radius:12px"><b>Stress test</b> <span class="note">What happens to the whole book if…</span><div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">' +
      '<button class="btn ghost sm" data-st="6">Every site 6 months late</button><button class="btn ghost sm" data-st="12">Every site 12 months late</button><button class="btn ghost sm" data-st="worst">Worst case everywhere</button>' + (ew ? '<button class="btn ghost sm" data-st="exit">Exit pressure one band higher</button>' : '') +
      '</div><div id="mon-st-out"></div></div>' : '<p class="note" style="margin-top:12px">Add a place below or upload a CSV to start.</p>');
    if (LAST && LAST[0] && /^(Added|Couldn|Upload failed|The CSV|That file|No file)/.test(LAST[0])) { var keep = LAST; say(keep[0], keep[1]); LAST = null }
    document.getElementById("mon-csv").onclick = function () { say("Choose your CSV file…", true) };
    document.getElementById("mon-exp").onclick = function () {
      dl("terrayne-monitor-" + today + ".csv", [["label", "postcode", "borough", "homes", "stage", "tall", "loan", "rate", "grade", "previous_grade", "grade_changed", "finish_typical_months", "finish_worst_months", "delay_cost_per_month", "your_finish", "planning_ref", "borrower", "company_number", "matched_permission", "permission_expiry", "start_recorded", "act", "watch", "top_warning", "exit_pressure_beta"]].concat(rows.map(function (r) { var p = r[0], c = r[1] || {}, k = CK[p.id] || {}, m = k.match || {}, w = WN[p.id] || []; return [p.label, p.postcode, p.borough, p.homes, p.stage, p.tall ? "yes" : "no", p.loan, p.rate, c.grade, p.grade_prev, p.grade_at, c.m50, c.m90, c.cost ? Math.round(c.cost) : "", p.finish || "", p.planning_ref || "", p.borrower || "", p.company_number || "", m.ref || "", m.expiry || "", m.start || "", w.filter(function (x) { return x.level === "act" }).length, w.filter(function (x) { return x.level === "watch" }).length, (w[0] && (w[0].level === "act" || w[0].level === "watch")) ? w[0].title : "", (k.exit && k.exit.band) || ""] })));
    };
    box.querySelectorAll("[data-st]").forEach(function (b) {
      b.onclick = function () { box.querySelectorAll("[data-st]").forEach(function (x) { x.classList.toggle("on", x === b); x.style.borderColor = x === b ? "var(--accent)" : "" }); stressRun(b.dataset.st) };
    });
    box.querySelectorAll("[data-ew]").forEach(function (b) {
      b.onclick = function () {
        var tr = b.closest("tr"), nx = tr.nextElementSibling;
        if (nx && nx.classList.contains("ew-row")) { nx.remove(); return }
        var p = places.filter(function (x) { return String(x.id) === b.dataset.ew })[0]; if (!p) return;
        var f = document.createElement("tr"); f.className = "ew-row"; f.innerHTML = '<td colspan="7" style="background:rgba(255,255,255,.02)">' + ewDetail(p) + '</td>'; tr.after(f);
      };
    });
    box.querySelectorAll("[data-ed]").forEach(function (b) {
      b.onclick = function () {
        var p = places.filter(function (x) { return String(x.id) === b.dataset.ed })[0]; if (!p) return;
        var tr = b.closest("tr"), f = document.createElement("tr");
        f.innerHTML = '<td colspan="' + (ew ? 7 : 6) + '"><form style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;align-items:end"><div><label>Homes</label><input name="homes" type="number" min="1" value="' + (p.homes || "") + '"></div><div><label>Stage</label><select name="stage"><option value="pre">Awaiting decision</option><option value="approved">Approved</option><option value="building">Building</option></select></div><div><label>Tall (7+ storeys)</label><select name="tall"><option value="false">No</option><option value="true">Yes</option></select></div><div><label>Loan (£)</label><input name="loan" type="number" min="0" value="' + (p.loan || "") + '"></div><div><label>Rate (%)</label><input name="rate" type="number" step="0.1" min="0" value="' + (p.rate || "") + '"></div>' + (ew ? '<div><label>Your finish (month)</label><input name="finish" type="month" value="' + esc((p.finish || "").slice(0, 7)) + '"></div><div><label>Planning ref</label><input name="planning_ref" maxlength="60" value="' + esc(p.planning_ref || "") + '"></div><div><label>Borrower</label><input name="borrower" maxlength="160" value="' + esc(p.borrower || "") + '"></div><div><label>Company number</label><input name="company_number" maxlength="8" placeholder="01234567" value="' + esc(p.company_number || "") + '"></div>' : '') + '<button class="btn sm">Save</button></form></td>';
        tr.after(f); var fm = f.querySelector("form"); fm.stage.value = p.stage || "approved"; fm.tall.value = String(!!p.tall);
        fm.onsubmit = async function (e) {
          e.preventDefault();
          var u = { homes: +fm.homes.value || null, stage: fm.stage.value, tall: fm.tall.value === "true", loan: +fm.loan.value || null, rate: fm.rate.value === "" ? null : +fm.rate.value };
          if (ew) { var cn = coNum(fm.company_number.value); if (fm.company_number.value.trim() && !cn) { say("Company numbers are 8 characters, like 01234567 or SC123456."); return }
            u.finish = fm.finish.value ? fm.finish.value + "-28" : null; u.planning_ref = fm.planning_ref.value.trim() || null; u.borrower = fm.borrower.value.trim() || null; u.company_number = cn }
          var x = await sb.from("saved_places").update(u).eq("id", p.id); if (x.error) { say(x.error.message); return }
          ctx.reload && ctx.reload();
        };
      };
    });
    document.getElementById("mon-csv").onchange = function () { var f = this.files && this.files[0]; if (!f) { say("No file chosen."); return } say("Reading " + f.name + "…", true); upload(f).catch(function (e) { say("Upload failed: " + (e && e.message || e)) }) };
    document.getElementById("mon-paste").onclick = function () { var t = prompt("Paste your rows here, including the header line (label,postcode,homes,stage,tall,loan,rate,finish,planning_ref,borrower,company_number):"); if (t) upload(new Blob([t], { type: "text/csv" })).catch(function (e) { say("Upload failed: " + (e && e.message || e)) }) };
    async function upload(file) {
      if (false) return; var m = { set textContent(t) { say(t, /^Added/.test(t)) } };
      if (file.size > 500000) { m.textContent = "That file is too big (500 KB max)."; return }
      var rs = csvParse(await file.text()), hd = rs.shift().map(function (h) { return h.trim().toLowerCase() }), ix = function (n) { return hd.indexOf(n) };
      if (ix("postcode") < 0) { m.textContent = "The CSV needs a postcode column. Download the template."; return }
      rs = rs.slice(0, 500); m.textContent = "Looking up " + rs.length + " postcodes…";
      var g = await lookup(rs.map(function (r) { return (r[ix("postcode")] || "").trim() })), ok = 0, bad = [];
      var ins = rs.map(function (r) {
        var pc = (r[ix("postcode")] || "").trim(), x = g[pc.toUpperCase().replace(/\s+/g, "")]; if (!x) { bad.push(pc); return null }
        var v = function (n) { return ix(n) >= 0 ? (r[ix(n)] || "").trim() : "" }, st = v("stage").toLowerCase();
        var row = { owner: ctx.uid, label: v("label").slice(0, 60), postcode: x.postcode, lat: x.latitude, lon: x.longitude, radius_m: 800 };
        if (has) { row.homes = parseInt(v("homes"), 10) || null; row.stage = /build|construct/.test(st) ? "building" : /pre|await|pending|submit/.test(st) ? "pre" : st ? "approved" : null; row.tall = /^(y|yes|true|1)$/i.test(v("tall")); row.loan = +v("loan").replace(/[£,]/g, "") || null; row.rate = v("rate") === "" ? null : +v("rate").replace("%", ""); row.borough = boroughName(x.admin_district) }
        if (ew) { row.finish = finishOf(v("finish")); row.planning_ref = v("planning_ref").slice(0, 60) || null; row.borrower = v("borrower").slice(0, 160) || null; row.company_number = coNum(v("company_number")) }
        return row;
      }).filter(Boolean);
      for (var i = 0; i < ins.length; i += 50) { var y = await sb.from("saved_places").insert(ins.slice(i, i + 50)); if (y.error) { m.textContent = y.error.message; return } ok += Math.min(50, ins.length - i) }
      m.textContent = "Added " + ok + " sites." + (bad.length ? " Couldn’t find: " + bad.slice(0, 8).join(", ") + (bad.length > 8 ? "…" : "") : "");
      ctx.reload && ctx.reload();
    }
  };
})();
