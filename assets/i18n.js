/* Terrayne in your language: a language menu on every public page, translated by TERRAYNE / AI.
   - Choice comes from ?lang=xx, else the visitor's last choice (kept on this device only), else English.
   - Every visible text (and placeholders/labels) is translated in place; English puts the original back.
   - Text added later (postcode checks, AI summaries, reports) is translated as it appears.
   - Server: supabase/functions/ai, mode "site" (public, cached per string, capped per visitor and per day).
   Keep LANGS in step with LANGS in supabase/functions/ai/index.ts. Mark anything that must stay as written with
   translate="no" or class "notranslate". report.html uses window.tyI18n for its own menu. */
(function () {
  if (window.tyI18n) return;
  var LANGS = [["en", "English"], ["zh-Hans", "简体中文"], ["zh-Hant", "繁體中文"], ["ar", "العربية"], ["hi", "हिन्दी"], ["ur", "اردو"],
    ["ms", "Bahasa Melayu"], ["id", "Bahasa Indonesia"], ["th", "ไทย"], ["tr", "Türkçe"], ["fr", "Français"], ["it", "Italiano"],
    ["es", "Español"], ["pt", "Português"], ["de", "Deutsch"], ["ru", "Русский"], ["ja", "日本語"], ["ko", "한국어"]];
  var SHORT = { en: "EN", "zh-Hans": "简体", "zh-Hant": "繁體", ar: "عربي", hi: "हिंदी", ur: "اردو", ms: "MS", id: "ID", th: "ไทย", tr: "TR",
    fr: "FR", it: "IT", es: "ES", pt: "PT", de: "DE", ru: "RU", ja: "日本語", ko: "한국어" };
  var CODES = LANGS.map(function (l) { return l[0]; }), RTL = { ar: 1, ur: 1 };
  var C = window.TERRAYNE || {};
  var URL_ = (C.supabaseUrl || "https://wpkfxynevyaxmiikzgsb.supabase.co") + "/functions/v1/ai";
  var KEY = C.supabaseAnonKey || "sb_publishable_XhPkpSKRuwGc-Jg2Ka2Jdw_3cqB9-Vk";
  var store = { get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
                set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
  var q = new URLSearchParams(location.search).get("lang");
  var LANG = CODES.indexOf(q) > -1 ? q : (CODES.indexOf(store.get("ty-lang")) > -1 ? store.get("ty-lang") : "en");
  if (q && CODES.indexOf(q) > -1) store.set("ty-lang", q);

  /* Translations already fetched, per language, kept on this device for speed (capped). */
  var MEM = {};
  function mem(lang) {
    if (!MEM[lang]) { try { MEM[lang] = JSON.parse(store.get("ty-tr-" + lang) || "{}"); } catch (e) { MEM[lang] = {}; } }
    return MEM[lang];
  }
  function save(lang) { var m = mem(lang), k = Object.keys(m); if (k.length > 4000) { k.slice(0, k.length - 4000).forEach(function (x) { delete m[x]; }); } store.set("ty-tr-" + lang, JSON.stringify(m)); }

  var ORIG = new WeakMap(), AORIG = new WeakMap(), ATTRS = ["placeholder", "aria-label", "title", "alt"];
  var SKIP = /^(SCRIPT|STYLE|NOSCRIPT|TEXTAREA|CODE|PRE|SVG|svg|path|OPTION|SELECT)$/;
  function wanted(s) { return /[A-Za-z]{2,}/.test(s) && s.length <= 800; }
  function skipEl(el) { return !el || (el.closest && el.closest('[translate="no"],.notranslate,#ty-lang-w')); }
  function collect(root) {
    var out = [], w;
    if (root.nodeType === 3) { if (!skipEl(root.parentElement)) out.push({ n: root }); return out; }
    if (root.nodeType !== 1 || SKIP.test(root.nodeName) || skipEl(root)) return out;
    w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: function (n) {
      var p = n.parentElement; if (!p || SKIP.test(p.nodeName) || skipEl(p)) return 2;
      var t = ORIG.has(n) ? ORIG.get(n) : n.nodeValue; return wanted(t.trim()) ? 1 : 3; } });
    while (w.nextNode()) out.push({ n: w.currentNode });
    var els = root.querySelectorAll ? [root].concat([].slice.call(root.querySelectorAll("[placeholder],[aria-label],[title],img[alt]"))) : [];
    els.forEach(function (el) { if (!el.getAttribute || skipEl(el)) return; ATTRS.forEach(function (a) { var v = el.getAttribute(a); if (v && wanted(v)) out.push({ el: el, a: a }); }); });
    return out;
  }
  function origOf(it) {
    if (it.n) { if (!ORIG.has(it.n)) ORIG.set(it.n, it.n.nodeValue); return ORIG.get(it.n); }
    var o = AORIG.get(it.el) || {}; if (!(it.a in o)) { o[it.a] = it.el.getAttribute(it.a); AORIG.set(it.el, o); } return o[it.a];
  }
  var busy = 0, observer = null;
  function status(on, txt) {
    var el = document.getElementById("ty-lang-note");
    if (!el) { el = document.createElement("div"); el.id = "ty-lang-note"; el.setAttribute("translate", "no"); el.setAttribute("role", "status"); document.body.appendChild(el); }
    el.textContent = txt || ""; el.className = on ? "on" : "";
  }
  async function fetchMap(lang, list) {
    var m = mem(lang), need = list.filter(function (s) { return !(s in m); });
    for (var i = 0; i < need.length; i += 150) {
      var part = need.slice(i, i + 150);
      try {
        var r = await fetch(URL_, { method: "POST", headers: { "Content-Type": "application/json", apikey: KEY, Authorization: "Bearer " + KEY },
          body: JSON.stringify({ mode: "site", lang: lang, texts: part }) });
        var d = await r.json();
        if (d && d.map) { Object.keys(d.map).forEach(function (k) { m[k] = d.map[k]; }); }
      } catch (e) { /* offline or AI off: leave English */ }
    }
    if (need.length) save(lang);
    return m;
  }
  async function translate(root) {
    if (LANG === "en") return;
    var lang = LANG, items = collect(root || document.body);
    if (!items.length) return;
    var keys = items.map(function (it) { return origOf(it).trim(); });
    var uniq = keys.filter(function (k, i) { return k && keys.indexOf(k) === i; });
    var m = mem(lang), first = uniq.some(function (k) { return !(k in m); });
    if (first) { busy++; status(true, "Translating with TERRAYNE / AI…"); }
    m = await fetchMap(lang, uniq);
    if (first) { busy--; if (!busy) status(false); }
    if (lang !== LANG) return;
    items.forEach(function (it, i) {
      var k = keys[i], tr = m[k]; if (!tr) return;
      if (it.n) { var o = ORIG.get(it.n), lead = o.match(/^\s*/)[0], tail = o.match(/\s*$/)[0]; it.n.nodeValue = lead + tr + tail; }
      else it.el.setAttribute(it.a, tr);
    });
    if (observer) observer.takeRecords();
  }
  function restore() {
    collect(document.body).forEach(function (it) {
      if (it.n) { if (ORIG.has(it.n)) it.n.nodeValue = ORIG.get(it.n); }
      else { var o = AORIG.get(it.el); if (o && it.a in o) it.el.setAttribute(it.a, o[it.a]); }
    });
    if (observer) observer.takeRecords();
  }
  function applyDir() {
    var h = document.documentElement;
    h.lang = LANG === "en" ? "en" : LANG;
    document.body.classList.toggle("ty-rtl", !!RTL[LANG]);
  }
  /* Watch for text added by the page (results, AI answers) and translate it too. */
  var pend = [], timer = null;
  function watch() {
    if (observer || !window.MutationObserver) return;
    observer = new MutationObserver(function (muts) {
      if (LANG === "en") return;
      muts.forEach(function (mu) {
        if (mu.type === "characterData") { if (ORIG.has(mu.target)) ORIG.delete(mu.target); pend.push(mu.target); }
        else mu.addedNodes.forEach(function (n) { pend.push(n); });
      });
      clearTimeout(timer);
      timer = setTimeout(function () { var p = pend; pend = []; p.forEach(function (n) { if (n.isConnected) translate(n); }); }, 250);
    });
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
  }
  async function setLang(lang) {
    if (CODES.indexOf(lang) < 0) lang = "en";
    var was = LANG; LANG = lang; store.set("ty-lang", lang);
    document.querySelectorAll(".ty-sel").forEach(function (s) { s.value = lang; });
    document.querySelectorAll(".ty-lang").forEach(function (b) { b.textContent = SHORT[lang] || "EN"; });
    if (was !== "en") restore();
    applyDir();
    if (lang !== "en") { await translate(document.body); status(true, "Machine-translated by TERRAYNE / AI. English is the reference."); setTimeout(function () { if (!busy) status(false); }, 5000); }
    else status(false);
    try { if (window.tyTrack) tyTrack("site_lang", lang, true); } catch (e) {}
    document.dispatchEvent(new CustomEvent("ty-lang", { detail: lang }));
  }
  /* A compact pill (globe + short name) with the real <select> laid invisibly over it, so it stays small in the nav
     but opens the device's own language list. */
  function picker() {
    var w = document.createElement("span"); w.className = "ty-lw"; w.setAttribute("translate", "no");
    var b = document.createElement("span"); b.className = "ty-lang"; b.setAttribute("aria-hidden", "true"); b.textContent = SHORT[LANG] || "EN";
    var s = document.createElement("select"); s.className = "ty-sel"; s.setAttribute("aria-label", "Language / 语言 / اللغة");
    s.innerHTML = LANGS.map(function (l) { return '<option value="' + l[0] + '"' + (l[0] === LANG ? " selected" : "") + ">" + l[1] + "</option>"; }).join("");
    s.onchange = function () { setLang(this.value); };
    w.appendChild(b); w.appendChild(s);
    return w;
  }
  function css() {
    var g = "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='12' cy='12' r='9'/%3E%3Cpath d='M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18'/%3E%3C/svg%3E\")";
    var c = "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E\")";
    var st = document.createElement("style");
    st.textContent = ".ty-lw{position:relative;display:inline-flex!important;vertical-align:middle;flex:none}" +
      ".ty-lw .ty-lang{display:inline-flex!important;align-items:center;white-space:nowrap;font:600 13px/1.2 -apple-system,BlinkMacSystemFont,'Inter','Helvetica Neue',Arial,sans-serif;color:#fff;letter-spacing:0;text-transform:none;background-color:transparent;background-image:" + g + "," + c + ";background-repeat:no-repeat,no-repeat;background-position:11px center,right 11px center;border:1px solid rgba(255,255,255,.28);border-radius:99px;padding:8px 29px 8px 33px;transition:border-color .15s,background-color .15s}" +
      ".ty-sel{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;font-size:16px;-webkit-appearance:none;appearance:none;border:0}.ty-sel option{color:#0d1a2f;background:#fff}" +
      "html:not([lang=en]) nav #menu a,html:not([lang=en]) nav #menu button{letter-spacing:.06em}" +
      ".ty-lw:hover .ty-lang{border-color:rgba(255,255,255,.6);background-color:rgba(255,255,255,.06)}.ty-lw:focus-within .ty-lang{outline:2px solid #F5B544;outline-offset:2px}" +
      ".ty-brandw{display:flex;align-items:center;gap:18px;justify-self:start;min-width:0}.ty-brandw .ty-lw{margin:0}nav .nr .ty-lw{margin-right:12px;margin-left:18px}#ty-lang-w{position:fixed;right:16px;bottom:16px;z-index:60}#ty-lang-w .ty-lw .ty-lang{background-color:#0b1630;box-shadow:0 8px 24px -10px rgba(0,0,0,.6)}" +
      "#ty-lang-note{position:fixed;left:50%;bottom:18px;transform:translate(-50%,20px);opacity:0;pointer-events:none;z-index:61;background:#0b1630;color:#dbe6f7;border:1px solid rgba(255,255,255,.18);border-radius:99px;padding:9px 16px;font:500 13px/1.3 -apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif;transition:opacity .2s,transform .2s;max-width:calc(100vw - 32px);text-align:center}#ty-lang-note.on{opacity:1;transform:translate(-50%,0)}" +
      "body.ty-rtl main,body.ty-rtl section .wrap>p,body.ty-rtl section .wrap>h2,body.ty-rtl .card,body.ty-rtl .apc,body.ty-rtl .page,body.ty-rtl .fq,body.ty-rtl details{direction:rtl;text-align:right}" +
      "@media(max-width:640px){.ty-brandw{gap:10px}.ty-brandw .ty-lw .ty-lang{padding:7px 10px 7px 29px;background-position:9px center,right -30px center;font-size:12.5px}nav .nr .ty-lw{margin-right:8px;margin-left:0}nav .nr .ty-lw .ty-lang{padding:8px 11px 8px 31px;background-position:10px center,right -30px center;font-size:12.5px}nav .nr .ty-lw-r{margin:0 10px 0 0!important;display:inline-flex!important;align-self:center}nav .nr .ty-lw-r .ty-lang{height:auto!important;padding:8px 11px 8px 31px!important;font-size:12.5px!important}}";
    document.head.appendChild(st);
  }
  function mount() {
    css();
    // Main site nav: the menu sits just right of the logo (wrapped together so the nav grid keeps its three columns).
    var brand = !document.querySelector("[data-lang-picker]") && document.querySelector("nav .brand");
    if (brand && !document.querySelector(".ty-brandw")) {
      var bw = document.createElement("div"); bw.className = "ty-brandw";
      brand.parentNode.insertBefore(bw, brand); bw.appendChild(brand);
    }
    var host = document.querySelector("[data-lang-picker]") || document.querySelector(".ty-brandw") || document.querySelector("nav .nr") || document.querySelector(".top .tr") || document.querySelector(".bar .r");
    if (!document.body.hasAttribute("data-lang-own")) {  // pages with their own bar (report.html) place tyI18n.picker() themselves
      var s = picker(), w = document.createElement("div"); w.id = "ty-lang-w";
      // The main nav is full between tablet and laptop widths, so there the menu floats bottom-right instead.
      var tight = host && host.matches && host.matches("nav .nr") && window.matchMedia ? window.matchMedia("(min-width:641px) and (max-width:1240px)") : null;
      // On phones the menu sits on the right, next to the menu button.
      var phone = window.matchMedia ? window.matchMedia("(max-width:640px)") : null, nr = document.querySelector("nav .nr");
      var place = function () {
        if (phone && phone.matches && nr && host && host.classList && host.classList.contains("ty-brandw")) { nr.insertBefore(s, nr.querySelector(".burger") || null); s.classList.add("ty-lw-r"); if (w.parentNode) w.remove(); return; }
        s.classList.remove("ty-lw-r");
        if (host && host.classList && host.classList.contains("ty-brandw")) { host.appendChild(s); if (w.parentNode) w.remove(); }
        else if (host && !(tight && tight.matches)) { host.insertBefore(s, host.firstChild); if (w.parentNode) w.remove(); }
        else { w.appendChild(s); if (!w.parentNode) document.body.appendChild(w); }
      };
      place();
      if (phone && nr) (phone.addEventListener ? phone.addEventListener("change", place) : phone.addListener(place));
      if (tight) (tight.addEventListener ? tight.addEventListener("change", place) : tight.addListener(place));
    }
    applyDir(); watch();
    if (LANG !== "en") setLang(LANG);
  }
  window.tyI18n = { langs: LANGS, get lang() { return LANG; }, set: setLang, translate: translate, picker: picker };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
