"""
Live dashboard: a web page served by the program on your own Mac.

Open http://localhost:8050 in your browser while "0 Always On" is running (it opens it for
you when it starts). The page refreshes every 5 seconds and shows:
  * what the program is doing right now (live trading, studying past charts, or waiting)
  * account value, today's profit or loss, open trades with entry, stop and target
  * every trade today, live activity as it happens, the equity curve
  * what it has learned: why trades lost and the rules it made
  * the newest charts

The page only exists on your Mac (nobody else can see it) and only works while the
program is running.
"""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ET = ZoneInfo("America/New_York")
STATUS = HERE / "status.json"


def write_status(mode: str, detail: str = "", prices: dict | None = None):
    try:
        STATUS.write_text(json.dumps({"mode": mode, "detail": detail, "prices": prices or {},
                                      "updated": datetime.now(ET).strftime("%Y-%m-%d %H:%M:%S")}))
    except Exception:
        pass


def _load(name, default):
    try:
        return json.loads((HERE / name).read_text())
    except Exception:
        return default


def _tail(path: Path, n: int) -> list[str]:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 60_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
        return [l for l in lines if l.startswith("[")][-n:]
    except Exception:
        return []


def _book(lessons: dict) -> list:
    """Track record of each strategy in the strategy book, plus the Soloway core setups."""
    try:
        import strategies
        from learner import CORE_SETUPS
    except Exception:
        return []
    core = [t for t in lessons.get("trades", []) if t.get("ctx", {}).get("setup") in CORE_SETUPS]
    rows = []
    st = lessons.get("strategies", {})
    for name in sorted(CORE_SETUPS):
        r = st.get(name, {})
        if r:
            rows.append({"name": "Soloway " + name, "source": "Gareth Soloway", "status": r.get("status", "on trial"),
                         "trades": r.get("trades", 0), "win_rate": r.get("win_rate"), "avg_R": r.get("avg_R")})
    for s in strategies.BOOK:
        r = st.get(s.name, {})
        rows.append({"name": s.name, "source": s.source, "status": r.get("status", "on trial"),
                     "trades": r.get("trades", 0), "win_rate": r.get("win_rate"), "avg_R": r.get("avg_R")})
    return rows


# ----------------------------------------------------------------------------- news

_NEWS = {"t": 0.0, "busy": False, "data": {"updated": "", "groups": []}}


def _refresh_news():
    import news_outlook as no
    cfg = _load("config.json", {})
    acct = _load(cfg.get("state_file", "paper_account.json"), {"positions": {}})
    try:
        import always_on
        only = cfg.get("live_only", always_on.LIVE_ONLY)
        gold_only = bool(only) and datetime.now(ET).strftime("%Y-%m-%d") <= only.get("until", "")
    except Exception:
        gold_only = False
    names = ["GC=F"] + list(acct.get("positions", {}))
    if not gold_only:
        names += cfg.get("watchlist", [])
    groups = []

    def add(label, items):
        if not items:
            return
        sm = no.summarize_news(items)
        rows = sorted(sm["items"], key=lambda x: str(x.get("time") or ""), reverse=True)[:6]
        groups.append({"name": label, "label": sm["label"], "high_impact": sm["high_impact"],
                       "items": [{"title": r["title"], "source": str(r.get("source") or ""), "link": r.get("link"),
                                  "time": str(r.get("time") or "")[:16], "score": r["score"]} for r in rows]})
    try:
        add("Whole market (Fed, inflation, jobs, tariffs)", no.fetch_macro_news())
    except Exception:
        pass
    for t in dict.fromkeys(names):
        try:
            add("Gold" if t == "GC=F" else t, no.fetch_news(t))
        except Exception:
            pass
    groups.sort(key=lambda g: (g["name"] != "Gold", not g["name"].startswith("Whole")))
    _NEWS["data"] = {"updated": datetime.now(ET).strftime("%H:%M"), "groups": groups}


def news_state() -> dict:
    """Latest headlines, refreshed in the background every 15 minutes."""
    import threading
    import time as _t
    if not _NEWS["busy"] and _t.time() - _NEWS["t"] > 900:
        _NEWS["busy"], _NEWS["t"] = True, _t.time()

        def run():
            try:
                _refresh_news()
            finally:
                _NEWS["busy"] = False
        threading.Thread(target=run, daemon=True).start()
    return {**_NEWS["data"], "loading": _NEWS["busy"]}


def _score(acct, lessons):
    try:
        import scorecard
        return scorecard.build(acct, lessons, practice_today=_load("practice_today.json", {}))
    except Exception:
        return {"main": [], "practice": []}


def state() -> dict:
    cfg = _load("config.json", {})
    start = cfg.get("starting_cash", 25000)
    _acct = _load(cfg.get("state_file", "paper_account.json"), {})
    start += sum(d.get("amount", 0) for d in _acct.get("deposits", []))     # deposits are not profit
    status = _load("status.json", {"mode": "starting", "detail": "", "prices": {}, "updated": ""})
    prices = status.get("prices", {})
    acct = _load(cfg.get("state_file", "paper_account.json"), {"cash": start, "positions": {}, "closed": []})
    positions = []
    equity = acct.get("cash", start)
    for t, p in acct.get("positions", {}).items():
        px = prices.get(t, p["entry"])
        sgn = 1 if p["side"] == "long" else -1
        upnl = (px - p["entry"]) * p["shares"] * sgn
        equity += px * p["shares"] if p["side"] == "long" else p["entry"] * p["shares"] + upnl
        positions.append({"ticker": t, "side": p["side"], "shares": p["shares"], "entry": p["entry"],
                          "now": px, "stop": p["stop"], "target": p["target"], "pnl": round(upnl + p.get("realized", 0), 2),
                          "setup": p["setup"], "since": p["entry_date"]})
    closed = acct.get("closed", [])
    today = datetime.now(ET).strftime("%Y-%m-%d")
    todays = [c for c in closed if c["exit_date"].startswith(today)]
    curve, run = [], start
    for c in closed:
        run += c["pnl"]
        curve.append({"t": c["exit_date"], "v": round(run, 2)})
    lessons = _load("lessons.json", {"trades": [], "rules": {}, "log": []})
    lt = lessons.get("trades", [])
    why = {}
    for tr in lt:
        for r in tr.get("why_lost", []):
            why[r] = why.get(r, 0) + 1
    from learner import REASONS
    why_list = sorted(((REASONS.get(k, "ordinary loss"), v) for k, v in why.items()), key=lambda x: -x[1])
    prac_curve, r = [], 0.0
    for i, tr in enumerate(lt):
        r += tr.get("R", 0)
        if i % max(1, len(lt) // 300) == 0 or i == len(lt) - 1:
            prac_curve.append({"t": i + 1, "v": round(r, 2)})
    charts_dir = HERE / cfg.get("charts_dir", "charts")
    allp = list(charts_dir.glob("*.png")) if charts_dir.exists() else []
    live_ch = sorted([p for p in allp if p.name.startswith("live_")], key=lambda p: p.name) + \
        sorted([p for p in allp if p.name.startswith("daily_")], key=lambda p: p.name)
    pngs = sorted([p for p in allp if not p.name.startswith(("live_", "daily_"))],
                  key=lambda p: p.stat().st_mtime, reverse=True)[:6]
    wins = sum(1 for c in closed if c["pnl"] > 0)
    pwins = sum(1 for tr in lt if tr.get("pnl", 0) > 0)
    return {
        "now": datetime.now(ET).strftime("%a %b %d, %H:%M:%S"),
        "status": status,
        "start": start,
        "equity": round(equity, 2),
        "cash": round(acct.get("cash", start), 2),
        "today_pnl": round(sum(c["pnl"] for c in todays) + sum(p["pnl"] for p in positions), 2),
        "positions": positions,
        "todays": list(reversed(todays))[:50],
        "live_trades": len(closed),
        "live_winrate": round(wins / len(closed) * 100) if closed else None,
        "curve": curve,
        "practice_trades": len(lt),
        "practice_winrate": round(pwins / len(lt) * 100) if lt else None,
        "practice_curve": prac_curve,
        "rules": lessons.get("rules", {}),
        "book": _book(lessons),
        "score": _score(acct, lessons),
        "min_stop": lessons.get("min_stop_pct"),
        "learn_log": lessons.get("log", [])[-8:],
        "why": why_list[:8],
        "studied": len(_load("studied.json", {})),
        "log": list(reversed(_tail(HERE / "always_on_log.txt", 80))),
        "charts": [p.name for p in pngs],
        "live_charts": [{"name": p.name, "v": int(p.stat().st_mtime)} for p in live_ch],
        "safety": {**cfg.get("intraday", {}), **cfg.get("main_override", {})},
    }


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Soloway Trader - Live</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#0f1419;--card:#182029;--line:#26313d;--txt:#e6edf3;--mute:#8b98a5;--up:#3fb950;--dn:#f85149;--acc:#58a6ff;--warn:#d29922}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header{display:flex;align-items:center;gap:14px;padding:16px 22px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}
h1{font-size:18px;margin:0;font-weight:600}.pill{padding:4px 10px;border-radius:99px;font-size:12px;font-weight:600}
.live{background:#12361d;color:var(--up)}.studying{background:#132a45;color:var(--acc)}.waiting,.starting{background:#2d2610;color:var(--warn)}
.sub{color:var(--mute);font-size:12px}main{padding:18px 22px;display:grid;gap:16px;grid-template-columns:repeat(12,1fr)}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.k{grid-column:span 2}.k .v{font-size:24px;font-weight:650;margin-top:4px}.k .l{color:var(--mute);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.w6{grid-column:span 6}.w4{grid-column:span 4}.w8{grid-column:span 8}.w12{grid-column:span 12}
h2{font-size:13px;margin:0 0 10px;color:var(--mute);text-transform:uppercase;letter-spacing:.05em;font-weight:600}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--mute);font-weight:500;font-size:12px}.up{color:var(--up)}.dn{color:var(--dn)}
.log{font:12px/1.5 ui-monospace,Menlo,monospace;max-height:360px;overflow:auto;white-space:pre-wrap}
.log div{padding:1px 0;border-bottom:1px dotted #1f2933}.empty{color:var(--mute);padding:8px 0}
.bar{display:flex;align-items:center;gap:8px;margin:5px 0}.bar span{flex:0 0 auto;min-width:26px;text-align:right;color:var(--mute)}
.bar i{display:block;height:8px;background:var(--dn);border-radius:4px}.bar b{font-weight:400;font-size:12px}
.gal{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.gal img{width:100%;border-radius:6px;border:1px solid var(--line);cursor:zoom-in}
.tag{font-size:11px;padding:2px 6px;border-radius:4px;background:#26313d}
@media(max-width:1000px){.k{grid-column:span 6}.w6,.w4,.w8{grid-column:span 12}.gal{grid-template-columns:1fr}}
</style></head><body>
<header><h1>Soloway Trader</h1><span id="mode" class="pill starting">starting</span><span id="detail" class="sub"></span>
<span style="flex:1"></span><span class="sub">Pretend money &middot; updates every 5 s &middot; <span id="now"></span></span></header>
<main>
<div class="card w12" style="border-color:#58a6ff"><h2>Live trades - open now</h2><div id="pos"></div><h2 style="margin-top:14px">Live trades - finished today</h2><div id="todays"></div></div>
<div class="card w12"><h2>Daily scorecard: win rate and average result per trade (the 5-day trend should rise)</h2><div id="score"></div><p style="font-size:12px;opacity:.7">* before 2026-12-23 trades paid no exit cost, so those days look about 0.04R a trade better than later days. That is not a real drop.</p></div>
<div class="card k"><div class="l">Account</div><div class="v" id="equity">-</div><div class="sub" id="since"></div></div>
<div class="card k"><div class="l">Today P&amp;L</div><div class="v" id="today">-</div></div>
<div class="card k"><div class="l">Open trades</div><div class="v" id="npos">-</div></div>
<div class="card k"><div class="l">Live trades / win rate</div><div class="v" id="live">-</div></div>
<div class="card k"><div class="l">Practice trades learned</div><div class="v" id="prac">-</div><div class="sub" id="studied"></div></div>
<div class="card k"><div class="l">Safety</div><div class="sub" id="safety" style="margin-top:6px"></div></div>
<div class="card w12"><h2>Charts, Soloway style (levels, trend lines, gaps, flags and patterns; updated every 5 minutes)</h2><div id="lch"></div></div>
<div class="card w12"><h2>News <span class="sub" id="newsupd"></span></h2><div id="news"><div class="empty">Loading headlines...</div></div></div>
<div class="card w6"><h2>Live account (real prices)</h2><div id="c1"></div><div id="c1e" class="empty"></div></div>
<div class="card w6"><h2>Practice results (total R, all study trades)</h2><div id="c2"></div></div>
<div class="card w6"><h2>Live activity</h2><div class="log" id="log"></div></div>
<div class="card w6"><h2>Why trades lost</h2><div id="why"></div></div>
<div class="card w6"><h2>What it has learned</h2><div id="rules"></div></div>
<div class="card w12"><h2>Strategy book (ideas from many traders, tested on practice charts)</h2><div id="book"></div></div>
<div class="card w12"><h2>Newest charts</h2><div class="gal" id="gal"></div></div>
</main>
<script>
const $=id=>document.getElementById(id), money=v=>(v<0?'-$':'$')+Math.abs(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});
const cls=v=>v>0?'up':v<0?'dn':'';let lastCharts='';
function line(el,data,color,base){const W=600,H=170,P=46,vs=data.map(d=>d.v);if(base!=null)vs.push(base);
let lo=Math.min(...vs),hi=Math.max(...vs);if(hi===lo){hi+=1;lo-=1}const x=i=>P+(W-P-6)*(data.length<2?1:i/(data.length-1)),y=v=>6+(H-24)*(1-(v-lo)/(hi-lo));
const pts=data.map((d,i)=>x(i).toFixed(1)+','+y(d.v).toFixed(1)).join(' ');const last=data[data.length-1].v,c=base!=null?(last>=base?'#3fb950':'#f85149'):color;
let g='';for(let k=0;k<=3;k++){const v=lo+(hi-lo)*k/3;g+='<line x1="'+P+'" x2="'+W+'" y1="'+y(v)+'" y2="'+y(v)+'" stroke="#26313d"/><text x="'+(P-4)+'" y="'+(y(v)+4)+'" fill="#8b98a5" font-size="10" text-anchor="end">'+(Math.abs(v)>=1000?Math.round(v).toLocaleString():v.toFixed(1))+'</text>'}
if(base!=null)g+='<line x1="'+P+'" x2="'+W+'" y1="'+y(base)+'" y2="'+y(base)+'" stroke="#8b98a5" stroke-dasharray="4 4"/>';
$(el).innerHTML='<svg viewBox="0 0 '+W+' '+H+'" width="100%">'+g+'<polyline fill="none" stroke="'+c+'" stroke-width="2" points="'+pts+'"/><circle cx="'+x(data.length-1)+'" cy="'+y(last)+'" r="3" fill="'+c+'"/></svg>'}
function table(rows,cols){if(!rows.length)return '<div class="empty">None yet.</div>';
return '<table><tr>'+cols.map(c=>'<th>'+c[0]+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+cols.map(c=>'<td'+(c[2]?' class="'+c[2](r)+'"':'')+'>'+c[1](r)+'</td>').join('')+'</tr>').join('')+'</table>'}
async function tick(){let s;try{s=await (await fetch('/api/state')).json()}catch(e){$('mode').textContent='program not running';$('mode').className='pill waiting';return}
try{
$('now').textContent=s.now;const m=s.status.mode||'starting';$('mode').textContent=m;$('mode').className='pill '+m;$('detail').textContent=s.status.detail||'';
$('equity').textContent=money(s.equity);const ch=(s.equity/s.start-1)*100;$('since').innerHTML='<span class="'+cls(ch)+'">'+(ch>=0?'+':'')+ch.toFixed(2)+'%</span> since start';
$('today').textContent=money(s.today_pnl);$('today').className='v '+cls(s.today_pnl);$('npos').textContent=s.positions.length;
$('live').textContent=s.live_trades+(s.live_winrate!=null?' / '+s.live_winrate+'%':'');
$('prac').textContent=s.practice_trades+(s.practice_winrate!=null?' / '+s.practice_winrate+'%':'');$('studied').textContent=s.studied+' stocks studied';
const f=s.safety;$('safety').innerHTML='Stop &le; '+f.max_stop_pct+'%<br>Daily limit &minus;'+f.daily_loss_limit_pct+'%<br>Flat by '+f.flatten_at;
$('pos').innerHTML=table(s.positions,[['Stock',r=>'<b>'+r.ticker+'</b>'],['Side',r=>r.side=='long'?'BUY':'SHORT'],['Shares',r=>r.shares],['Entry',r=>r.entry.toFixed(2)],
['Now',r=>r.now.toFixed(2)],['Stop',r=>r.stop.toFixed(2)],['Target',r=>r.target.toFixed(2)],['P&L',r=>money(r.pnl),r=>cls(r.pnl)],['Setup',r=>'<span class="tag">'+r.setup+'</span>'],['Since',r=>r.since.slice(11)]]);
$('todays').innerHTML=table(s.todays,[['Stock',r=>'<b>'+r.ticker+'</b>'],['Side',r=>r.side=='long'?'BUY':'SHORT'],['In',r=>r.entry_date.slice(11)+' @ '+r.entry],
['Out',r=>r.exit_date.slice(11)+' @ '+r.exit],['P&L',r=>money(r.pnl),r=>cls(r.pnl)],['Why out',r=>r.exit_reason]]);
$('log').innerHTML=s.log.length?s.log.map(l=>'<div class="'+(/P&L \+/.test(l)?'up':/P&L -/.test(l)||/STOP/.test(l)?'dn':'')+'">'+l.replace(/</g,'&lt;')+'</div>').join(''):'<div class="empty">Waiting for activity...</div>';
const mx=Math.max(1,...s.why.map(w=>w[1]));$('why').innerHTML=s.why.length?s.why.map(w=>'<div class="bar"><span>'+w[1]+'</span><i style="width:'+(w[1]/mx*45)+'%"></i><b>'+w[0]+'</b></div>').join(''):'<div class="empty">No losing trades studied yet.</div>';
const rules=Object.entries(s.rules);$('rules').innerHTML=(rules.length?rules.map(r=>'<div class="bar"><span class="tag">'+r[1]+'</span><b>'+r[0]+'</b></div>').join(''):'<div class="empty">No rules yet: it needs more trades first.</div>')
+(s.min_stop?'<div class="sub" style="margin-top:8px">Minimum stop now '+s.min_stop+'%</div>':'')+(s.learn_log.length?'<div class="sub" style="margin-top:10px">'+s.learn_log.slice().reverse().join('<br>')+'</div>':'');
const sc=s.score||{main:[],practice:[]},scols=[['Day',r=>r.day+(r.old_costs?' *':'')],['Trades',r=>r.trades],['Won',r=>r.win_rate+'%'],['Avg R',r=>(r.avg_R>0?'+':'')+r.avg_R.toFixed(2),r=>cls(r.avg_R)],['5-day won',r=>r.win_rate_5d+'%'],['5-day avg R',r=>(r.avg_R_5d>0?'+':'')+r.avg_R_5d.toFixed(2),r=>cls(r.avg_R_5d)]];
$('score').innerHTML='<div class="w6" style="display:inline-block;width:49%;vertical-align:top"><b>Main account</b>'+table(sc.main.slice().reverse(),scols)+'</div><div style="display:inline-block;width:49%;margin-left:2%;vertical-align:top"><b>Practice account (every setup)</b>'+table(sc.practice.slice().reverse(),scols)+'</div>';
$('book').innerHTML=table(s.book||[],[['Strategy',r=>'<b>'+r.name+'</b><div class="sub">'+r.source+'</div>'],['Status',r=>'<span class="tag">'+r.status+'</span>'],
['Trades',r=>r.trades],['Won',r=>r.win_rate!=null?Math.round(r.win_rate*100)+'%':'-'],['Avg R',r=>r.avg_R!=null?(r.avg_R>0?'+':'')+r.avg_R.toFixed(2):'-',r=>cls(r.avg_R||0)]]);
if(s.curve.length){$('c1e').textContent='';line('c1',[{t:0,v:s.start}].concat(s.curve),'#3fb950',s.start)}else{$('c1e').textContent='No live trades yet. Live trading runs weekdays 9:45 to 15:30.'}
if(s.practice_curve.length)line('c2',[{t:0,v:0}].concat(s.practice_curve),'#58a6ff',0);else $('c2').innerHTML='<div class="empty">Studying starts outside market hours.</div>';
const lc=(s.live_charts||[]).map(c=>c.name+c.v).join();if(lc!==window.lastLive){window.lastLive=lc;$('lch').innerHTML=(s.live_charts||[]).length?s.live_charts.map(c=>'<a href="/charts/'+c.name+'?'+c.v+'" target="_blank"><img style="width:100%;border-radius:6px;margin-bottom:10px" src="/charts/'+c.name+'?'+c.v+'"></a>').join(''):'<div class="empty">Charts appear within 5 minutes of the program starting.</div>'}
const cj=s.charts.join();if(cj!==lastCharts){lastCharts=cj;$('gal').innerHTML=s.charts.length?s.charts.map(c=>'<a href="/charts/'+c+'?'+Date.now()+'" target="_blank"><img src="/charts/'+c+'?'+Date.now()+'" title="'+c+'"></a>').join(''):'<div class="empty">Charts appear after the first trading day.</div>'}
}catch(e){console.log(e)}}
const esc=t=>String(t||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');
async function news(){try{const n=await (await fetch('/api/news')).json();
$('newsupd').textContent=n.updated?'updated '+n.updated+' (every 15 min)':'';
if(!n.groups.length){$('news').innerHTML='<div class="empty">'+(n.loading?'Loading headlines...':'No headlines found.')+'</div>';return}
$('news').innerHTML=n.groups.map(g=>'<div style="margin-bottom:12px"><b>'+esc(g.name)+'</b> <span class="tag">'+esc(g.label)+'</span>'
+(g.high_impact.length?' <span class="tag dn">big news: '+esc(g.high_impact.join(', '))+'</span>':'')
+g.items.map(i=>'<div class="sub" style="margin-top:4px"><span class="'+(i.score>0?'up':i.score<0?'dn':'')+'">'+(i.score>0?'+':i.score<0?'&minus;':'&bull;')+'</span> '
+(i.link&&/^https?:/.test(i.link)?'<a href="'+esc(i.link)+'" target="_blank" rel="noopener" style="color:inherit">'+esc(i.title)+'</a>':esc(i.title))
+' <span style="opacity:.6">'+esc(i.source)+' '+esc(i.time.slice(5,16))+'</span></div>').join('')+'</div>').join('')}catch(e){console.log(e)}}
tick();setInterval(tick,5000);news();setInterval(news,60000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        if path == "/api/news":
            try:
                return self._send(200, json.dumps(news_state(), default=str).encode(), "application/json")
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)}).encode(), "application/json")
        if path == "/api/state":
            try:
                return self._send(200, json.dumps(state(), default=str).encode(), "application/json")
            except Exception as e:
                return self._send(500, json.dumps({"error": str(e)}).encode(), "application/json")
        m = re.fullmatch(r"/charts/([\w.\-]+\.png)", path)
        if m:
            cfg = _load("config.json", {})
            f = HERE / cfg.get("charts_dir", "charts") / m.group(1)
            if f.is_file():
                return self._send(200, f.read_bytes(), "image/png")
        self._send(404, b"not found", "text/plain")


def start(port: int = 8050, open_browser: bool = True) -> str | None:
    for p in range(port, port + 10):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Handler)   # only reachable from this Mac
        except OSError:
            continue
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://localhost:{p}"
        if open_browser:
            try:
                import webbrowser
                webbrowser.open(url)
            except Exception:
                pass
        return url
    return None


if __name__ == "__main__":
    import time
    print("Dashboard at", start())
    while True:
        time.sleep(3600)
