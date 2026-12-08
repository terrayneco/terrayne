/* Terrayne motion: quiet, premium movement for pages without their own (the homepage, about,
   planning and methodology have theirs). Sections fade up as you scroll, cards follow one after
   another, headline numbers count up once and bars grow into place. Nothing moves for visitors
   who ask their device for reduced motion, and nothing is hidden if the browser can't animate. */
(function () {
  if (window.__tyMotion) return; window.__tyMotion = 1;
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  var st = document.createElement("style");
  st.textContent =
    ".tym{opacity:0;transform:translateY(16px);transition:opacity .75s cubic-bezier(.2,.7,.2,1),transform .75s cubic-bezier(.2,.7,.2,1);transition-delay:var(--td,0ms)}" +
    ".tym.on{opacity:1;transform:none}" +
    "a.apc,a.card{transition:transform .3s cubic-bezier(.2,.7,.2,1),border-color .3s,box-shadow .3s}" +
    "a.apc:hover,a.card:hover{transform:translateY(-3px);box-shadow:0 18px 40px -24px rgba(0,0,0,.7)}" +
    "@keyframes tyin{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}" +
    ".pane:not(.hide){animation:tyin .4s cubic-bezier(.2,.7,.2,1) both}" +
    "@media (prefers-reduced-motion:reduce){.tym{opacity:1!important;transform:none!important;transition:none!important}.pane:not(.hide){animation:none}a.apc:hover,a.card:hover{transform:none}}";
  document.head.appendChild(st);

  if (reduce || !("IntersectionObserver" in window)) return;

  // Count a headline number up from zero: "6,393", "70%", "24", "£99". Text with words is left alone,
  // so translated labels are never overwritten.
  function countUp(el) {
    var t = el.textContent.trim(), m = /^(£?)(\d{1,3}(?:,\d{3})*|\d+)(%?)$/.exec(t);
    if (!m || el.dataset.tyc) return; el.dataset.tyc = 1;
    var to = parseInt(m[2].replace(/,/g, ""), 10), comma = m[2].indexOf(",") >= 0, t0 = null;
    if (to < 5) return;
    function fmt(v) { var s = String(v); return comma ? s.replace(/\B(?=(\d{3})+(?!\d))/g, ",") : s; }
    el.style.fontVariantNumeric = "tabular-nums";
    function step(ts) {
      if (t0 == null) t0 = ts;
      var p = Math.min(1, (ts - t0) / 1100), e = 1 - Math.pow(1 - p, 3);
      el.textContent = m[1] + fmt(Math.round(to * e)) + m[3];
      if (p < 1) requestAnimationFrame(step); else el.textContent = t;
    }
    el.textContent = m[1] + "0" + m[3]; requestAnimationFrame(step);
  }
  // Grow a bar from zero to the width it was drawn at.
  function grow(el) {
    var w = el.style.width; if (!w || el.dataset.tyg) return; el.dataset.tyg = 1;
    el.style.transition = "none"; el.style.width = "0";
    requestAnimationFrame(function () { requestAnimationFrame(function () {
      el.style.transition = "width 1s cubic-bezier(.2,.7,.2,1)"; el.style.width = w;
    }); });
  }
  function settle(el) {
    el.querySelectorAll(".kn .apc>b,.kpi b,[data-count]").forEach(countUp);
    el.querySelectorAll(".bar i,.m i,[data-grow]").forEach(grow);
  }

  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (!e.isIntersecting) return; e.target.classList.add("on"); settle(e.target); io.unobserve(e.target); });
  }, { rootMargin: "0px 0px -6% 0px" });

  function start() {
    if (document.querySelector(".rv")) return;  // the page animates itself
    document.querySelectorAll("main section, main>.wrap, .pane").forEach(function (sec) {
      var wrap = sec.querySelector(":scope>.wrap") || sec, k = 0, items = [];
      Array.prototype.forEach.call(wrap.children, function (c) {
        var d = getComputedStyle(c).display;
        // A grid of cards reveals card by card; everything else as one block.
        if ((d === "grid" || d === "flex") && c.children.length > 1 && c.children.length <= 12 && !/^(FORM|UL|OL|TABLE)$/.test(c.nodeName))
          Array.prototype.forEach.call(c.children, function (g) { items.push(g); });
        else items.push(c);
      });
      items.forEach(function (el) {
        if (el.nodeName === "SCRIPT" || el.nodeName === "STYLE" || el.classList.contains("tym")) return;
        el.style.setProperty("--td", Math.min(k++, 6) * 70 + "ms"); el.classList.add("tym"); io.observe(el);
      });
    });
    // Anything already on screen after a jump to an #anchor shows straight away.
    addEventListener("hashchange", function () {
      setTimeout(function () {
        document.querySelectorAll(".tym:not(.on)").forEach(function (e) {
          var r = e.getBoundingClientRect(); if (r.top < innerHeight && r.bottom > 0) { e.classList.add("on"); settle(e); }
        });
      }, 600);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
