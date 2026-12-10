/* API keys card in account → Profile (Team or a data licence). account.html calls tyApiKeys({sb}).
   Keys are created and revoked by the api Edge Function; the full key is shown once. */
(function () {
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] }) }
  window.tyApiKeys = async function (ctx) {
    var pane = document.getElementById("p-profile"); if (!pane || !ctx || !ctx.sb) return;
    var box = document.getElementById("apik");
    if (!box) { box = document.createElement("div"); box.id = "apik"; box.className = "card"; box.style.marginTop = "16px"; pane.appendChild(box) }
    var r = await ctx.sb.functions.invoke("api", { body: { action: "list" } }).catch(function (e) { return { error: e } });
    var d = r && r.data;
    if (!d || d.error) {
      var why = (d && d.error) || (r && r.error && (r.error.message || String(r.error))) || "no response";
      if (r && r.error && r.error.context && r.error.context.status) why += " (status " + r.error.context.status + ")";
      box.innerHTML = '<h3>API keys</h3><p class="note" style="margin:0">The API isn’t switched on yet. <a href="/products/api/">About the API</a></p><p class="note" style="margin:8px 0 0;font-size:12px;opacity:.8">Details for support: ' + esc(why) + '</p>'; return }
    if (!d.allowed) { box.innerHTML = '<span class="pill">Team</span><h3 style="margin-top:10px">API keys</h3><p class="note" style="margin:0 0 12px">Pull the full Momentum Index, every map square, Timeline and Terrayne Odds into your own systems. Part of Team, or a data licence.</p><a class="btn" href="#billing">See Team</a> <a class="btn ghost" href="/products/api/">API docs</a>'; return }
    var live = (d.keys || []).filter(function (k) { return !k.revoked });
    box.innerHTML = '<h3>API keys</h3><p class="note" style="margin:0 0 12px">Use a key in the <code>x-api-key</code> header. Each key allows 1,000 calls a day. <a href="/products/api/#docs">How to use the API</a></p><div class="msg" id="apik-msg"></div>' +
      '<form id="apik-f" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px"><input id="apik-n" maxlength="60" placeholder="Key name, e.g. Credit dashboard" style="flex:1;min-width:200px"><button class="btn">Create key</button></form><div id="apik-new"></div>' +
      (live.length ? '<div class="tw"><table><thead><tr><th>Name</th><th>Key</th><th>Created</th><th>Last used</th><th></th></tr></thead><tbody>' + live.map(function (k) {
        return '<tr><td>' + esc(k.name || "Key") + '</td><td style="font-family:var(--mono)">' + esc(k.prefix) + '…</td><td>' + esc((k.created_at || "").slice(0, 10)) + '</td><td>' + esc(k.last_used || "never") + '</td><td style="text-align:right"><button class="btn danger sm" data-rv="' + k.id + '">Revoke</button></td></tr>'
      }).join("") + '</tbody></table></div>' : '<p class="note" style="margin:0">No keys yet.</p>');
    document.getElementById("apik-f").onsubmit = async function (e) {
      e.preventDefault();
      var x = await ctx.sb.functions.invoke("api", { body: { action: "create", name: document.getElementById("apik-n").value } });
      if (!x.data || !x.data.key) { document.getElementById("apik-msg").textContent = (x.data && x.data.error) || "Couldn’t create a key."; return }
      await window.tyApiKeys(ctx);
      document.getElementById("apik-new").innerHTML = '<div class="card" style="border-color:var(--accent);margin-bottom:12px;position:relative;padding-right:120px"><button type="button" class="btn sm" id="apik-copy" style="position:absolute;top:16px;right:16px">Copy</button><b>Copy your new key now. It won’t be shown again.</b><div id="apik-key" style="font-family:var(--mono);word-break:break-all;margin-top:8px;color:#fff">' + esc(x.data.key) + '</div></div>';
      document.getElementById("apik-copy").onclick = function () {
        var b = this, k = x.data.key, done = function () { b.textContent = "Copied ✓"; setTimeout(function () { b.textContent = "Copy" }, 2000) };
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(k).then(done, function () { fallback() }); else fallback();
        function fallback() { var r = document.createRange(); r.selectNodeContents(document.getElementById("apik-key")); var sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); try { document.execCommand("copy"); done() } catch (_) { b.textContent = "Press Cmd+C" } }
      };
    };
    box.querySelectorAll("[data-rv]").forEach(function (b) {
      b.onclick = async function () { if (!confirm("Revoke this key? Anything using it will stop working.")) return; await ctx.sb.functions.invoke("api", { body: { action: "revoke", id: b.dataset.rv } }); window.tyApiKeys(ctx) };
    });
  };
})();
