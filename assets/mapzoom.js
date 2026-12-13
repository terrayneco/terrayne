/* Terrayne map zoom: smooth pinch, drag, double-tap, trackpad and buttons for the heat maps.
   tyMapZoom(svg, {wrap, onChange, controls, expand, zin, zout, isFull, maxZoom})
   - wrap: element that holds the map (controls and full screen go on it)
   - onChange(): called whenever the view moves (hide popups here)
   - controls: add + / − / reset buttons (default true)
   - expand: add a full-screen button (default false)
   - zin/zout: existing buttons to use instead of adding new ones
   - isFull(): the page's own full-screen state (for the mouse wheel)
   At normal size one finger scrolls the page as usual; two fingers zoom the map.
   Once zoomed, one finger moves the map. A tap after a drag or pinch never opens a popup. */
(function () {
  var CSS = ".mz-ctl{position:absolute;right:10px;bottom:10px;display:flex;flex-direction:column;gap:6px;z-index:7}" +
    ".mz-ctl button{width:38px;height:38px;border-radius:10px;background:rgba(10,20,38,.9);border:1px solid rgba(255,255,255,.16);color:#fff;font:500 19px/1 Inter,system-ui,sans-serif;cursor:pointer;display:flex;align-items:center;justify-content:center;-webkit-tap-highlight-color:transparent;touch-action:manipulation}" +
    ".mz-ctl button:hover{border-color:rgba(245,181,68,.5)}.mz-ctl button:disabled{opacity:.35;cursor:default}" +
    ".mz-ctl .mz-r{font-size:15px}.mz-ctl .mz-r[hidden]{display:none}" +
    ".mz-x{position:absolute;top:10px;right:10px;z-index:7;background:rgba(10,20,38,.9);border:1px solid rgba(255,255,255,.16);color:#c9d3e3;border-radius:99px;padding:7px 13px;font:500 12.5px/1 Inter,system-ui,sans-serif;cursor:pointer;touch-action:manipulation}" +
    ".mz-x:hover{color:#fff;border-color:rgba(245,181,68,.5)}" +
    ".mz-hint{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);z-index:3;background:rgba(10,20,38,.9);border:1px solid rgba(255,255,255,.14);color:#c9d3e3;border-radius:99px;padding:6px 12px;font:500 12px/1.2 Inter,system-ui,sans-serif;pointer-events:none;transition:opacity .4s;white-space:nowrap}" +
    ".mz-full{position:fixed!important;inset:10px;z-index:70;background:#0b1628;border:1px solid #24365a;border-radius:14px;display:flex;align-items:center;justify-content:center;box-shadow:0 0 0 100vmax rgba(3,7,15,.8);padding:8px}" +
    ".mz-full>svg{max-height:100%;max-width:100%;width:auto!important;height:auto}" +
    "html.mz-open{overflow:hidden}";
  function addCSS() { if (document.getElementById("mz-css")) return; var s = document.createElement("style"); s.id = "mz-css"; s.textContent = CSS; document.head.appendChild(s); }
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  window.tyMapZoom = function (svg, o) {
    o = o || {}; if (!svg) return null; addCSS();
    var wrap = o.wrap || svg.parentNode, onChange = o.onChange || function () {};
    var b = (svg.getAttribute("viewBox") || "0 0 640 440").split(/[\s,]+/).map(Number);
    var B = { x: b[0], y: b[1], w: b[2], h: b[3] }, R = B.h / B.w, MAXZ = o.maxZoom || 4;
    var V = { x: B.x, y: B.y, w: B.w }, raf = 0, anim = 0, suppress = false;
    if (getComputedStyle(wrap).position === "static") wrap.style.position = "relative";

    function clamp(v) {
      var w = Math.max(B.w / MAXZ, Math.min(B.w, v.w)), h = w * R;
      return { x: Math.max(B.x, Math.min(B.x + B.w - w, v.x)), y: Math.max(B.y, Math.min(B.y + B.h - h, v.y)), w: w };
    }
    // labels keep roughly their size as you zoom in (they grow a little, not 5 times)
    var LB = null;
    function labels() {
      LB = [].slice.call(svg.querySelectorAll("text")).map(function (t) {
        var cs = getComputedStyle(t), fs = parseFloat(t.getAttribute("font-size")) || parseFloat(cs.fontSize) || 12, sw = parseFloat(t.getAttribute("stroke-width")) || parseFloat(cs.strokeWidth) || 0;
        return [t, fs, sw];
      });
    }
    function scaleLabels() {
      if (!LB || (LB.length && !LB[0][0].isConnected)) labels();
      var k = Math.pow(V.w / B.w, 0.8);
      LB.forEach(function (l) { l[0].setAttribute("font-size", (l[1] * k).toFixed(2)); if (l[2]) l[0].setAttribute("stroke-width", (l[2] * k).toFixed(2)); });
    }
    function paint() { raf = 0; svg.setAttribute("viewBox", V.x.toFixed(2) + " " + V.y.toFixed(2) + " " + V.w.toFixed(2) + " " + (V.w * R).toFixed(2)); scaleLabels(); ui(); }
    function set(v) { V = clamp(v); if (!raf) raf = requestAnimationFrame(paint); onChange(); }
    function zoomed() { return V.w < B.w - 0.5; }
    function ta() { svg.style.touchAction = zoomed() || full() ? "none" : "pan-y"; }
    function full() { return wrap.classList.contains("mz-full") || (o.isFull ? !!o.isFull() : false); }
    // screen point -> map point, using the current view
    function toMap(cx, cy) { var r = svg.getBoundingClientRect(); return [V.x + (cx - r.left) / r.width * V.w, V.y + (cy - r.top) / r.height * V.w * R]; }
    function zoomAt(f, mx, my, smooth) {
      var w = clamp({ x: 0, y: 0, w: V.w * f }).w; if (mx == null) { mx = V.x + V.w / 2; my = V.y + V.w * R / 2; }
      var t = clamp({ x: mx - (mx - V.x) * w / V.w, y: my - (my - V.y) * w / V.w, w: w });
      if (smooth && !reduce) tween(t); else set(t);
    }
    function tween(t) {
      cancelAnimationFrame(anim); var s = { x: V.x, y: V.y, w: V.w }, t0 = performance.now(), d = 220;
      (function step(now) { var k = Math.min(1, (now - t0) / d), e = 1 - Math.pow(1 - k, 3);
        set({ x: s.x + (t.x - s.x) * e, y: s.y + (t.y - s.y) * e, w: s.w + (t.w - s.w) * e }); if (k < 1) anim = requestAnimationFrame(step); else ta(); })(t0);
    }
    function reset(smooth) { if (smooth && !reduce) tween({ x: B.x, y: B.y, w: B.w }); else { set({ x: B.x, y: B.y, w: B.w }); } ta(); }

    // ---- controls
    var bin = o.zin, bout = o.zout, brs = null, bx = null;
    if (o.controls !== false && !bin) {
      var c = document.createElement("div"); c.className = "mz-ctl";
      c.innerHTML = '<button type="button" aria-label="Zoom in">+</button><button type="button" aria-label="Zoom out">−</button><button type="button" class="mz-r" aria-label="Reset the map" title="Reset" hidden>⟲</button>';
      wrap.appendChild(c); bin = c.children[0]; bout = c.children[1]; brs = c.children[2];
    }
    if (bin) bin.onclick = function (e) { e.preventDefault(); zoomAt(1 / 1.6, null, null, true); };
    if (bout) bout.onclick = function (e) { e.preventDefault(); zoomAt(1.6, null, null, true); };
    if (brs) brs.onclick = function (e) { e.preventDefault(); reset(true); };
    function ui() { if (bout) bout.disabled = !zoomed(); if (bin) bin.disabled = V.w <= B.w / MAXZ + 0.5; if (brs) brs.hidden = !zoomed(); }
    if (o.expand) {
      bx = document.createElement("button"); bx.type = "button"; bx.className = "mz-x"; bx.textContent = "⤢ Full screen"; wrap.appendChild(bx);
      bx.onclick = function () { setFull(!wrap.classList.contains("mz-full")); };
      document.addEventListener("keydown", function (e) { if (e.key === "Escape" && wrap.classList.contains("mz-full")) setFull(false); });
    }
    function setFull(on) { wrap.classList.toggle("mz-full", on); document.documentElement.classList.toggle("mz-open", on); if (bx) bx.textContent = on ? "✕ Close" : "⤢ Full screen"; if (!on) reset(false); ta(); onChange(); }

    // ---- hint, shown once on touch screens
    var hintShown = false;
    function hint(msg) {
      if (hintShown) return; hintShown = true; var h = document.createElement("div"); h.className = "mz-hint"; h.textContent = msg; wrap.appendChild(h);
      setTimeout(function () { h.style.opacity = "0"; }, 2200); setTimeout(function () { h.remove(); }, 2700);
    }

    // ---- pointers: pinch around the fingers, drag when zoomed, double-tap
    var P = {}, g = null, lastTap = null;
    function pts() { return Object.keys(P).map(function (k) { return P[k]; }); }
    function startGesture() {
      var p = pts(); if (!p.length) { g = null; return; }
      if (p.length >= 2) { var a = p[0], c = p[1], mx = (a[0] + c[0]) / 2, my = (a[1] + c[1]) / 2;
        g = { type: "pinch", d: Math.max(20, Math.hypot(a[0] - c[0], a[1] - c[1])), m: toMap(mx, my), w: V.w, moved: false };
      } else g = { type: "drag", x: p[0][0], y: p[0][1], v: { x: V.x, y: V.y, w: V.w }, moved: false };
    }
    svg.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      P[e.pointerId] = [e.clientX, e.clientY]; cancelAnimationFrame(anim);
      var n = Object.keys(P).length;
      if (n === 1 && e.pointerType !== "mouse" && !zoomed() && !full()) { g = { type: "idle", x: e.clientX, y: e.clientY, moved: false }; return; }
      try { svg.setPointerCapture(e.pointerId); } catch (_) {}
      startGesture();
    });
    svg.addEventListener("pointermove", function (e) {
      if (!(e.pointerId in P)) return; P[e.pointerId] = [e.clientX, e.clientY]; if (!g) return;
      var p = pts(), r = svg.getBoundingClientRect();
      if (g.type === "idle") { if (Math.abs(e.clientX - g.x) + Math.abs(e.clientY - g.y) > 8) g.moved = true; return; }
      if (g.type === "pinch" && p.length >= 2) {
        e.preventDefault(); var a = p[0], c = p[1], d = Math.max(20, Math.hypot(a[0] - c[0], a[1] - c[1])), mx = (a[0] + c[0]) / 2, my = (a[1] + c[1]) / 2;
        var w = clamp({ x: 0, y: 0, w: g.w * g.d / d }).w;
        set({ x: g.m[0] - (mx - r.left) / r.width * w, y: g.m[1] - (my - r.top) / r.height * w * R, w: w }); g.moved = true;
      } else if (g.type === "drag" && p.length === 1) {
        var dx = e.clientX - g.x, dy = e.clientY - g.y;
        if (!g.moved && Math.abs(dx) + Math.abs(dy) < 6) return; g.moved = true;
        if (!zoomed()) return;
        e.preventDefault(); set({ x: g.v.x - dx / r.width * g.v.w, y: g.v.y - dy / r.height * g.v.w * R, w: g.v.w });
      }
    }, { passive: false });
    function up(e) {
      if (!(e.pointerId in P)) return;
      var was = g, tapLike = was && !was.moved && Object.keys(P).length === 1;
      delete P[e.pointerId];
      if (was && was.moved) { suppress = true; setTimeout(function () { suppress = false; }, 350); }
      if (Object.keys(P).length) startGesture(); else { g = null; ta(); }
      // double-tap (touch) to zoom in where you tapped; at full zoom it resets
      if (tapLike && e.type === "pointerup" && e.pointerType !== "mouse") {
        var now = Date.now();
        if (lastTap && now - lastTap.t < 320 && Math.hypot(e.clientX - lastTap.x, e.clientY - lastTap.y) < 30) {
          lastTap = null; suppress = true; setTimeout(function () { suppress = false; }, 350); if (pend) { clearTimeout(pend.t); pend = null; }
          if (V.w <= B.w / MAXZ + 0.5) reset(true); else { var m = toMap(e.clientX, e.clientY); zoomAt(1 / 2, m[0], m[1], true); }
          setTimeout(ta, 260);
        } else { lastTap = { t: now, x: e.clientX, y: e.clientY }; if (!zoomed()) hint("Pinch or double-tap to zoom"); }
      }
    }
    svg.addEventListener("pointerup", up); svg.addEventListener("pointercancel", up);
    // a tap right after a drag, pinch or double-tap never opens a popup;
    // on touch screens a single tap waits a moment, so a double-tap zooms instead of opening a popup first
    var pend = null, lastType = "mouse";
    svg.addEventListener("pointerdown", function (e) { lastType = e.pointerType; }, true);
    svg.addEventListener("click", function (e) {
      if (e.__mz) return;
      if (suppress) { e.stopPropagation(); e.preventDefault(); if (pend) { clearTimeout(pend.t); pend = null; } return; }
      if (lastType === "mouse") return;
      e.stopPropagation(); e.preventDefault();
      var tgt = e.target, x = e.clientX, y = e.clientY; if (pend) clearTimeout(pend.t);
      pend = { t: setTimeout(function () { pend = null; var ev = new MouseEvent("click", { bubbles: true, cancelable: true, clientX: x, clientY: y, view: window }); ev.__mz = 1; tgt.dispatchEvent(ev); }, 300) };
    }, true);
    // Safari's own pinch events would zoom the page: stop them on the map
    ["gesturestart", "gesturechange"].forEach(function (t) { svg.addEventListener(t, function (e) { e.preventDefault(); }, { passive: false }); });

    // ---- wheel: trackpad pinch (ctrl) anywhere; plain wheel only when zoomed or full screen, so the page still scrolls
    svg.addEventListener("wheel", function (e) {
      if (!(e.ctrlKey || full() || zoomed())) return;
      e.preventDefault(); var m = toMap(e.clientX, e.clientY), k = e.ctrlKey ? 0.012 : 0.0022;
      zoomAt(Math.exp(Math.max(-0.5, Math.min(0.5, e.deltaY * k))), m[0], m[1]); ta();
    }, { passive: false });

    ta(); ui();
    return { reset: reset, zoomIn: function () { zoomAt(1 / 1.6, null, null, true); }, zoomOut: function () { zoomAt(1.6, null, null, true); }, zoomed: zoomed, refresh: ta };
  };
})();
