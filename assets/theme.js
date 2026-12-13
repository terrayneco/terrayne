/* Section tag + Midnight Ledger data ticker.
   1) Tags <html> with data-sec from the page path, before first paint (styles in assets/theme.css).
   2) Adds the live data ticker under the top bar: Momentum scores and 12-month change for the public
      top 10, then London office-to-home (Class MA) figures, from the public data files only. */
(function(){var p=location.pathname.replace(/index\.html$/,""),s="data";
if(/^\/(planning\.html|class-ma\/)/.test(p))s="tools";
else if(/^\/(postcode-report\/|planning-appraisal\/|report\.html)/.test(p))s="reports";
else if(/^\/(monday-brief\/|brief\.html|unsubscribe\.html)/.test(p))s="brief";
else if(/^\/(methodology|about|terms|privacy)\.html/.test(p))s="read";
document.documentElement.setAttribute("data-sec",s);})();

(function(){
  if(/^\/(admin|report|brief|unsubscribe)\.html/.test(location.pathname))return;
  function esc(t){return String(t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
  function get(u){return fetch(u,{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).catch(function(){return null})}
  function mv(v){if(!v)return ' <span class="tk-f">0</span>';return v>0?' <span class="tk-u">▲'+v+'</span>':' <span class="tk-d">▼'+Math.abs(v)+'</span>'}
  function build(mi,cm){
    var it=[];
    if(mi&&mi.areas){
      it.push('<b class="tk-h">MOMENTUM · 12-MONTH CHANGE</b>');
      mi.areas.slice().sort(function(a,b){return b.s-a.s}).slice(0,10).forEach(function(a){it.push(esc(a.n).toUpperCase()+' '+a.s+mv(a.c12))});
    }
    if(cm&&cm.london){var L=cm.london;
      it.push('<b class="tk-h">OFFICE-TO-HOME (CLASS MA) · LONDON</b>');
      if(L.approval_rate!=null)it.push('APPROVAL '+(L.approval_rate*100).toFixed(1)+'%');
      if(L.median_days!=null)it.push('MEDIAN DECISION '+L.median_days+' DAYS');
      if(L.filed_12m!=null)it.push(L.filed_12m+' FILED / 12M');
      if(L.homes_12m!=null)it.push(Number(L.homes_12m).toLocaleString("en-GB")+' HOMES / 12M');
      (cm.boroughs||[]).filter(function(b){return (b.decided_24m||0)>=20&&b.approval_rate!=null}).sort(function(a,b){return b.decided_24m-a.decided_24m}).slice(0,6)
        .forEach(function(b){it.push(esc(b.borough).toUpperCase()+' '+(b.approval_rate*100).toFixed(0)+'%')});
    }
    if(!it.length)return;
    var row=it.join('<i aria-hidden="true">·</i>');
    var bar=document.createElement("div");bar.className="tytk";bar.setAttribute("translate","no");bar.setAttribute("aria-label","Live data: "+bar.textContent);
    bar.innerHTML='<div class="tk-t"><span>'+row+'</span><span aria-hidden="true">'+row+'</span></div>';
    var host=document.querySelector("body > nav")||document.querySelector("body > .top")||document.querySelector("body > header > nav");
    if(!host)return;
    if(host.tagName==="NAV")host.appendChild(bar);else host.parentNode.insertBefore(bar,host.nextSibling);
    var t=bar.querySelector(".tk-t"),w=t.firstChild.getBoundingClientRect().width;
    t.style.animationDuration=Math.max(30,Math.round(w/45))+"s";
    bar.setAttribute("aria-label","Live data ticker");
  }
  function go(){Promise.all([get("/data/momentum.json"),get("/data/classma.json")]).then(function(r){build(r[0],r[1])})}
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",go);else go();
})();

/* Close an open Products/Tools dropdown when the page itself scrolls (scrolling inside the menu is left alone). */
(function () {
  var y = window.scrollY;
  window.addEventListener("scroll", function () {
    if (Math.abs(window.scrollY - y) < 24) return;
    y = window.scrollY;
    var nav = document.querySelector("nav");
    if (!nav || nav.classList.contains("open")) return;  // phone menu: leave it to its own toggle
    document.querySelectorAll("nav .dd.open").forEach(function (d) {
      d.classList.remove("open");
      var b = d.querySelector("button"); if (b) b.setAttribute("aria-expanded", "false");
    });
    var a = document.activeElement;
    if (a && a.closest && a.closest("nav .dd")) a.blur();
  }, { passive: true });
})();

/* Scrolling over an open dropdown never moves the page behind it (works in Safari too, where scroll chaining
   ignores overscroll-behavior on older versions): at the top or bottom of the menu, the wheel is swallowed. */
document.addEventListener("wheel", function (ev) {
  var m = ev.target && ev.target.closest && ev.target.closest("nav .ddm");
  if (!m || document.querySelector("nav.open")) return;
  var up = ev.deltaY < 0, atTop = m.scrollTop <= 0, atEnd = m.scrollTop + m.clientHeight >= m.scrollHeight - 1;
  if ((up && atTop) || (!up && atEnd)) ev.preventDefault();
}, { passive: false });

/* Signed in? Hide "Sign in" and "Start free" and turn "Book a demo" into "Dashboard", on every page.
   Re-checked when the page is shown again (phone back button), when another tab signs in or out, and on focus. */
(function(){
function signedIn(){try{var k=Object.keys(localStorage).filter(function(x){return /^sb-.+-auth-token$/.test(x)})[0];if(!k)return false;
 var t=JSON.parse(localStorage.getItem(k)||"null");return !!(t&&t.user&&t.refresh_token)}catch(e){return false}}
function keep(a){if(!a.hasAttribute("data-t0")){a.setAttribute("data-t0",a.textContent);a.setAttribute("data-h0",a.getAttribute("href")||"");if(a.hasAttribute("data-ev"))a.setAttribute("data-e0",a.getAttribute("data-ev"))}}
function back(a){if(a.hasAttribute("data-t0")){a.textContent=a.getAttribute("data-t0");a.setAttribute("href",a.getAttribute("data-h0"));if(a.hasAttribute("data-e0"))a.setAttribute("data-ev",a.getAttribute("data-e0"))}}
function apply(){var on=signedIn();document.documentElement.classList.toggle("ty-in",on);
 document.querySelectorAll("nav .ncta").forEach(function(a){keep(a);if(on){a.textContent="Dashboard";a.href="/account.html";a.removeAttribute("data-ev")}else back(a)});
 var m=document.querySelectorAll("#menu li.mcta");if(m[0]){var a=m[0].querySelector("a");if(a){keep(a);if(on){a.textContent="Dashboard";a.href="/account.html"}else back(a)}}if(m[1])m[1].style.display=on?"none":""}
if(signedIn())document.documentElement.classList.add("ty-in");
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",apply);else apply();
window.addEventListener("pageshow",apply);window.addEventListener("storage",function(e){if(!e.key||/^sb-/.test(e.key))apply()});window.addEventListener("focus",apply);
})();
/* Just signed out (account.html sends you to /?signedout=1): a short note, then tidy the address. */
(function(){if(!/[?&]signedout=1/.test(location.search))return;
var show=function(){var n=document.createElement("div");n.setAttribute("role","status");n.textContent="You’re signed out.";
n.style.cssText="position:fixed;left:50%;top:84px;transform:translateX(-50%);z-index:80;background:#101e35;color:#fff;border:1px solid #24365a;border-radius:10px;padding:10px 16px;font:500 14px/1.3 Inter,system-ui,sans-serif;box-shadow:0 10px 30px -12px rgba(0,0,0,.6);transition:opacity .4s";
document.body.appendChild(n);setTimeout(function(){n.style.opacity="0"},2600);setTimeout(function(){n.remove()},3100)};
try{history.replaceState(null,"",location.pathname+location.search.replace(/[?&]signedout=1/,"").replace(/^&/,"?")+location.hash)}catch(e){}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",show);else show();})();
/* A clear back button above the "Terrayne › …" trail: goes one level up (e.g. Wembley Park → Momentum Index). */
(function(){function go(){document.querySelectorAll(".crumb").forEach(function(c){if(c.previousElementSibling&&c.previousElementSibling.classList.contains("tyback"))return;
 var a=c.querySelectorAll("a");if(!a.length)return;var p=a[a.length-1],t=p.textContent.trim();
 var b=document.createElement("a");b.className="tyback";b.href=p.getAttribute("href");b.textContent="← "+(t==="Terrayne"?"Home":"Back to "+t);
 c.parentNode.insertBefore(b,c)})}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",go);else go();
  /* "Who it's for" (#dd0) and Index (#dd3) menu dropdowns; Products (#dd) and Tools (#dd2) have their own scripts */
  (function () { function dd0() { ["dd0", "dd3"].forEach(one) } function one(id) {
    var d = document.getElementById(id); if (!d) return;
    var b = d.querySelector("button"), others = ["dd0", "dd", "dd2", "dd3"].filter(function (i) { return i !== id }).map(function (i) { return document.getElementById(i) }).filter(Boolean);
    function shut() { d.classList.remove("open"); b.setAttribute("aria-expanded", false) }
    b.addEventListener("click", function (e) {
      e.stopPropagation(); var o = d.classList.toggle("open"); b.setAttribute("aria-expanded", o);
      others.forEach(function (x) { x.classList.remove("open"); var xb = x.querySelector("button"); if (xb) xb.setAttribute("aria-expanded", false) });
    });
    document.addEventListener("click", shut);
    others.forEach(function (x) { var xb = x.querySelector("button"); if (xb) xb.addEventListener("click", shut) });
    d.querySelectorAll("a").forEach(function (a) { a.addEventListener("click", function () { shut(); var n = document.querySelector("nav"); if (n) n.classList.remove("open") }) });
  } if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", dd0); else dd0(); })();
})();
/* Borough name -> its page (/borough/<slug>/), same rules as scripts/boroughs.py key(). Used by planning.html, /live/ and others. */
window.tyBorough=function(n){var S=["barking-and-dagenham", "barnet", "bexley", "brent", "bromley", "camden", "city-of-london", "croydon", "ealing", "enfield", "greenwich", "hackney", "hammersmith-and-fulham", "haringey", "harrow", "havering", "hillingdon", "hounslow", "islington", "kensington-and-chelsea", "kingston-upon-thames", "lambeth", "lewisham", "lldc", "merton", "newham", "opdc", "redbridge", "richmond-upon-thames", "southwark", "sutton", "tower-hamlets", "waltham-forest", "wandsworth", "westminster"],A={"kingston": "kingston-upon-thames", "richmond": "richmond-upon-thames", "london-legacy-development-corporation": "lldc", "old-oak-and-park-royal-development-corporation": "opdc", "london": "city-of-london", "city": "city-of-london"};
 var s=String(n||"").toLowerCase().replace(/&/g," and ").trim().replace(/^(london borough of|royal borough of|lb|rb)\s+/,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"");s=A[s]||s;return S.indexOf(s)>=0?"/borough/"+s+"/":null};
window.tyBoroughLink=function(n,esc){var u=window.tyBorough(n),t=esc?esc(n):String(n||"").replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]});return u?'<a href="'+u+'" class="blk">'+t+'</a>':t};
