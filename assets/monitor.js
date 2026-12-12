/* Terrayne Monitor (Team): a loan book on top of saved places.
   account.html calls tyMonitor(places, isTeam) after the saved-places pane renders. Each place can carry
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
  var LAST = null;
  function say(t, ok) { LAST = [t, ok]; var m = document.getElementById("mon-msg"); if (!m) return; m.textContent = t || ""; m.className = "msg" + (t ? " on " + (ok ? "ok" : "err") : "") }
  window.tyMonitor = async function (places, team, ctx) {
    ctx = ctx || {};
    var host = document.getElementById("pl-body"); if (!host) return;
    var box = document.createElement("div"); box.className = "card"; box.id = "mon"; box.style.marginBottom = "16px";
    host.insertBefore(box, host.firstChild);
    if (!team) {
      box.innerHTML = '<span class="pill">Team</span><h3 style="margin-top:10px">Monitor: your whole loan book on one screen</h3><p class="note" style="margin:0 0 12px">Team adds deal details to every saved place (homes, stage, loan and rate) and shows each site’s Terrayne Grade, expected finish, delay cost and grade changes, with CSV upload and export.</p><a class="btn" href="#billing">See Team</a>';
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
    box.innerHTML = '<div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center"><div><h3 style="margin:0">Monitor · your loan book</h3><p class="note" style="margin:4px 0 0">' + rows.length + ' sites' + (book ? ' · ' + gbp(book) + ' lent' : '') + ' · ' + atrisk + ' graded C or D. Grades and timelines use the <a href="/timeline/" target="_blank" rel="noopener">Timeline</a> method. Information, not advice.</p></div>' +
      '<div class="mon-act" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"><span style="position:relative;display:inline-flex;overflow:hidden;border-radius:8px"><span class="btn ghost sm" id="mon-up" style="pointer-events:none">Upload CSV</span><input type="file" id="mon-csv" accept=".csv,text/csv,text/plain,application/vnd.ms-excel" title="Upload CSV" aria-label="Upload CSV" style="position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;font-size:40px"></span><button type="button" class="btn ghost sm" id="mon-paste">Paste rows</button><button type="button" class="btn ghost sm" id="mon-exp">Export CSV</button><a class="btn ghost sm" href="data:text/csv;charset=utf-8,' + encodeURIComponent("label,postcode,homes,stage,tall,loan,rate\nPlot 1 High St,CR0 1LF,120,approved,no,8000000,9.5\n") + '" download="terrayne-monitor-template.csv">Template</a></div></div><div class="msg" id="mon-msg" style="margin:16px 0 0"></div>' +
      (has ? '' : '<p class="note">Deal details need a one-off database update (supabase/2026-12-monitor.sql). Ask your administrator.</p>') +
      (rows.length ? '<div class="tw" style="margin-top:12px"><table><thead><tr><th>Site</th><th>Deal</th><th>Grade</th><th>Finish, typical / worst</th><th>Delay cost / month</th><th></th></tr></thead><tbody>' + rows.map(function (r) {
        var p = r[0], c = r[1], ch = (p.grade_prev && p.grade_prev !== p.grade) ? ' <span class="note" style="color:' + ("ABCD".indexOf(p.grade) > "ABCD".indexOf(p.grade_prev) ? "#ff8a7a" : "#3ddc97") + '">' + ("ABCD".indexOf(p.grade) > "ABCD".indexOf(p.grade_prev) ? "▼" : "▲") + ' from ' + esc(p.grade_prev) + '</span>' : '';
        return '<tr><td><b>' + esc(p.label || p.postcode) + '</b><div class="note">' + esc(p.postcode) + (p.borough ? ' · ' + esc(p.borough) : '') + '</div></td>' +
          '<td>' + (p.homes ? p.homes + ' homes · ' + ({ pre: "awaiting decision", approved: "approved", building: "building" }[p.stage] || "–") + (p.tall ? ' · tall' : '') + (p.loan ? '<div class="note">' + gbp(+p.loan) + (p.rate ? ' at ' + p.rate + '%' : '') + '</div>' : '') : '<span class="note">Add details</span>') + '</td>' +
          '<td>' + (c ? '<b style="font-family:var(--mono);color:' + GC[c.grade] + '">' + c.grade + '</b>' + ch : '–') + '</td>' +
          '<td style="font-family:var(--mono)">' + (c ? c.m50 + ' / ' + c.m90 + ' mo' : '–') + '</td>' +
          '<td style="font-family:var(--mono)">' + (c && c.cost ? gbp(c.cost) : '–') + '</td>' +
          '<td style="text-align:right"><button class="btn ghost sm" data-ed="' + p.id + '">Details</button></td></tr>';
      }).join("") + '</tbody></table></div>' : '<p class="note" style="margin-top:12px">Add a place below or upload a CSV to start.</p>');
    if (LAST && LAST[0] && /^(Added|Couldn|Upload failed|The CSV|That file|No file)/.test(LAST[0])) { var keep = LAST; say(keep[0], keep[1]); LAST = null }
    document.getElementById("mon-csv").onclick = function () { say("Choose your CSV file…", true) };
    document.getElementById("mon-exp").onclick = function () {
      dl("terrayne-monitor-" + today + ".csv", [["label", "postcode", "borough", "homes", "stage", "tall", "loan", "rate", "grade", "previous_grade", "grade_changed", "finish_typical_months", "finish_worst_months", "delay_cost_per_month"]].concat(rows.map(function (r) { var p = r[0], c = r[1] || {}; return [p.label, p.postcode, p.borough, p.homes, p.stage, p.tall ? "yes" : "no", p.loan, p.rate, c.grade, p.grade_prev, p.grade_at, c.m50, c.m90, c.cost ? Math.round(c.cost) : ""] })));
    };
    box.querySelectorAll("[data-ed]").forEach(function (b) {
      b.onclick = function () {
        var p = places.filter(function (x) { return String(x.id) === b.dataset.ed })[0]; if (!p) return;
        var tr = b.closest("tr"), f = document.createElement("tr");
        f.innerHTML = '<td colspan="6"><form style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;align-items:end"><div><label>Homes</label><input name="homes" type="number" min="1" value="' + (p.homes || "") + '"></div><div><label>Stage</label><select name="stage"><option value="pre">Awaiting decision</option><option value="approved">Approved</option><option value="building">Building</option></select></div><div><label>Tall (7+ storeys)</label><select name="tall"><option value="false">No</option><option value="true">Yes</option></select></div><div><label>Loan (£)</label><input name="loan" type="number" min="0" value="' + (p.loan || "") + '"></div><div><label>Rate (%)</label><input name="rate" type="number" step="0.1" min="0" value="' + (p.rate || "") + '"></div><button class="btn sm">Save</button></form></td>';
        tr.after(f); var fm = f.querySelector("form"); fm.stage.value = p.stage || "approved"; fm.tall.value = String(!!p.tall);
        fm.onsubmit = async function (e) {
          e.preventDefault();
          var u = { homes: +fm.homes.value || null, stage: fm.stage.value, tall: fm.tall.value === "true", loan: +fm.loan.value || null, rate: fm.rate.value === "" ? null : +fm.rate.value };
          var x = await sb.from("saved_places").update(u).eq("id", p.id); if (x.error) { say(x.error.message); return }
          ctx.reload && ctx.reload();
        };
      };
    });
    document.getElementById("mon-csv").onchange = function () { var f = this.files && this.files[0]; if (!f) { say("No file chosen."); return } say("Reading " + f.name + "…", true); upload(f).catch(function (e) { say("Upload failed: " + (e && e.message || e)) }) };
    document.getElementById("mon-paste").onclick = function () { var t = prompt("Paste your rows here, including the header line (label,postcode,homes,stage,tall,loan,rate):"); if (t) upload(new Blob([t], { type: "text/csv" })).catch(function (e) { say("Upload failed: " + (e && e.message || e)) }) };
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
        return row;
      }).filter(Boolean);
      for (var i = 0; i < ins.length; i += 50) { var y = await sb.from("saved_places").insert(ins.slice(i, i + 50)); if (y.error) { m.textContent = y.error.message; return } ok += Math.min(50, ins.length - i) }
      m.textContent = "Added " + ok + " sites." + (bad.length ? " Couldn’t find: " + bad.slice(0, 8).join(", ") + (bad.length > 8 ? "…" : "") : "");
      ctx.reload && ctx.reload();
    }
  };
})();
