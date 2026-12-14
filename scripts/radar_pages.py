"""Pages for the three products on the site engine (scripts/sites.py): Stalled Sites, Exit Intelligence (beta) and
Early Warning. Built by products.build every time pages.py runs.

  /stalled-sites/              free tool: counts, borough table, the free top 10; the full list for Pro/Team via the
                               `sites` Edge Function (mode "stalled")
  /exit/                       free beta tool: competing for-sale homes around your finish date, the published test
  /products/stalled-sites/     product pages (status chips must stay honest)
  /products/monitor/#early-warning
  /products/exit/
The Early Warning portfolio report is hand-written at /early-warning/report/ (light A4, tyPDF), not generated here.
"""
import json, pathlib, html as H

ROOT = pathlib.Path(__file__).resolve().parent.parent
e = lambda s: H.escape(str(s if s is not None else ""), quote=True)  # noqa: E731


def _load(name):
    p = ROOT / "data" / name
    try:
        return json.loads(p.read_text()) if p.exists() else {}
    except Exception:  # noqa: BLE001
        return {}


TOKEN_JS = r"""function tyTok(){try{for(var i=0;i<localStorage.length;i++){var k=localStorage.key(i);if(/^sb-.*-auth-token$/.test(k)){var v=JSON.parse(localStorage.getItem(k));if(v&&v.access_token&&(!v.expires_at||v.expires_at*1000>Date.now()))return v.access_token}}}catch(e){}return null}
async function tySites(body){var C=window.TERRAYNE||{},t=tyTok();if(!t)return{ok:false,error:"signin"};try{var r=await fetch(C.supabaseUrl+"/functions/v1/sites",{method:"POST",headers:{"Content-Type":"application/json",apikey:C.supabaseAnonKey,Authorization:"Bearer "+t},body:JSON.stringify(body)});return await r.json()}catch(e){return{ok:false,error:"offline"}}}"""

SS_CSS = """<style>
.ss-st{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}.ss-st div{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px}
.ss-st b{display:block;font-family:var(--mono);font-size:24px;font-weight:500;color:#fff}.ss-st span{display:block;font-size:12.5px;color:#9fb0c8;margin-top:4px;line-height:1.45}
.ss-st div.hot{border-color:rgba(245,181,68,.55)}
@media(max-width:820px){.ss-st{grid-template-columns:repeat(2,minmax(0,1fr))}}
.ss-pill{display:inline-block;font-size:11px;letter-spacing:.06em;text-transform:uppercase;border-radius:999px;padding:2px 8px;border:1px solid var(--line);color:#c9d3e3;margin-right:6px;white-space:nowrap}
.ss-pill.high{border-color:#F5B544;color:#F5B544}.ss-pill.medium{border-color:#8FA3C4;color:#c9d3e3}.ss-pill.exp{border-color:#FF8A7A;color:#FF8A7A}
.ss-bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:14px 0}
.ss-bar select,.ss-bar input{background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:9px 11px;font:inherit;font-size:14px}
.ss-lock{border:1px dashed rgba(245,181,68,.5);border-radius:14px;padding:22px;background:rgba(245,181,68,.05)}
.ss-act{margin:6px 0 0;padding-left:18px}.ss-act li{margin:3px 0}
.ex-band{display:inline-block;font-family:var(--mono);font-size:13px;border-radius:999px;padding:4px 12px;border:1px solid}
.ex-low{color:#3DDC97;border-color:#3DDC97}.ex-moderate{color:#D8C9A3;border-color:#D8C9A3}.ex-high{color:#F5B544;border-color:#F5B544}.ex-veryhigh{color:#FF8A7A;border-color:#FF8A7A}
.ex-f{display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) auto;gap:10px;align-items:end}
.ex-f label{display:grid;gap:6px;font-size:13px;color:#9fb0c8}.ex-f input,.ex-f select{background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:10px 12px;font:inherit;font-size:14px;width:100%;box-sizing:border-box}
@media(max-width:820px){.ex-f{grid-template-columns:1fr 1fr}.ex-f .btn{grid-column:1/-1}}
.ex-fifths{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;align-items:end;height:150px;margin-top:10px}
.ex-fifths div{display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;font-size:11.5px;color:#9fb0c8;text-align:center}
.ex-fifths i{display:block;width:70%;border-radius:4px 4px 0 0;background:#8FA3C4}.ex-fifths i.neg{background:#FF8A7A}
.ew-card{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:8px 0;background:#0d1a2f}
.ew-card b{color:#fff}.ew-card small{display:block;color:#9fb0c8;margin-top:3px}
.ew-l{display:inline-block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;font-weight:600;margin-right:8px}
#ro .apc a:not(.btn),#xo .apc a:not(.btn),#po .apc a:not(.btn),#sd a:not(.btn),.ss-lock a:not(.btn){color:var(--accent)}.ew-act{color:#FF8A7A}.ew-watch{color:#F5B544}.ew-info{color:#8FA3C4}.ew-good{color:#3DDC97}
</style>"""


def _bl(name):
    try:
        import boroughs
        u = boroughs.url(name)
    except Exception:  # noqa: BLE001
        u = None
    return f'<a class="blk" href="{u}">{e(name)}</a>' if u else e(name)


# ---------------------------------------------------------------------------------------------- Stalled Sites tool
STALLED_JS = r"""<script src="/assets/config.js"></script><script>
(function(){var $=function(i){return document.getElementById(i)},E=function(t){return String(t==null?"":t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
""" + TOKEN_JS + r"""
var ST={"6m":"Expires within 6 months","12m":"Expires in 6–12 months","24m":"Expires in 1–2 years","later":"Over 2 years left","expired":"Expired in the last year"};
var SG={quiet:"No applications since approval",readying:"Being readied",replanning:"Being re-planned",claimed:"Start claimed",unknown:"Not checked"};
function bl(n){return window.tyBoroughLink?tyBoroughLink(n,E):E(n)}
function gs(q){return "https://www.google.com/search?q="+encodeURIComponent(q)}
function rdy(r){if(!r)return "Not checked";return E(r.label)+(r.discharges?" · "+r.discharges+" condition discharge"+(r.discharges>1?"s":"")+" ("+r.approved+" approved"+(r.pending?", "+r.pending+" pending":"")+(r.refused?", "+r.refused+" refused":"")+")":"")+(r.pre?" · "+r.pre+" pre-start conditions":"")+(r.s106?" · section 106 agreement":"")+' · <a href="/readiness/?ref='+encodeURIComponent(r.ref||"")+'">details →</a>'}
function coh(c){if(!c)return '';var st=(c.status||'').replace(/-/g,' '),bad=(st&&st!=='active')||c.insolvency,x=[];
 x.push(bad?'<span style="color:#ff8a7a">'+(st&&st!=='active'?E(st):'insolvency history')+'</span>':'active');
 if(c.accounts_overdue)x.push('<span style="color:#ff8a7a">accounts overdue</span>');
 if(c.lenders&&c.lenders.length)x.push('lent against by '+c.lenders.map(E).join(', ')+(c.charges_outstanding>c.lenders.length?' ('+c.charges_outstanding+' charges)':''));
 else if(c.charges_outstanding===0)x.push('no outstanding charges');
 return '<br><span style="font-size:13px">Company: '+x.join(' · ')+'</span>'}
function own(L){if(!L||!L.length)return '<dt>Likely owner</dt><dd style="color:#9fb0c8">Not shown: no company owner could be confirmed from HM Land Registry’s data (the land may belong to a person, or the evidence wasn’t strong enough)</dd>';
 return '<dt>Likely owner</dt><dd>'+L.map(function(o){return '<b>'+E(o.name)+'</b>'+(o.overseas?' · overseas company'+(o.country?' ('+E(o.country)+')':''):'')+(o.ch?' · <a href="'+E(o.ch)+'" target="_blank" rel="noopener">Companies House '+E(o.co)+'</a>':'')+coh(o.company)+
  '<br><span style="color:#9fb0c8;font-size:13px">Evidence: '+E(o.how)+' · freehold title'+(o.titles.length>1?'s ':' ')+o.titles.map(function(t){return E(t.t)}).join(", ")+'</span>'+
  (o.titles.some(function(t){return t.p})?'<br><span style="font-size:13px">Price paid: '+o.titles.filter(function(t){return t.p}).map(function(t){return '£'+Number(t.p).toLocaleString("en-GB")+(t.d?' ('+E(t.d)+')':'')}).join(", ")+' <span style="color:#9fb0c8">as recorded on the title</span></span>':'')+
  (o.london_titles>1?'<br><span style="font-size:13px">Holds '+Number(o.london_titles).toLocaleString("en-GB")+' London titles in its own name</span>':'')}).join("<br>")+
  '<br><span style="color:#9fb0c8;font-size:12px">From HM Land Registry’s company ownership data. Shown only where several pieces of evidence agree'+(L.length>1?'; the site may cover more than one title':'')+'. The title register (£7) is the legal record.</span></dd>'}
function row(x){if(x.readiness)x.readiness.ref=x.ref;var dl=Math.round((new Date(x.expiry)-Date.now())/864e5),left=dl<0?'<span class="ss-pill exp">expired '+(dl>-45?(-dl)+' days':Math.round(-dl/30.44)+' mo')+' ago</span>':'<span class="ss-pill'+(dl<=183?' high':'')+'">'+(dl<45?dl+' days':Math.round(dl/30.44)+' mo')+' left</span>';
 var acts=(x.activity||[]).map(function(a){return '<li>'+E(a.date)+' · '+E(a.label)+' · ref '+E(a.ref)+(a.text?'<br><span style="color:#9fb0c8">'+E(a.text)+'</span>':'')+'</li>'}).join("");
 return '<details class="xd"><summary class="xs"><b>'+E(x.site||x.ref)+'</b><span><span class="ss-pill '+E(x.priority)+'">'+E(x.priority)+' priority</span>'+left+bl(x.lpa)+' · '+Number(x.homes).toLocaleString("en-GB")+' homes · '+E(SG[x.signal]||x.signal)+'</span></summary>'+
  '<div class="xb"><ul class="ss-act">'+(x.reasons||[]).map(function(r){return "<li>"+E(r)+"</li>"}).join("")+'</ul>'+
  '<dl class="xdl"><dt>Permission</dt><dd>'+E(x.type)+' · ref <span class="mono">'+E(x.ref)+'</span> · decided '+E(x.decision)+'</dd><dt>Expiry</dt><dd>'+E(x.expiry)+' ('+(x.expiry_src==="recorded"?"the borough’s recorded lapse date":"estimated: 3 years from the decision")+')</dd>'+
  (x.postcode?'<dt>Postcode</dt><dd>'+E(x.postcode)+'</dd>':'')+(FULL?own(x.owners):'<dt>Likely owner</dt><dd style="color:#9fb0c8">From HM Land Registry, with Pro and Team</dd>')+(x.ownership?'<dt>Land</dt><dd>'+E(x.ownership)+' ownership (planning record)</dd>':'')+(x.affordable_pct!=null?'<dt>Affordable</dt><dd>'+E(x.affordable_pct)+'%</dd>':'')+(x.tall?'<dt>Height</dt><dd>Tall building (7+ storeys or 18 m+)</dd>':'')+
  '<dt>Readiness</dt><dd>'+rdy(x.readiness)+'</dd>'+
  '<dt>Since approval</dt><dd>'+(acts?'<ul class="ss-act">'+acts+'</ul>':'No applications recorded on or next to the site')+'</dd></dl>'+
  (x.desc?'<p style="color:#9fb0c8">'+E(x.desc)+'</p>':'')+
  '<p><a href="'+gs(x.ref+" "+x.lpa+" planning")+'" target="_blank" rel="noopener">Council record (search) →</a> · <a href="https://search-property-information.service.gov.uk/" target="_blank" rel="noopener">HM Land Registry title search →</a> · <a href="/timeline/">Time this scheme →</a></p></div></details>'}
var FULL=null;
function draw(){var L=FULL||[],b=$("fb").value,s=$("fs").value,g=$("fg").value,p=$("fp").value,h=+$("fh").value||0,q=$("fq").value.trim().toLowerCase();
 var R=L.filter(function(x){return(!b||x.lpa===b)&&(!s||x.stage===s)&&(!g||x.signal===g)&&(!p||x.priority===p)&&x.homes>=h&&(!q||(x.site+" "+x.ref+" "+(x.postcode||"")).toLowerCase().indexOf(q)>=0)});
 $("fn").textContent=R.length.toLocaleString("en-GB")+" of "+L.length.toLocaleString("en-GB")+" sites · "+R.reduce(function(a,x){return a+x.homes},0).toLocaleString("en-GB")+" homes";
 $("fl").innerHTML=R.slice(0,300).map(row).join("")+(R.length>300?'<p class="pd-note">Showing the first 300. Narrow the filters or download the CSV for all of them.</p>':'')}
function csv(){var L=(FULL||[]).map(function(x){var o=(x.owners||[])[0];var c=(o&&o.company)||{};return Object.assign({},x,{owner:o?o.name:"",owner_company_no:o?o.co:"",owner_status:c.status||"",owner_lenders:(c.lenders||[]).join("; "),owner_evidence:o?o.how:"",owner_price_paid:o?((o.titles||[]).filter(function(t){return t.p}).map(function(t){return t.p}).join("; ")):"",owner_london_titles:o?(o.london_titles||""):""})}),cols=["priority","stage","months_left","lpa","ref","site","postcode","homes","type","decision","expiry","expiry_src","signal","ownership","owner","owner_company_no","owner_status","owner_lenders","owner_evidence","owner_price_paid","owner_london_titles","affordable_pct","lat","lon"];
 var t=[cols.join(",")].concat(L.map(function(x){return cols.map(function(c){var v=String(x[c]==null?"":x[c]);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v}).join(",")})).join("\n");
 var a=document.createElement("a");a.href=URL.createObjectURL(new Blob([t],{type:"text/csv"}));a.download="terrayne-stalled-sites.csv";a.click();if(window.tyTrack)tyTrack("stalled_csv")}
fetch("/data/stalled.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){if(!d||!d.totals)return;
 $("ffree").innerHTML=(d.free||[]).map(row).join("")||'<p class="pd-note">No sites in this week’s free selection.</p>';
 $("fgen").textContent="Updated "+d.generated+" from the GLA Planning London Datahub.";
 tySites({mode:"stalled"}).then(function(r){if(r&&r.ok){FULL=r.sites;$("flock").style.display="none";$("ffull").style.display="";
   var bs={};FULL.forEach(function(x){bs[x.lpa]=1});$("fb").innerHTML='<option value="">All boroughs</option>'+Object.keys(bs).sort().map(function(b){return "<option>"+E(b)+"</option>"}).join("");
   ["fb","fs","fg","fp","fh"].forEach(function(i){$(i).onchange=draw});$("fq").oninput=draw;$("fcsv").onclick=csv;draw()}
  else{$("flock").querySelector(".why").textContent=r&&r.error==="plan"?"Your plan doesn’t include the full list yet.":"Sign in on Pro or Team to see every site."}})}).catch(function(){});
})();</script>"""


def stalled_tool(pages_mod, CSS):
    d = _load("stalled.json")
    T = d.get("totals") or {}
    st = d.get("stages") or {}
    sg = d.get("signals") or {}
    n = lambda k: f'{(st.get(k) or {}).get("sites", 0):,}'  # noqa: E731
    hm = lambda k: f'{(st.get(k) or {}).get("homes", 0):,}'  # noqa: E731
    rows = "".join(f'<tr><td>{_bl(b["lpa"])}</td><td class="n">{b["sites"]:,}</td><td class="n">{b["homes"]:,}</td><td class="n">{b["expiring12"]:,}</td><td class="n">{b["high"]:,}</td></tr>'
                   for b in (d.get("boroughs") or []) if b.get("sites"))
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/products/stalled-sites/">Stalled Sites</a> › This week</div>
<span class="st-chip st-live">Live</span> <span class="eyebrow" style="margin-left:10px">Terrayne Stalled Sites</span>
<h1>London sites with permission, and no start.</h1>
<p class="ap-lead">Every approved London scheme of 10+ homes with no start recorded by the borough, ranked by how close its permission is to running out and whether anything has happened on the site since. Top 10 free; every site on Pro and Team.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="lv-k">
<div><b>{T.get("sites", 0):,}</b><span>approved schemes with no start recorded</span></div>
<div><b>{T.get("homes", 0):,}</b><span>homes in them</span></div>
<div><b>{T.get("expiring12", 0):,}</b><span>expire within 12 months ({T.get("expiring12_homes", 0):,} homes)</span></div>
<div><b>{T.get("high", 0):,}</b><span>high priority: expiring soon, nothing applied for since approval</span></div></div>
<div class="ss-st" style="margin-top:12px">
<div class="hot"><b>{n("6m")}</b><span>expire within 6 months · {hm("6m")} homes</span></div>
<div class="hot"><b>{n("12m")}</b><span>in 6–12 months · {hm("12m")} homes</span></div>
<div><b>{n("24m")}</b><span>in 1–2 years · {hm("24m")} homes</span></div>
<div><b>{n("later")}</b><span>over 2 years left · {hm("later")} homes</span></div>
<div><b>{n("expired")}</b><span>expired in the last year, no start recorded · {hm("expired")} homes</span></div></div>
<p class="pd-note">Since approval: {sg.get("quiet", 0):,} have had no applications on the site, {sg.get("readying", 0):,} are being readied (conditions or reserved matters submitted), {sg.get("replanning", 0):,} are being re-planned, and {sg.get("claimed", 0):,} have had a lawful-start certificate applied for.</p></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">This week’s free 10</h2>
<p class="pd-note" id="fgen">High and medium priority sites of 20+ homes whose permission expires within 12 months. Tap one for the evidence.</p>
<div class="apc xl" id="ffree"><p class="pd-note">Loading…</p></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">Every stalled site</h2>
<div class="ss-lock" id="flock" style="margin-top:12px"><div class="eyebrow">Pro and Team</div><h3 style="margin:6px 0 6px">All {T.get("sites", 0):,} sites, filterable, with a CSV.</h3>
<p class="why" style="color:#c9d3e3;margin:0 0 12px">Sign in on Pro or Team to see every site.</p>
<div class="ap-cta"><a class="btn" href="/account.html?signup" data-ev="stalled_upgrade">Start free, then upgrade</a><a class="btn ghost" href="/account.html">Sign in</a><a class="btn ghost" href="/#pricing">See plans</a></div></div>
<div id="ffull" style="display:none"><div class="ss-bar"><select id="fb" aria-label="Borough"></select>
<select id="fs" aria-label="Expiry"><option value="">Any expiry</option><option value="6m">Within 6 months</option><option value="12m">6–12 months</option><option value="24m">1–2 years</option><option value="later">Over 2 years</option><option value="expired">Expired in the last year</option></select>
<select id="fg" aria-label="Activity"><option value="">Any activity</option><option value="quiet">No applications since approval</option><option value="readying">Being readied</option><option value="replanning">Being re-planned</option><option value="claimed">Start claimed</option></select>
<select id="fp" aria-label="Priority"><option value="">Any priority</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select>
<select id="fh" aria-label="Homes"><option value="0">Any size</option><option value="20">20+ homes</option><option value="50">50+ homes</option><option value="150">150+ homes</option><option value="500">500+ homes</option></select>
<input id="fq" placeholder="Search site, ref or postcode" aria-label="Search"><button class="btn ghost" id="fcsv" type="button">Download CSV</button></div>
<p class="pd-note" id="fn" style="margin-top:0"></p><div class="apc xl" id="fl"></div></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">By borough</h2>
<div class="apc" style="margin-top:12px;overflow-x:auto"><table class="cal" style="width:100%"><tr><th>Borough</th><th>Sites</th><th>Homes</th><th>Expire within 12 months</th><th>High priority</th></tr>{rows}</table></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">How to read it</div><ul class="pd-list">
<li><b>No start recorded is not the same as not started.</b> A lawful start can be a small piece of work, and boroughs record starts late. Check before you act.</li>
<li><b>Expiry</b> is the borough’s recorded lapse date where it has one, otherwise 3 years from the decision. Councils can set a different time limit: the decision notice is the legal word.</li>
<li><b>Priority</b>: high means the permission expires within 12 months (or did in the last year), nothing has been applied for on the site since approval, and it has 20+ homes. Medium covers other quiet or re-planned sites within 2 years.</li>
<li><b>Likely owners</b> (Pro and Team) come from HM Land Registry’s data on land owned by UK and overseas companies, matched to each site by address, with the title number. Land owned by people isn’t in that data and is never shown. An owner is shown only where several pieces of evidence agree (the site’s own name or house number in the title address, the same postcode, a whole freehold title); otherwise none is shown. The title register (a small fee) is the legal record. Contains HM Land Registry data © Crown copyright and database right, used under HM Land Registry’s licence for this data.</li></ul></div>
<div class="apc"><div class="eyebrow">Where it comes from</div><ul class="pd-list">
<li>Every London permission of 10+ net new homes decided since 2013, from the GLA Planning London Datahub (London Development Database fields boroughs fill in)</li>
<li>Recorded starts and completions for each scheme and for each home</li>
<li>Applications made within about 60 m of each site since its approval: conditions discharged, reserved matters, amendments, a lawful-start certificate, a new scheme</li>
<li>Borough start rates from <a href="/timeline/">Terrayne Timeline</a>. Rebuilt every Monday.</li></ul></div></div></section>'''
    return pages_mod.page("Stalled Sites: London permissions with no start, and when they expire | Terrayne",
                          "Every approved London scheme of 10+ homes with no recorded start, ranked by how close its permission is to expiring and what has happened on the site since.",
                          "/stalled-sites/", CSS + SS_CSS + body + STALLED_JS)


# ---------------------------------------------------------------------------------------------- Exit tool (beta)
EXIT_JS = r"""<script src="/assets/config.js"></script><script>
(function(){var $=function(i){return document.getElementById(i)},E=function(t){return String(t==null?"":t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
""" + TOKEN_JS + r"""
var X=null,T=null;
function km(a,b,c,d){var r=Math.PI/180;return Math.hypot((d-b)*r*Math.cos((a+c)/2*r),(c-a)*r)*6371}
function qk(dd){return dd.getFullYear()+"-Q"+(Math.floor(dd.getMonth()/3)+1)}
function money(v){return v?"£"+Math.round(v/1000).toLocaleString("en-GB")+"k":"–"}
function cal(lpa,homes,st){if(!T)return null;var bd=homes<50?"10-49":homes<150?"50-149":homes<500?"150-499":"500+",c=T.calibration||{},f=c.p50_factor||1;
 function g(s){var b=(((T.boroughs||{})[lpa]||{}).bands||{})[bd];b=b&&b[s]&&b[s].n>=8?b[s]:((T.bands||{})[bd]||{})[s];return b&&b.p50?b.p50*f:null}
 var pre=g("prestart"),bld=g("build");if(!bld)return null;var days=st==="started"?bld/2:(pre||0)+bld;return new Date(Date.now()+days*864e5)}
async function geo(q){q=q.trim();var pc=/^[A-Za-z]{1,2}\d[A-Za-z\d]?\s*\d[A-Za-z]{2}$/.test(q);
 var r=await fetch(pc?"https://api.postcodes.io/postcodes/"+encodeURIComponent(q):"https://api.postcodes.io/places?limit=1&q="+encodeURIComponent(q)).then(function(r){return r.ok?r.json():null}).catch(function(){return null});
 if(!r||!r.result)return null;var x=pc?r.result:r.result[0];if(!x)return null;
 if(!pc){var n=await fetch("https://api.postcodes.io/postcodes?lon="+x.longitude+"&lat="+x.latitude+"&limit=1").then(function(r){return r.json()}).catch(function(){return null});var y=n&&n.result&&n.result[0];return y?{lat:y.latitude,lon:y.longitude,lpa:y.admin_district,pc:y.postcode}:null}
 return{lat:x.latitude,lon:x.longitude,lpa:x.admin_district,pc:x.postcode}}
function read(lat,lon,fin,own){var qs=X.quarters,k=qk(fin),qi=qs.indexOf(k);if(qi<0)qi=k<qs[0]?0:qs.length-1;
 var comp=0,started=0,byq=qs.map(function(){return[0,0]});
 X.cells.forEach(function(c){if(km(lat,lon,c.lat,c.lon)<=1.5){for(var i in c.q){var v=c.q[i];byq[+i][0]+=v[0];byq[+i][1]+=v[1];if(Math.abs(+i-qi)<=4){comp+=v[0]+v[1];started+=v[0]}}}});
 comp=Math.max(0,comp-own);var sold=0,nb=[],rs=[];
 for(var s in X.sectors){var v=X.sectors[s];if(v[2]&&km(lat,lon,v[0],v[1])<=1.5){sold+=v[2];if(v[3])nb.push(v[3]);if(v[5])rs.push(v[5])}}
 if(X.sales_basis!=="per year")sold/=2;var med=function(a){a.sort(function(x,y){return x-y});return a.length?a[Math.floor(a.length/2)]:null};
 var b=X.bands||{},ratio=sold>=10?comp/sold:null,band=ratio==null?null:ratio<=b.p50?"low":ratio<=b.p75?"moderate":ratio<=b.p90?"high":"very high";
 return{qi:qi,comp:comp,started:started,sold:sold,ratio:ratio,band:band,byq:byq,nb:med(nb),rs:med(rs)}}
function chart(R,qs){var W=900,Hh=230,pl=48,pb=30,pt=12,n=qs.length,mx=1;R.byq.forEach(function(v){mx=Math.max(mx,v[0]+v[1])});
 var bw=(W-pl-8)/n,g="";for(var t=0;t<=3;t++){var v=mx*t/3,y=pt+(Hh-pt-pb)*(1-v/mx);g+='<line x1="'+pl+'" x2="'+W+'" y1="'+y+'" y2="'+y+'" stroke="#1e2c46"/><text x="'+(pl-6)+'" y="'+(y+4)+'" text-anchor="end" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+Math.round(v).toLocaleString("en-GB")+'</text>'}
 var lo=Math.max(0,R.qi-4),hi=Math.min(n-1,R.qi+4);g+='<rect x="'+(pl+lo*bw)+'" y="'+pt+'" width="'+((hi-lo+1)*bw)+'" height="'+(Hh-pt-pb)+'" fill="rgba(245,181,68,.07)"/>';
 R.byq.forEach(function(v,i){var x=pl+i*bw+bw*.18,w=bw*.64,h0=(Hh-pt-pb)*v[0]/mx,h1=(Hh-pt-pb)*v[1]/mx,yb=Hh-pb;
  g+='<rect x="'+x+'" y="'+(yb-h0)+'" width="'+w+'" height="'+h0+'" fill="#F5B544"><title>'+qs[i]+': '+Math.round(v[0])+' under construction</title></rect><rect x="'+x+'" y="'+(yb-h0-h1)+'" width="'+w+'" height="'+h1+'" fill="#8FA3C4"><title>'+qs[i]+': '+Math.round(v[1])+' approved, weighted by start rate</title></rect>';
  if(/Q1$/.test(qs[i]))g+='<text x="'+(pl+i*bw)+'" y="'+(Hh-10)+'" text-anchor="start" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+qs[i].slice(0,4)+'</text>'});
 g+='<line x1="'+(pl+R.qi*bw+bw/2)+'" x2="'+(pl+R.qi*bw+bw/2)+'" y1="'+pt+'" y2="'+(Hh-pb)+'" stroke="#fff" stroke-dasharray="3 3"/><text x="'+(pl+R.qi*bw+bw/2+4)+'" y="'+(pt+11)+'" fill="#fff" font-size="11">your finish</text>';
 return '<svg viewBox="0 0 '+W+' '+Hh+'" style="width:100%;height:auto" role="img" aria-label="Competing for-sale homes finishing within 1.5 km, by quarter">'+g+'</svg>'}
async function run(ev){if(ev)ev.preventDefault();var o=$("xo");o.innerHTML='<p class="pd-note">Working it out…</p>';
 var g=await geo($("xq").value);if(!g){o.innerHTML='<p class="pd-note">Couldn’t find that place. Try a full London postcode.</p>';return}
 var homes=+$("xh").value||50,st=$("xs").value,fv=$("xf").value,fin=fv?new Date(fv+"-15"):cal(g.lpa,homes,st);
 if(!fin){o.innerHTML='<p class="pd-note">Add a finish month.</p>';return}
 var own=Math.round(homes*(X.sale_share||.65)),R=read(g.lat,g.lon,fin,0),qs=X.quarters;
 var cls={"low":"ex-low","moderate":"ex-moderate","high":"ex-high","very high":"ex-veryhigh"}[R.band]||"";
 var share=R.sold>=10?Math.round(own/R.sold*100):null,prem=R.nb&&R.rs?Math.round((R.nb/R.rs-1)*100):null;
 var why=[];if(R.ratio!=null){why.push("About "+Math.round(R.comp).toLocaleString("en-GB")+" for-sale homes are forecast to finish within 1.5 km in the year either side of "+fin.toLocaleDateString("en-GB",{month:"short",year:"numeric"})+" ("+Math.round(R.started).toLocaleString("en-GB")+" of them already under construction).");
  why.push("The area records about "+Math.round(R.sold).toLocaleString("en-GB")+" new-build sales a year (HM Land Registry, standard sales). That puts the pressure "+(R.band==="low"?"below":R.band==="moderate"?"around":"above")+" the London middle for schemes like this.");
  if(fin-Date.now()>3*365*864e5)why.push("Your finish is more than three years away: schemes not yet approved aren’t counted, so competing supply that far out is understated.");
  if(share!=null)why.push("Your "+own.toLocaleString("en-GB")+" for-sale homes (estimated from "+homes+" in total) would be about "+share+"% of a year’s local new-build sales on their own.");}
 else why.push("Too few new-build sales are recorded within 1.5 km to read exit pressure here.");
 o.innerHTML='<div class="apc"><div class="eyebrow">'+E(g.pc)+' · '+bl(g.lpa)+' · finish '+fin.toLocaleDateString("en-GB",{month:"short",year:"numeric"})+(fv?"":" (Terrayne Timeline estimate)")+'</div>'+
  '<h3 style="margin:8px 0 10px">Exit pressure: '+(R.band?'<span class="ex-band '+cls+'">'+E(R.band)+'</span>':'not enough data')+' <span class="st-chip st-beta" style="vertical-align:middle">Beta</span></h3>'+
  '<div class="lv-k"><div><b>'+Math.round(R.comp).toLocaleString("en-GB")+'</b><span>competing for-sale homes finishing within a year of yours, within 1.5 km</span></div><div><b>'+Math.round(R.started).toLocaleString("en-GB")+'</b><span>of them already under construction</span></div><div><b>'+Math.round(R.sold).toLocaleString("en-GB")+'</b><span>new-build sales recorded a year within 1.5 km</span></div><div><b>'+money(R.nb)+'</b><span>local new-build median'+(prem!=null?' · '+(prem>=0?"+":"")+prem+'% on resales':'')+'</span></div></div>'+
  '<ul class="pd-list" style="margin-top:12px">'+why.map(function(w){return "<li>"+E(w)+"</li>"}).join("")+'</ul>'+
  '<div style="margin-top:14px">'+chart(R,qs)+'</div><p class="pd-note">Amber: homes in schemes already under construction. Slate: approved schemes, counted at their borough’s 3-year start rate. Shaded: the year either side of your finish.</p>'+
  '<div id="xn" style="margin-top:14px"></div></div>';
 function bl(n){return window.tyBoroughLink?tyBoroughLink(n,E):E(n)}
 if(window.tyTrack)tyTrack("exit_check",R.band||"none");
 tySites({mode:"exit",lat:g.lat,lon:g.lon,finish:fin.toISOString().slice(0,10)}).then(function(r){var el=$("xn");if(!el)return;
  if(r&&r.ok){el.innerHTML='<div class="eyebrow">The competing schemes</div>'+(r.named.length?'<div class="xl">'+r.named.map(function(p){return '<details class="xd"><summary class="xs"><b>'+E(p.site||p.ref)+'</b><span>'+E(p.lpa)+' · '+p.sale.toLocaleString("en-GB")+' for-sale homes'+(p.est?' (estimated)':'')+' · '+(p.state==="started"?"under construction":"approved, not started")+' · '+p.km+' km · expected '+E(p.exp.slice(0,7))+'</span></summary><div class="xb"><dl class="xdl"><dt>Reference</dt><dd class="mono">'+E(p.ref)+'</dd><dt>Expected finish</dt><dd>'+E(p.exp)+' (worst case '+E(p.worst)+')</dd>'+(p.intended_finish?'<dt>Developer’s intended finish</dt><dd>'+E(p.intended_finish)+'</dd>':'')+(p.rent?'<dt>Build to rent</dt><dd>'+p.rent+' homes (not counted as for-sale)</dd>':'')+'</dl></div></details>'}).join("")+'</div>':'<p class="pd-note">No large competing schemes due in that window.</p>')}
  else el.innerHTML='<div class="ss-lock"><b>See the schemes behind the number.</b> <span style="color:#c9d3e3">Pro and Team show each competing scheme, its expected and worst-case finish and how many homes are for sale.</span> <a href="/account.html" style="color:var(--accent)">Sign in</a> · <a href="/#pricing" style="color:var(--accent)">See plans</a></div>'})}
Promise.all([fetch("/data/exit.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}),fetch("/data/timeline.json").then(function(r){return r.ok?r.json():null})]).then(function(a){X=a[0];T=a[1];
 if(!X||!X.cells){$("xo").innerHTML='<p class="pd-note">Exit data is being built. Please check back shortly.</p>';return}
 $("xform").onsubmit=run;var d=new Date();d.setMonth(d.getMonth()+30);$("xf").placeholder=d.toISOString().slice(0,7);
 var t=X.test;if(t&&t.summary){$("xt").innerHTML='<p style="color:#c9d3e3;line-height:1.6;margin:8px 0 0"><b>'+E(t.summary)+'</b></p>'+(t.fifths?'<div class="ex-fifths">'+t.fifths.map(function(f,i){var mx=Math.max.apply(0,t.fifths.map(function(x){return Math.abs(x.rel_change_pts)}))||1;return '<div><span>'+(f.rel_change_pts>=0?"+":"")+f.rel_change_pts+'</span><i class="'+(f.rel_change_pts<0?"neg":"")+'" style="height:'+Math.max(4,Math.abs(f.rel_change_pts)/mx*100)+'px"></i>'+["Lowest","2nd","3rd","4th","Highest"][i]+' fifth</div>'}).join("")+'</div><p class="pd-note">New-build price change over the next year, minus the local resale change, in percentage points, by fifth of competing supply. '+E(t.n.toLocaleString("en-GB"))+' sector-years, '+E(t.years)+'. Rank correlation '+E(t.spearman)+'.</p>':'')}
 else $("xt").innerHTML='<p class="pd-note">The first test is running. Its result will appear here.</p>'}).catch(function(){});
})();</script>"""


def exit_tool(pages_mod, CSS):
    x = _load("exit.json")
    P = x.get("pipeline") or {}
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/products/exit/">Exit Intelligence</a> › Exit check</div>
<span class="st-chip st-beta">Beta · free while in beta</span> <span class="eyebrow" style="margin-left:10px">Terrayne Exit Intelligence</span>
<h1>When your homes finish, who else will be selling?</h1>
<p class="ap-lead">A scheme can finish on time and still struggle to sell. Exit counts the for-sale homes forecast to finish near yours around the same time, against how many new homes the area actually sells, and publishes a test of whether that has mattered before.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="apc">
<form id="xform" class="ex-f"><label>Postcode or place<input id="xq" value="CR0 1LF" required></label>
<label>Homes in your scheme<input id="xh" type="number" min="10" max="5000" value="120"></label>
<label>Stage<select id="xs"><option value="approved">Approved, not started</option><option value="started">Under construction</option></select></label>
<label>Finish month (optional)<input id="xf" type="month"></label><button class="btn" type="submit">Check exit pressure</button></form>
<p class="pd-note" style="margin-top:10px">Leave the finish month empty and Terrayne Timeline estimates it from what similar schemes in the borough actually took.</p></div>
<div id="xo" style="margin-top:14px"></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="lv-k">
<div><b>{P.get("sale", 0):,}</b><span>for-sale homes in London schemes approved or under construction</span></div>
<div><b>{P.get("rent", 0):,}</b><span>build-to-rent homes (counted separately)</span></div>
<div><b>{P.get("schemes", 0):,}</b><span>schemes with a forecast finish</span></div>
<div><b>{P.get("started", 0):,}</b><span>of them already under construction</span></div></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc"><div class="eyebrow">The test · has competing supply mattered before?</div>
<div id="xt"><p class="pd-note">Loading…</p></div>
<div class="eyebrow" style="margin-top:16px">What it takes to leave beta</div><ul class="pd-list">
<li>The historical test shows a clear effect: the gap between the highest and lowest fifth, with a 95% range that excludes zero.</li>
<li>A year of logged forward reads that confirm it, published here whatever they show.</li></ul></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">How it works</div><ul class="pd-list">
<li><b>Competing supply</b>: for-sale homes (market sale and discount market sale, from each scheme’s recorded unit tenures) in every London scheme of 10+ homes that is approved or under construction, with a Terrayne Timeline finish date. Approved schemes count at their borough’s 3-year start rate.</li>
<li><b>Absorption</b>: new-build homes sold within 1.5 km per year, from HM Land Registry, averaged over the latest three years it has largely filled in (recent months are under-registered).</li>
<li><b>Pressure</b> is the first over the second, for the year either side of your finish, compared with the same measure across London’s pipeline: low (below the middle), moderate, high (top quarter), very high (top tenth).</li></ul></div>
<div class="apc"><div class="eyebrow">Limits, honestly</div><ul class="pd-list">
<li>Land Registry records new-build sales months after completion and leaves out bulk and build-to-rent sales, so absorption is understated everywhere. Read the bands, not the raw ratio.</li>
<li>Finish dates are forecasts; boroughs record starts and completions late. Only schemes already approved are counted, so pressure more than about three years out is understated.</li>
<li>It doesn’t yet know reservation rates, prices achieved or incentives. It is information, not advice, and not a valuation.</li></ul></div></div></section>'''
    return pages_mod.page("Exit Intelligence (beta): competing new homes when your London scheme finishes | Terrayne",
                          "How many for-sale homes will finish near your London scheme around the same time, against how many new homes the area sells. Free beta, with a published test.",
                          "/exit/", CSS + SS_CSS + body + EXIT_JS)


# ---------------------------------------------------------------------------------------------- product pages

def early_warning_section():
    """Early Warning, shown on the Monitor product page (/products/monitor/#early-warning)."""
    return '''<section class="ap-s" id="early-warning" style="padding-top:8px"><div class="wrap"><div class="eyebrow">Early Warning · Team and licences</div><h2 style="margin:6px 0 8px">Know which loans are turning before your borrower tells you.</h2><p class="ap-sub">Every site in your book is matched to its own planning permission and checked every morning. Every warning shows its source and date.</p></div><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">What it checks, every morning</div><ul class="pd-list">
<li><b>The permission</b>: matched by your planning reference, or the nearest approved scheme of the same size. Start or completion recorded, expiry with no start, superseded, the developer’s own intended start passed.</li>
<li><b>Readiness</b>: every condition discharge, reserved matters application and change that names the permission, and whether pre-start conditions look cleared.</li>
<li><b>The site</b>: every application on or next to it: conditions discharged (good), amendments, reserved matters, a lawful-start certificate, a new scheme; committee dates and appeals.</li>
<li><b>The programme</b>: Terrayne’s expected and worst-case finish against your finish date, and grade moves.</li>
<li><b>The land owner</b>: the company that owns the site, where HM Land Registry’s data confirms it, its standing at Companies House, and whether it’s your borrower.</li>
<li><b>The borrower</b> (with its company number): status, overdue accounts or confirmation statement, insolvency, new or satisfied charges, director resignations, Gazette notices.</li>
<li><b>The exit</b> (beta): competing for-sale homes finishing nearby around the same time, with the largest schemes named.</li></ul></div>
<div class="apc"><div class="eyebrow">How it reads</div>
<div class="ew-card"><span class="ew-l ew-act">Act</span><b>Permission expires within 6 months, no start recorded</b><small>Example · Borough planning record (GLA Planning London Datahub) · ref and date shown</small></div>
<div class="ew-card"><span class="ew-l ew-watch">Watch</span><b>Your finish date is 7 months earlier than the typical London scheme like this</b><small>Example · Terrayne Timeline</small></div>
<div class="ew-card"><span class="ew-l ew-watch">Watch</span><b>Borrower’s accounts are overdue</b><small>Example · Companies House · due date shown</small></div>
<div class="ew-card"><span class="ew-l ew-good">Good</span><b>Conditions being discharged (getting ready to start)</b><small>Example · Borough planning record · ref shown</small></div>
<p class="pd-note">Examples of the format. Real warnings link to their source.</p></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">What you get</div><ul class="pd-list">
<li><b>Your book on one screen</b> in the Dashboard: every site’s warnings, grade, finish and exit pressure</li>
<li><b>An email</b> the morning something new needs acting on or watching</li>
<li><b>A portfolio report</b> (A4 PDF) for credit committee: what changed, what needs review, and why</li>
<li><b>CSV upload</b> with planning reference, borrower company number and your finish date (all optional)</li></ul></div>
<div class="apc"><div class="eyebrow">Built to sit beside your systems</div><ul class="pd-list">
<li>Terrayne doesn’t manage loans, drawdowns or monitoring surveyors. It tells you what public records say about the development and the borrower</li>
<li>Independent: Terrayne doesn’t lend, build or broker</li>
<li>Honest about limits: “no start recorded” isn’t “not started”, and a charge at Companies House may not relate to your site</li>
<li>Included in Team (£99 a month) and every institutional licence (from £6,000 a year)</li></ul></div></div></section>'''


def product_pages(pages_mod, CSS, hero, today_next, more, e_):
    out = {}
    d = _load("stalled.json"); T = d.get("totals") or {}
    x = _load("exit.json"); P = x.get("pipeline") or {}; t = x.get("test") or {}

    body = hero(e_, "stalled-sites", "For developers, land agents and funds", "Find the London sites that have permission and haven’t started.",
                "Every approved London scheme of 10+ homes with no start recorded, ranked by how close its permission is to running out and whether anything has happened on the site since approval. Rebuilt every week from the boroughs’ own records.",
                '<a class="btn" href="/stalled-sites/" data-ev="stalled_open">See this week’s stalled sites</a><a class="btn ghost" href="/#pricing">See plans</a>')
    body += f'''<section class="ap-s" style="padding-top:8px"><div class="wrap"><div class="pd-k">
<div><b>{T.get("sites", 0):,}</b><span>approved schemes with no start recorded</span></div>
<div><b>{T.get("homes", 0):,}</b><span>homes with permission waiting</span></div>
<div><b>{T.get("expiring12", 0):,}</b><span>permissions expiring within 12 months</span></div>
<div><b>{T.get("high", 0):,}</b><span>high priority this week</span></div></div></div></section>'''
    body += today_next(["<b>Every stalled site</b> (Pro and Team), filterable by borough, expiry, size, activity and priority, with a CSV",
                        "<b>Expiry</b> from the borough’s recorded lapse date, or 3 years from the decision where none is recorded",
                        "<b>What has happened on the site since approval</b>: conditions discharged, reserved matters, amendments, a lawful-start certificate or a new scheme",
                        "<b>Readiness</b> for each site: applications to discharge its conditions, reserved matters and changes that name the permission, with their outcome",
                        "<b>A plain-English read</b> for each site, with its borough’s start rate and links to the council record and the Land Registry",
                        "<b>Likely owners</b> (Pro and Team): the company that owns the land, from HM Land Registry’s company ownership data, matched by address with its title number and Companies House link",
                        "<b>The free 10</b>, every week, for anyone"],
                       [
                        "<b>Alerts</b> when a site near your watchlist stalls, nears expiry or shows signs of life",
                        "<b>Owners’ lenders</b>: charges registered at Companies House against the owning company, where a match is clear"], "Live today")
    body += '<section class="ap-s" style="padding-top:0"><div class="wrap"><p class="pd-note">No start recorded doesn’t mean not started: a lawful start can be small, and boroughs record starts late. Councils can set time limits other than 3 years; the decision notice is the legal word. Information, not advice.</p></div></section>'
    body += more(e_, "stalled-sites")
    out["/products/stalled-sites/"] = pages_mod.page("Terrayne Stalled Sites: London permissions with no start | Terrayne",
                                                     "Every approved London scheme of 10+ homes with no recorded start, ranked by expiry and activity on the site. Top 10 free every week.",
                                                     "/products/stalled-sites/", CSS + body)


    sp = _load("supply.json"); st_ = (sp.get("test") or {}).get("test") or {}
    body = hero(e_, "supply", "For funds, build-to-rent operators, housebuilders, agents and lenders", "Know how many new homes are coming, where and when.",
                "Supply Outlook shows London’s housing pipeline: what has been approved, started and finished each quarter, and a forecast (in beta) of the new homes finishing across London and in every borough, for sale, build to rent and affordable. Built scheme by scheme from the boroughs’ own records and tested against what they later recorded.",
                '<a class="btn" href="/supply/" data-ev="supply_open">See the outlook, free</a><a class="btn ghost" href="/demo/">Book a demo</a>')
    body += f'''<section class="ap-s" style="padding-top:8px"><div class="wrap"><div class="pd-k">
<div><b>{sp.get("schemes", 0):,}</b><span>approved or started schemes behind the forecast</span></div>
<div><b>{st_.get("london_error_pct", "–")}%</b><span>London error on three years it never saw</span></div>
<div><b>{st_.get("borough_median_error_pct", "–")}%</b><span>typical borough miss: read boroughs as rough</span></div>
<div><b>5 years</b><span>ahead, by quarter</span></div></div></div></section>'''
    body += today_next(["<b>London and every borough</b> (free): forecast completions by quarter and year, for sale, build to rent and affordable",
                        "<b>The schemes behind it</b> (Pro and Team): each with expected and worst-case finish and its tenure split",
                        "<b>Postcode districts</b> by API on licences, with the full scheme list",
                        "<b>A published test</b>: calibrated on one period, tested on the next"],
                       ["<b>A logged forward record</b> of every forecast against what completes",
                        "<b>Schemes not yet approved</b>, from the planning pipeline, as a separate, lower-confidence layer"], "The forecast (beta)")
    body += '''<section class="ap-s" id="pipeline" style="padding-top:0"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">The pipeline so far · Live</div><h3 style="margin:6px 0 4px">What has been approved, started and finished.</h3><ul class="pd-list">
<li><b>London pipeline</b> (free): homes approved, started and completed per quarter since 2012, London and by borough</li>
<li><b>Official counts</b>: new homes certified each quarter (EPC register) and net additional homes per year (MHCLG), London and by borough</li>
<li><b>Affordable homes</b> started and completed by borough, and developers at appeal with their Companies House status</li>
<li><b>Insolvency notices</b> for property and construction companies from the Gazette</li></ul>
<p style="margin:12px 0 0"><a href="/signals/" data-ev="signals_open">See the London pipeline →</a></p></div>
<div class="apc"><div class="eyebrow">Being built</div><ul class="pd-list dim">
<li>Filings matched to listed housebuilders and developers (the planning data doesn’t name applicants, so this needs council records and Companies House)</li>
<li>A back-tested record for each company measure before it’s sold</li></ul>
<p class="pd-note">Data and analysis only: no recommendations to buy or sell any investment.</p></div></div></section>'''
    body += more(e_, "supply")
    out["/products/supply/"] = pages_mod.page("Terrayne Supply Outlook: London's housing pipeline and new-homes forecast | Terrayne",
                                              "London's housing pipeline by quarter and borough, and a tested forecast (beta) of new homes finishing, by tenure, from the boroughs' own records.",
                                              "/products/supply/", CSS + body)

    verdict = {"supports": "So far the test supports it.", "contradicts": "So far the test goes against it, and the page says so.",
               "inconclusive": "So far the test is inconclusive, and the page says so.", "insufficient": "The test needs more data."}.get(t.get("verdict"), "The first test is running.")
    body = hero(e_, "exit", "For lenders, developers and investors", "Will the homes sell when they finish?",
                "Exit Intelligence counts the for-sale homes forecast to finish near a scheme around the same time, against how many new homes the area actually sells. It is in beta, free, and published with a test of whether competing supply has mattered before. " + verdict,
                '<a class="btn" href="/exit/" data-ev="exit_open">Check a site, free</a>')
    body += f'''<section class="ap-s" style="padding-top:8px"><div class="wrap"><div class="pd-k">
<div><b>{P.get("sale", 0):,}</b><span>for-sale homes in London’s approved and started schemes</span></div>
<div><b>{P.get("schemes", 0):,}</b><span>schemes with a forecast finish</span></div>
<div><b>{t.get("n", 0):,}</b><span>sector-years in the published test</span></div>
<div><b>1.5 km</b><span>radius, a year either side of your finish</span></div></div></div></section>'''
    body += today_next(["<b>Exit check</b> (free beta): competing for-sale homes around your finish, under construction and approved, by quarter",
                        "<b>Local new-build sales and prices</b> from HM Land Registry, with the premium on resales",
                        "<b>The competing schemes by name</b> (Pro and Team): expected and worst-case finish, for-sale and build-to-rent homes",
                        "<b>In Early Warning</b>: exit pressure on every site in a loan book",
                        "<b>A published test</b>, re-run monthly, of whether high competing supply came before weaker new-build prices"],
                       ["<b>Reservation and price evidence</b> from lenders and agents in pilots, where open data runs out",
                        "<b>A logged forward record</b> of every Exit read against what new-build prices did next"], "Live in beta")
    body += more(e_, "exit")
    out["/products/exit/"] = pages_mod.page("Terrayne Exit Intelligence (beta): competing supply when a London scheme finishes | Terrayne",
                                            "Competing for-sale homes finishing near a London scheme around the same time, against local new-build sales. Free beta with a published test.",
                                            "/products/exit/", CSS + body)
    return out


# ---------------------------------------------------------------------------------------------- Readiness check (free tool)
READY_JS = r"""<script src="/assets/config.js"></script><script>
(function(){var $=function(i){return document.getElementById(i)},E=function(t){return String(t==null?"":t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
var C=window.TERRAYNE||{},SC={none:"ex-veryhigh",submitted:"ex-high",progress:"ex-moderate",ready:"ex-low",started:"ex-low"};
var KL={discharge:"Condition details",reserved:"Reserved matters",amend:"Change to the permission"};
function bl(n){return window.tyBoroughLink?tyBoroughLink(n,E):E(n)}
function gs(q){return "https://www.google.com/search?q="+encodeURIComponent(q)}
async function call(b){try{var r=await fetch(C.supabaseUrl+"/functions/v1/sites",{method:"POST",headers:{"Content-Type":"application/json",apikey:C.supabaseAnonKey,Authorization:"Bearer "+C.supabaseAnonKey},body:JSON.stringify(Object.assign({mode:"readiness"},b))});return await r.json()}catch(e){return{ok:false,error:"offline"}}}
async function geo(q){var pc=/^[A-Za-z]{1,2}\d[A-Za-z\d]?\s*\d[A-Za-z]{2}$/.test(q.trim());
 var r=await fetch(pc?"https://api.postcodes.io/postcodes/"+encodeURIComponent(q.trim()):"https://api.postcodes.io/places?limit=1&q="+encodeURIComponent(q)).then(function(r){return r.ok?r.json():null}).catch(function(){return null});
 if(!r||!r.result)return null;var x=pc?r.result:r.result[0];return x?{lat:x.latitude,lon:x.longitude}:null}
function card(p){var r=p.readiness,st=p.complete?"Completed "+p.complete:p.start?"Start recorded "+p.start:p.superseded?"Replaced by a later permission"+(p.superseded_by?" ("+p.superseded_by+")":""):p.lapsed?"Recorded as lapsed":"No start recorded";
 var stage=p.complete||p.start?"started":r?r.stage:null,lab=p.complete?"Built":p.start?"Started":r?r.label:"Not checked";
 var items=r&&r.items&&r.items.length?'<div class="xl" style="margin-top:8px">'+r.items.map(function(i){return '<details class="xd"><summary class="xs"><b>'+E(KL[i.k]||i.k)+' · '+E(i.state)+(i.conds&&i.conds.length?' · condition'+(i.conds.length>1?'s ':' ')+E(i.conds.join(", ")):'')+'</b><span>'+E(i.date||"")+' · ref '+E(i.ref)+'</span></summary><div class="xb"><p>'+E(i.text)+'</p><p><a href="'+gs(i.ref+" "+p.lpa+" planning")+'" target="_blank" rel="noopener">Council record (search) →</a></p></div></details>'}).join("")+'</div>':'<p class="pd-note">No condition discharges, reserved matters or amendments name this permission yet.</p>';
 var kp='<div class="lv-k" style="margin-top:10px">'+
  '<div><b>'+(r&&r.conditions?r.conditions:"–")+'</b><span>conditions in the permission'+(r&&r.conditions?(r.pre!=null?" · "+r.pre+" before work starts":""):" (text not recorded by the borough)")+'</span></div>'+
  '<div><b>'+(r?r.discharges:"–")+'</b><span>applications to discharge conditions'+(r&&r.discharges?" · "+r.approved+" approved, "+r.pending+" pending"+(r.refused?", "+r.refused+" refused":""):"")+'</span></div>'+
  '<div><b>'+(r?r.cited_ok:"–")+'</b><span>conditions named in approved discharges</span></div>'+
  '<div><b>'+E(p.expiry||"–")+'</b><span>'+(p.start||p.complete?"permission implemented":(p.expiry_src==="recorded"?"recorded expiry":"estimated expiry (3 years)"))+(r&&r.time_limit?" · time limit in the conditions: "+r.time_limit+" years":"")+'</span></div></div>';
 var notes=[];if(p.s106)notes.push("A section 106 agreement is recorded: its obligations (affordable homes, payments, works) often have triggers before or during building.");
 if(p.tall&&!p.start&&!p.complete)notes.push("Tall building: Building Safety Regulator approval at Gateway 2 is needed before building work starts (the Regulator doesn’t publish status by building; ask the developer).");
 if(p.intended_start&&!p.start)notes.push("The developer’s intended start in the planning record was "+p.intended_start.slice(0,7)+".");
 if(p.type&&p.type.indexOf("Outline")===0&&!(r&&r.reserved))notes.push("Outline permission: reserved matters must be approved before a start.");
 return '<div class="apc" style="margin-top:12px"><div class="eyebrow">'+bl(p.lpa)+' · ref '+E(p.ref)+(p.km!=null?' · '+Math.round(p.km*1000)+' m away':'')+'</div>'+
  '<h3 style="margin:6px 0 4px">'+E(p.site||p.ref)+'</h3><p class="pd-note" style="margin:0">'+Number(p.homes).toLocaleString("en-GB")+' homes · '+E(p.type)+' · decided '+E(p.decision)+' · '+E(st)+'</p>'+
  '<p style="margin:10px 0 0"><span class="ex-band '+(SC[stage]||"")+'">'+E(lab)+'</span></p>'+kp+
  (notes.length?'<ul class="pd-list" style="margin-top:10px">'+notes.map(function(n){return "<li>"+E(n)+"</li>"}).join("")+'</ul>':'')+
  '<div class="eyebrow" style="margin-top:14px">Paperwork since approval</div>'+items+
  '<p style="margin:12px 0 0"><a href="'+gs(p.ref+" "+p.lpa+" planning")+'" target="_blank" rel="noopener">Council record (search) →</a> · <a href="/precedent/?ref='+encodeURIComponent(p.ref)+'&homes='+p.homes+'">Precedents nearby →</a> · <a href="/timeline/">Time this scheme →</a> · <a href="/products/monitor/#early-warning">Watch it with Early Warning →</a></p></div>'}
async function run(ev){if(ev)ev.preventDefault();var v=$("rq").value.trim(),o=$("ro");if(!v)return;o.innerHTML='<p class="pd-note">Checking…</p>';
 var isRef=!/^[A-Za-z]{1,2}\d[A-Za-z\d]?\s*\d[A-Za-z]{2}$/.test(v)&&/\d/.test(v)&&/[\/\-]|\d{4,}/.test(v),r;
 if(isRef)r=await call({ref:v});else{var g=await geo(v);if(!g){o.innerHTML='<p class="pd-note">Couldn’t find that place. Try a full London postcode or a planning reference.</p>';return}r=await call({lat:g.lat,lon:g.lon})}
 if(!r||!r.ok){o.innerHTML='<p class="pd-note">'+(r&&r.error==="offline"?"Couldn’t reach Terrayne. Please try again.":"Readiness isn’t available right now. Please try again shortly.")+'</p>';return}
 if(window.tyTrack)tyTrack("readiness_check",isRef?"ref":"place");
 o.innerHTML=r.permissions.length?'<p class="pd-note">'+r.permissions.length+' permission'+(r.permissions.length>1?'s':'')+' of 10+ homes '+(isRef?'with that reference':'within 300 m, decided since 2016')+'. Updated '+E(r.generated)+'.</p>'+r.permissions.map(card).join(""):'<p class="pd-note">No permissions of 10+ homes found '+(isRef?'with that reference. Check it matches the council’s format.':'within 300 m.')+'</p>'}
$("rform").onsubmit=run;var Q=new URLSearchParams(location.search);if(Q.get("ref")||Q.get("pc")){$("rq").value=Q.get("ref")||Q.get("pc");run()}
})();</script>"""


def readiness_tool(pages_mod, CSS):
    d = _load("stalled.json")
    R = d.get("readiness") or {}
    sg = R.get("stages") or {}
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Tools › Readiness check</div>
<span class="st-chip st-live">Live · free</span> <span class="eyebrow" style="margin-left:10px">Readiness check</span>
<h1>What stands between this permission and a start?</h1>
<p class="ap-lead">Permission isn’t the same as ready to build. For any London permission of 10+ homes: its conditions, every application to discharge them, reserved matters and changes, the section 106 agreement and the expiry, in one place.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="apc">
<form id="rform" class="ex-f" style="grid-template-columns:minmax(0,1fr) auto"><label>Postcode, place or planning reference<input id="rq" placeholder="e.g. NW10 6DN or 21/0214/FUMOPDC" required></label><button class="btn" type="submit">Check readiness</button></form>
<p class="pd-note" style="margin-top:10px">Free, no account needed. Built into <a href="/stalled-sites/">Stalled Sites</a> and <a href="/products/monitor/#early-warning">Early Warning</a>.</p></div>
<div id="ro" style="margin-top:6px"></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="lv-k">
<div><b>{R.get("permissions", 0):,}</b><span>London permissions of 10+ homes since 2019 not yet completed</span></div>
<div><b>{sg.get("none", 0):,}</b><span>with no start recorded and no conditions discharged yet</span></div>
<div><b>{sg.get("progress", 0) + sg.get("submitted", 0):,}</b><span>clearing conditions</span></div>
<div><b>{sg.get("ready", 0):,}</b><span>whose pre-start conditions look cleared</span></div></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">How it works</div><ul class="pd-list">
<li><b>Linked applications</b>: every application whose description names the permission’s reference: condition discharges (with the condition numbers they cite), reserved matters and amendments, with their outcome.</li>
<li><b>Conditions</b>: where the borough has recorded the permission’s conditions (about a quarter do), how many there are and how many must be met before work starts.</li>
<li><b>Stage</b>: no conditions discharged yet; details submitted; clearing conditions; pre-start conditions look cleared (approved discharges cover every pre-start condition we can see); started.</li></ul></div>
<div class="apc"><div class="eyebrow">Limits, honestly</div><ul class="pd-list">
<li>Applications that don’t quote the reference, or quote it differently, are missed; councils word them in different ways.</li>
<li>“Look cleared” only covers conditions we can read. The decision notice and the council’s condition log are the legal record.</li>
<li>Section 106 obligations, CIL and Building Safety Regulator approvals aren’t published site by site, so they are flagged, not tracked. Information, not advice.</li></ul></div></div></section>'''
    return pages_mod.page("Readiness check: what stands between a London permission and a start | Terrayne",
                          "Free: conditions, condition discharges, reserved matters, changes, section 106 and expiry for any London permission of 10+ homes.",
                          "/readiness/", CSS + SS_CSS + body + READY_JS)


# ---------------------------------------------------------------------------------------------- Precedent check (free tool)
PREC_JS = r"""<script src="/assets/config.js"></script><script>
(function(){var $=function(i){return document.getElementById(i)},E=function(t){return String(t==null?"":t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
""" + TOKEN_JS + r"""
var C=window.TERRAYNE||{},PJ=null;
function bl(n){return window.tyBoroughLink?tyBoroughLink(n,E):E(n)}
function gs(q){return "https://www.google.com/search?q="+encodeURIComponent(q)}
function lab(t){return(PJ&&PJ.labels&&PJ.labels[t])||t}
async function call(b){var t=tyTok();try{var r=await fetch(C.supabaseUrl+"/functions/v1/sites",{method:"POST",headers:{"Content-Type":"application/json",apikey:C.supabaseAnonKey,Authorization:"Bearer "+(t||C.supabaseAnonKey)},body:JSON.stringify(Object.assign({mode:"precedent"},b))});return await r.json()}catch(e){return{ok:false,error:"offline"}}}
async function geo(q){var pc=/^[A-Za-z]{1,2}\d[A-Za-z\d]?\s*\d[A-Za-z]{2}$/.test(q.trim());
 var r=await fetch(pc?"https://api.postcodes.io/postcodes/"+encodeURIComponent(q.trim()):"https://api.postcodes.io/places?limit=1&q="+encodeURIComponent(q)).then(function(r){return r.ok?r.json():null}).catch(function(){return null});
 if(!r||!r.result)return null;var x=pc?r.result:r.result[0];return x?{lat:x.latitude,lon:x.longitude}:null}
function row(x){var ok=x.outcome==="approved",ap=x.appeal==="allowed"?' · <em style="font-style:normal;color:#3DDC97">won at appeal</em>':x.appeal==="dismissed"?' · <em style="font-style:normal;color:#FF8A7A">appeal dismissed</em>':x.appeal?' · appeal '+E(x.appeal):'';
 return '<details class="xd"><summary class="xs"><b>'+E(x.site||x.ref)+'</b><span><em style="font-style:normal;color:'+(ok?"#3DDC97":"#FF8A7A")+'">'+(ok?"Approved":"Refused")+'</em> '+E((x.date||"").slice(0,7))+' · '+bl(x.lpa)+' · '+Number(x.homes).toLocaleString("en-GB")+' homes'+(x.storeys?' · '+x.storeys+' storeys':'')+' · '+x.km+' km'+ap+'</span></summary>'+
  '<div class="xb">'+(x.themes&&x.themes.length?'<p>'+x.themes.map(function(t){return '<span class="ss-pill">'+E(lab(t))+'</span>'}).join(" ")+'</p>':'')+
  (x.reasons?'<p><b>Refusal reasons as recorded:</b> '+E(x.reasons)+'</p>':(!ok?'<p style="color:#9fb0c8">The borough didn’t record the reasons in the planning data. The decision notice has them.</p>':''))+
  '<p style="color:#9fb0c8">'+E(x.desc)+'</p><p><a href="'+gs(x.ref+" "+x.lpa+" planning")+'" target="_blank" rel="noopener">Council record (search) →</a> · <a href="/readiness/?ref='+encodeURIComponent(x.ref)+'">Readiness →</a></p></div></details>'}
async function run(ev){if(ev)ev.preventDefault();var v=$("pq").value.trim(),o=$("po");if(!v)return;o.innerHTML='<p class="pd-note">Finding comparable decisions…</p>';
 var isRef=!/^[A-Za-z]{1,2}\d[A-Za-z\d]?\s*\d[A-Za-z]{2}$/.test(v)&&/\d/.test(v)&&/[\/\-]|\d{4,}/.test(v),body={homes:+$("ph").value||0,tall:$("pt").checked},r;
 if(isRef){body.ref=v;r=await call(body)}else{var g=await geo(v);if(!g){o.innerHTML='<p class="pd-note">Couldn’t find that place. Try a full London postcode or a planning reference.</p>';return}body.lat=g.lat;body.lon=g.lon;r=await call(body)}
 if(!r||!r.ok){o.innerHTML='<p class="pd-note">'+(r&&r.error==="offline"?"Couldn’t reach Terrayne. Please try again.":"Precedents aren’t available right now. Please try again shortly.")+'</p>';return}
 if(r.found===false){o.innerHTML='<p class="pd-note">No scheme of 10+ homes with that reference. Try the site’s postcode instead.</p>';return}
 if(window.tyTrack)tyTrack("precedent_check",isRef?"ref":"place");
 var S=r.summary,th=Object.keys(S.themes||{}).sort(function(a,b){return S.themes[b]-S.themes[a]});
 var lpa=(r.self&&r.self.lpa)||(r.decisions[0]&&r.decisions[0].lpa),B=PJ&&PJ.boroughs&&PJ.boroughs[lpa],bth=B?Object.keys(B.themes).sort(function(a,b){return B.themes[b]-B.themes[a]}).slice(0,4):[];
 var h='<div class="apc"><div class="eyebrow">'+(r.self?'Comparable to '+E(r.self.site||r.self.ref)+' ('+E(r.self.ref)+')':'Comparable decisions within 2.5 km')+'</div>'+
  '<div class="lv-k" style="margin-top:10px"><div><b>'+S.compared+'</b><span>closest comparable decisions since '+(new Date().getFullYear()-8)+', by distance and size</span></div><div><b style="color:#3DDC97">'+S.approved+'</b><span>approved</span></div><div><b style="color:#FF8A7A">'+S.refused+'</b><span>refused</span></div><div><b>'+S.allowed+' of '+S.appealed+'</b><span>refusals overturned at appeal</span></div></div>'+
  (th.length?'<p style="margin:12px 0 0;color:#c9d3e3">Refusals nearby cited: '+th.map(function(t){return '<span class="ss-pill">'+E(lab(t))+' · '+S.themes[t]+'</span>'}).join(" ")+'</p>':'')+
  (B?'<p class="pd-note">Across '+bl(lpa)+' (last 5 years): '+B.refused+' of '+B.decided+' decisions on 10+ homes refused'+(bth.length?'; most cited: '+bth.map(function(t){return E(lab(t)).toLowerCase()}).join(", "):'')+(B.appealed?'; '+B.allowed+' of '+B.appealed+' appealed refusals won':'')+'.</p>':'')+
  '<div class="xl" style="margin-top:10px">'+(r.decisions.length?r.decisions.map(row).join(""):'<p class="pd-note">No comparable decisions found nearby.</p>')+'</div>'+
  (r.more?'<div class="ss-lock" style="margin-top:12px"><b>'+r.more+' more comparable decisions.</b> <span style="color:#c9d3e3">Pro and Team see 15, with refusal reasons and appeal results.</span> <a href="/account.html">Sign in</a> · <a href="/#pricing">See plans</a></div>':'')+'</div>';
 o.innerHTML=h}
$("pform").onsubmit=run;
fetch("/data/precedent.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){PJ=d;if(!d)return;
 var L=d.london||{},ks=Object.keys(L).filter(function(k){return L[k].refusals>=5}).sort(function(a,b){return L[b].refusals-L[a].refusals});
 if(!ks.length)return;$("plon").innerHTML='<table class="cal" style="width:100%"><tr><th>Reason cited</th><th>Refusals</th><th>Appealed</th><th>Won at appeal</th></tr>'+ks.map(function(k){var v=L[k];return '<tr><td>'+E(lab(k))+'</td><td class="n">'+v.refusals+'</td><td class="n">'+v.appealed+'</td><td class="n">'+(v.appealed>=5?Math.round(v.allowed/v.appealed*100)+"%":"–")+'</td></tr>'}).join("")+'</table><p class="pd-note">'+d.refused.toLocaleString("en-GB")+' refusals of '+d.decided.toLocaleString("en-GB")+' London decisions on 10+ homes in the last five years; reasons recorded for '+d.with_reasons.toLocaleString("en-GB")+'. A refusal can cite several reasons. Won-at-appeal shown where 5+ were appealed.</p>';
 }).catch(function(){}).then(function(){var Q=new URLSearchParams(location.search);if(Q.get("ref")||Q.get("pc")){$("pq").value=Q.get("ref")||Q.get("pc");if(Q.get("homes"))$("ph").value=Q.get("homes");run()}});
})();</script>"""


def precedent_tool(pages_mod, CSS):
    d = _load("precedent.json")
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Tools › Precedent check</div>
<span class="st-chip st-live">Live · free</span> <span class="eyebrow" style="margin-left:10px">Precedent check</span>
<h1>What got approved near here, what got refused, and why.</h1>
<p class="ap-lead">The closest comparable London decisions to your site, by distance and size: approved or refused, the reasons the council gave, and whether refusals were overturned at appeal.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="apc">
<form id="pform" class="ex-f" style="grid-template-columns:minmax(0,1.6fr) minmax(0,.7fr) auto auto"><label>Postcode, place or planning reference<input id="pq" placeholder="e.g. CR0 1LF or 22/00733/FUL" required></label>
<label>Homes<input id="ph" type="number" min="10" max="5000" value="100"></label><label style="align-self:center;display:flex;gap:8px;align-items:center;margin-top:18px"><input id="pt" type="checkbox" style="width:auto"> Tall (7+ storeys)</label>
<button class="btn" type="submit">Find precedents</button></form>
<p class="pd-note" style="margin-top:10px">Free: the 5 closest. Pro and Team: 15. Also feeds the <a href="/planning-appraisal/">Planning Appraisal</a>.</p></div>
<div id="po" style="margin-top:12px"></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">Why London refuses housing schemes, and what wins at appeal</h2>
<div class="apc" id="plon" style="margin-top:12px;overflow-x:auto"><p class="pd-note">Loading…</p></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">How it works</div><ul class="pd-list">
<li>Every London decision on 10+ net new homes since 2016 from the GLA Planning London Datahub, approved or refused.</li>
<li>Comparable means close (within 2.5 km), a similar number of homes, and the same height class (tall or not), from the last eight years.</li>
<li>Reasons are the council’s own words where recorded, grouped into themes such as height, design, heritage, neighbours, quality of homes, affordable housing and transport.</li></ul></div>
<div class="apc"><div class="eyebrow">Limits, honestly</div><ul class="pd-list">
<li>Boroughs record refusal reasons for about a third of refusals, sometimes only as topic labels. The decision notice is the full record.</li>
<li>A precedent shows what happened, not what will happen: policies change, and every scheme is judged on its own merits. Information, not advice.</li></ul></div></div></section>'''
    return pages_mod.page("Precedent check: comparable London planning decisions, refusal reasons and appeals | Terrayne",
                          "Free: the closest comparable London decisions to your site, approved or refused, the council's reasons and appeal results.",
                          "/precedent/", CSS + SS_CSS + body + PREC_JS)


# ---------------------------------------------------------------------------------------------- Supply Outlook (beta)
SUPPLY_JS = r"""<script src="/assets/config.js"></script><script>
(function(){var $=function(i){return document.getElementById(i)},E=function(t){return String(t==null?"":t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
""" + TOKEN_JS + r"""
var D=null,COLS=[["#F5B544","For sale"],["#8FA3C4","Build to rent"],["#3DDC97","Affordable"]];
function n(x){return Math.round(x).toLocaleString("en-GB")}
function sums(a){return a.map(function(q){var x=q[0]+q[1],y=q[2]+q[3],z=q[4]+q[5];return[x,y,z,x+y+z]})}
function chart(arr,qs){var S=sums(arr),W=900,H=250,pl=52,pb=30,pt=12,nq=qs.length,mx=1;S.forEach(function(v){mx=Math.max(mx,v[0]+v[1]+v[2])});var bw=(W-pl-8)/nq,g="";
 for(var t=0;t<=3;t++){var v=mx*t/3,y=pt+(H-pt-pb)*(1-v/mx);g+='<line x1="'+pl+'" x2="'+W+'" y1="'+y+'" y2="'+y+'" stroke="#1e2c46"/><text x="'+(pl-6)+'" y="'+(y+4)+'" text-anchor="end" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+n(v)+'</text>'}
 S.forEach(function(v,i){var x=pl+i*bw+bw*.16,w=bw*.68,yb=H-pb;[0,1,2].forEach(function(k){var h=(H-pt-pb)*v[k]/mx;g+='<rect x="'+x+'" y="'+(yb-h)+'" width="'+w+'" height="'+h+'" fill="'+COLS[k][0]+'"><title>'+qs[i]+': '+n(v[k])+' '+COLS[k][1].toLowerCase()+'</title></rect>';yb-=h});
  if(/Q1$/.test(qs[i]))g+='<text x="'+(pl+i*bw)+'" y="'+(H-10)+'" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+qs[i].slice(0,4)+'</text>'});
 return '<svg viewBox="0 0 '+W+' '+H+'" style="width:100%;height:auto" role="img" aria-label="Forecast new homes by quarter">'+g+'</svg><p class="pd-note">'+COLS.map(function(c){return '<span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:'+c[0]+';margin-right:5px"></span>'+c[1]}).join(" &nbsp; ")+'</p>'}
function years(arr,qs){var y={};sums(arr).forEach(function(v,i){var k=qs[i].slice(0,4);y[k]=y[k]||[0,0,0,0];for(var j=0;j<4;j++)y[k][j]+=v[j]});return y}
var MK=null;fetch("/data/markets.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){MK=d;if(D)show($("sb").value||"London")}).catch(function(){});
function rentLine(name){var R=MK&&MK.rents;if(!R)return "";var r=name==="London"?R.london:(R.boroughs||{})[name];if(!r||!r.rent)return "";
 return '<p class="pd-note" style="margin-top:10px">Private rents, for build to rent: average <b>£'+n(r.rent)+'</b> a month'+(r.change!=null?' ('+(r.change>0?"+":"")+r.change+'% on a year earlier)':'')+(r.two?', 2-bed £'+n(r.two):'')+(name!=="London"&&R.london&&R.london.rent?'; London £'+n(R.london.rent):'')+'. ONS Price Index of Private Rents, '+E(R.month)+', official statistics in development.</p>'}
function show(name){var arr=name==="London"?D.london:D.boroughs[name];if(!arr)return;var Y=years(arr,D.quarters),ks=Object.keys(Y).slice(0,5);
 $("sh").innerHTML=(name==="London"?"London":(window.tyBoroughLink?tyBoroughLink(name,E):E(name)))+": new homes forecast to finish";
 $("sc").innerHTML=chart(arr,D.quarters);
 $("sy").innerHTML='<table class="cal" style="width:100%"><tr><th>Year</th><th>For sale</th><th>Build to rent</th><th>Affordable</th><th>All</th></tr>'+ks.map(function(k){var v=Y[k];return '<tr><td>'+k+'</td><td class="n">'+n(v[0])+'</td><td class="n">'+n(v[1])+'</td><td class="n">'+n(v[2])+'</td><td class="n"><b>'+n(v[3])+'</b></td></tr>'}).join("")+'</table>'+rentLine(name);
 var b=$("sd");if(name==="London"){b.innerHTML="";return}
 tySites({mode:"supply",lpa:name}).then(function(r){if(r&&r.ok){b.innerHTML='<div class="eyebrow" style="margin-top:14px">The schemes behind it</div><div class="xl">'+r.schemes.slice(0,60).map(function(x){return '<details class="xd"><summary class="xs"><b>'+E(x.site||x.ref)+'</b><span>'+n(x.homes)+' homes · '+(x.state==="started"?"under construction":"approved, not started")+' · expected '+E(x.exp.slice(0,7))+'</span></summary><div class="xb"><dl class="xdl"><dt>Reference</dt><dd class="mono">'+E(x.ref)+'</dd><dt>For sale / rent / affordable</dt><dd>'+n(x.sale)+' / '+n(x.rent)+' / '+n(x.aff)+(x.est?' (estimated split)':'')+'</dd><dt>Worst case</dt><dd>'+E(x.worst)+'</dd>'+(x.intended_finish?'<dt>Developer’s intended finish</dt><dd>'+E(x.intended_finish)+'</dd>':'')+'</dl></div></details>'}).join("")+'</div>'}
  else b.innerHTML='<div class="ss-lock" style="margin-top:14px"><b>See the schemes behind the forecast, and any postcode district.</b> <span style="color:#c9d3e3">Pro and Team list every scheme with its expected and worst-case finish; licences get it all by API.</span> <a href="/account.html">Sign in</a> · <a href="/#pricing">See plans</a></div>'})}
fetch("/data/supply.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){if(!d||!d.london){$("sc").innerHTML='<p class="pd-note">The outlook is being built. Please check back shortly.</p>';return}D=d;
 var sel=$("sb");sel.innerHTML='<option>London</option>'+Object.keys(d.boroughs).sort().map(function(b){return "<option>"+E(b)+"</option>"}).join("");sel.onchange=function(){show(sel.value)};
 var Q=new URLSearchParams(location.search).get("borough"),K=null;if(Q){K=d.boroughs[Q]?Q:Object.keys(d.boroughs).filter(function(k){return window.tyBorough&&tyBorough(k)&&tyBorough(k)===tyBorough(Q)})[0]}if(K){sel.value=K;show(K)}else show("London");
 var t=d.test&&d.test.test;if(t)$("st").innerHTML='<p style="color:#c9d3e3;line-height:1.6;margin:8px 0 0">A forecast made as at '+E(t.from)+', from the records before it and calibrated on the three years before that, put London’s completions in these schemes to '+E(t.to)+' at <b>'+n(t.forecast)+'</b>. Boroughs have since recorded <b>'+n(t.recorded)+'</b>: <b>'+(t.london_error_pct>0?"+":"")+t.london_error_pct+'%</b> for London. By borough the typical miss was <b>'+t.borough_median_error_pct+'%</b> ('+t.boroughs_tested+' boroughs)'+(t.borough_median_error_pipeline_only_pct!=null&&d.test.method==="certificates"?', down from '+t.borough_median_error_pipeline_only_pct+'% before borough figures were shared out by each borough’s recent energy certificates for new homes':'')+', so read borough figures as rough.</p><p class="pd-note">Without calibration the forecast would have been '+(t.london_error_raw_pct>0?"+":"")+t.london_error_raw_pct+'%: boroughs record completions late and many approvals never get built as approved. Calibration factor '+E(d.calibration)+'.</p>'}).catch(function(){});
})();</script>"""


def supply_tool(pages_mod, CSS):
    d = _load("supply.json")
    L = d.get("london") or []
    nxt = round(sum(sum(q) for q in L[:8])) if L else 0
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/products/supply/">Supply Outlook</a> › The outlook</div>
<span class="st-chip st-beta">Beta</span> <span class="eyebrow" style="margin-left:10px">Terrayne Supply Outlook</span>
<h1>How many new homes London will finish, where, and when.</h1>
<p class="ap-lead">A quarter-by-quarter forecast of new homes finishing across London and in every borough, split into for sale, build to rent and affordable, built scheme by scheme from the boroughs’ own records and tested against what they later recorded.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="lv-k">
<div><b>{nxt:,}</b><span>homes forecast to finish in London over the next two years (schemes of 10+ homes)</span></div>
<div><b>{d.get("schemes", 0):,}</b><span>approved or started schemes behind it</span></div>
<div><b>{(d.get("overdue_homes") or 0):,}</b><span>homes past their expected finish with no completion recorded (left out)</span></div>
<div><b>{(d.get("test") or {}).get("test", {}).get("london_error_pct", "–")}%</b><span>London error on the last three years it never saw</span></div></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc">
<div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center"><h3 id="sh" style="margin:0">London</h3>
<select id="sb" aria-label="Borough" style="background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:9px 11px;font:inherit"></select></div>
<div id="sc" style="margin-top:12px"><p class="pd-note">Loading…</p></div><div id="sy" style="overflow-x:auto"></div><div id="sd"></div></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc"><div class="eyebrow">The test</div><div id="st"><p class="pd-note">Loading…</p></div>
<div class="eyebrow" style="margin-top:14px">What it takes to leave beta</div><ul class="pd-list"><li>Borough figures within 25% on the window they never saw, and a year of logged forecasts confirming it.</li></ul></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">How it works</div><ul class="pd-list">
<li>Every approved or started London scheme of 10+ homes, with its finish forecast by <a href="/timeline/">Terrayne Timeline</a> from what similar schemes in the same borough actually took.</li>
<li>Schemes under construction count in full; approved ones count at their borough’s 3-year start rate. Totals are scaled by a calibration factor learned on an older period.</li>
<li>London’s total comes from the pipeline. Each borough’s share of it follows the new homes it has actually had certified in the last three years (energy certificates are lodged within weeks of a home being finished), which tested better than the pipeline’s own share; the timing within each borough still follows its schemes.</li>
<li>Tenure comes from each scheme’s recorded homes (market sale, market rent, affordable), estimated from its affordable share where missing.</li></ul></div>
<div class="apc"><div class="eyebrow">Limits, honestly</div><ul class="pd-list">
<li>Schemes not yet approved aren’t counted, so the later quarters understate supply.</li>
<li>Small schemes (under 10 homes) and conversions outside the planning record aren’t included.</li>
<li>London totals have tested well; borough figures are rough. Information, not advice.</li></ul></div></div></section>'''
    return pages_mod.page("Supply Outlook (beta): London's new homes forecast by quarter and borough | Terrayne",
                          "How many new homes London and each borough will finish, quarter by quarter: for sale, build to rent and affordable, with a published test.",
                          "/supply/", CSS + SS_CSS + body + SUPPLY_JS)


def build(pages_mod, CSS, LIVE_CSS, hero, today_next, more, e_):
    out = {"/stalled-sites/": stalled_tool(pages_mod, CSS + LIVE_CSS), "/exit/": exit_tool(pages_mod, CSS + LIVE_CSS),
           "/readiness/": readiness_tool(pages_mod, CSS + LIVE_CSS), "/precedent/": precedent_tool(pages_mod, CSS + LIVE_CSS), "/supply/": supply_tool(pages_mod, CSS + LIVE_CSS)}
    out.update(product_pages(pages_mod, CSS, hero, today_next, more, e_))
    return out
