"""
News reader + outlook for the Soloway-style trader.

What it does:
  * Pulls recent headlines for each stock (Yahoo Finance + Google News) and for the
    wider world (Fed, inflation, jobs, tariffs, war/oil, recession).
  * Scores each headline's tone with a finance word list and tags the kind of event
    (earnings, downgrade, lawsuit, merger, FDA, Fed, tariffs...).
  * Reads the market backdrop the way Soloway does: the S&P 500 is the "truth teller",
    with the VIX (fear gauge) and the US dollar as background.
  * Builds an outlook per stock: the likely range over the next week from its own
    volatility, a bull case and a bear case tied to chart levels, and what is unlikely.

Honest limits: nobody can predict prices reliably. The outlook gives ranges and
if-then scenarios, not certainties, and headline scoring is a word count, not
understanding. Treat it as a checklist for your own judgement.
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import numpy as np
import pandas as pd

POSITIVE = {
    "beat": 2, "beats": 2, "tops": 2, "surge": 2, "surges": 2, "soar": 2, "soars": 2, "record": 1,
    "upgrade": 2, "upgraded": 2, "upgrades": 2, "outperform": 1, "raises": 2, "raised": 1, "boost": 1, "boosts": 1,
    "strong": 1, "growth": 1, "rally": 1, "rallies": 1, "gain": 1, "gains": 1, "jumps": 2, "jump": 1,
    "approval": 2, "approved": 2, "buyback": 2, "dividend": 1, "partnership": 1, "contract": 1,
    "wins": 1, "bullish": 2, "rebound": 1, "cut rates": 2, "rate cut": 2, "cooling inflation": 2,
    "deal": 1, "acquire": 1, "expands": 1, "profit": 1, "upside": 1, "optimism": 1,
}
NEGATIVE = {
    "miss": 2, "misses": 2, "plunge": 2, "plunges": 2, "tumble": 2, "tumbles": 2, "sink": 2, "sinks": 2,
    "downgrade": 2, "downgraded": 2, "downgrades": 2, "concerns": 1, "slashes": 2, "underperform": 1, "cuts": 1, "lowers": 2, "warning": 2, "warns": 2,
    "weak": 1, "slump": 2, "falls": 1, "drop": 1, "drops": 1, "lawsuit": 2, "sued": 2, "probe": 2,
    "investigation": 2, "sec": 1, "fraud": 3, "recall": 2, "layoffs": 1, "bankruptcy": 3, "default": 2,
    "tariff": 1, "tariffs": 1, "ban": 2, "sanctions": 2, "war": 2, "strike": 1, "outage": 1, "hack": 2,
    "breach": 2, "bearish": 2, "recession": 2, "selloff": 2, "sell-off": 2, "crash": 3, "fears": 1,
    "rate hike": 2, "hot inflation": 2, "delay": 1, "halt": 2, "resigns": 1, "downside": 1, "loss": 1,
}
EVENTS = {
    "earnings": r"earnings|quarter|q[1-4]\b|revenue|eps|guidance|outlook",
    "analyst": r"upgrade|downgrade|price target|rating|analyst",
    "legal/regulatory": r"lawsuit|sued|probe|investigation|sec\b|doj|ftc|antitrust|fine|regulator",
    "merger/deal": r"acquire|acquisition|merger|buyout|takeover|deal",
    "product/FDA": r"fda|approval|launch|recall|trial",
    "Fed/rates": r"\bfed\b|federal reserve|powell|rate cut|rate hike|interest rate|fomc",
    "inflation/jobs": r"\bcpi\b|inflation|jobs report|payrolls|unemployment|\bpce\b",
    "trade/tariffs": r"tariff|trade war|export control|sanction|china",
    "geopolitics": r"war|missile|attack|conflict|election|shutdown",
    "management": r"ceo|cfo|resigns|steps down|appoint",
}
HIGH_IMPACT = {"earnings", "legal/regulatory", "merger/deal", "product/FDA", "Fed/rates", "inflation/jobs"}
MACRO_QUERIES = ["stock market today", "Federal Reserve interest rates", "inflation CPI report",
                 "tariffs trade stocks", "oil prices geopolitics", "recession jobs report"]


# ----------------------------------------------------------------------------- fetching

NEWS_QUERY = {"GC=F": "gold price", "SI=F": "silver price", "CL=F": "oil price"}

def _google_news(query: str, limit: int = 12) -> list[dict]:
    import requests
    url = f"https://news.google.com/rss/search?q={quote_plus(query)}+when:7d&hl=en-US&gl=US&ceid=US:en"
    r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    items = []
    for it in ET.fromstring(r.content).iter("item"):
        title = (it.findtext("title") or "").strip()
        pub = it.findtext("pubDate")
        try:
            when = parsedate_to_datetime(pub) if pub else None
        except Exception:
            when = None
        items.append({"title": title, "source": (it.findtext("source") or "Google News"),
                      "time": when, "link": it.findtext("link")})
        if len(items) >= limit:
            break
    return items


def _yahoo_news(ticker: str, limit: int = 12) -> list[dict]:
    import yfinance as yf
    out = []
    for n in (yf.Ticker(ticker).news or [])[:limit]:
        c = n.get("content", n)
        title = c.get("title", "")
        when = c.get("pubDate") or n.get("providerPublishTime")
        try:
            when = pd.Timestamp(when, unit="s", tz="UTC") if isinstance(when, (int, float)) else pd.Timestamp(when)
        except Exception:
            when = None
        prov = c.get("provider", {})
        out.append({"title": title, "source": prov.get("displayName", "Yahoo") if isinstance(prov, dict) else "Yahoo",
                    "time": when, "link": (c.get("canonicalUrl") or {}).get("url") if isinstance(c.get("canonicalUrl"), dict) else c.get("link")})
    return out


def demo_news(ticker: str) -> list[dict]:
    now = datetime.now(timezone.utc)
    samples = {
        "macro": ["Fed holds rates steady, signals two cuts next year", "Hot inflation report sparks selloff fears",
                  "Stocks rally as jobs report shows strong hiring", "New tariffs on chips weigh on tech"],
    }
    base = samples.get(ticker, [f"{ticker} beats earnings estimates, raises guidance",
                                f"Analyst downgrades {ticker} on valuation concerns",
                                f"{ticker} announces new partnership", f"{ticker} faces regulator probe in EU"])
    return [{"title": t, "source": "sample", "time": now, "link": None} for t in base]


def fetch_news(ticker: str, demo: bool = False) -> list[dict]:
    if demo:
        return demo_news(ticker)
    items = []
    query = NEWS_QUERY.get(ticker, f"{ticker} stock")
    for fn in (lambda: _yahoo_news(ticker), lambda: _google_news(query)):
        try:
            items += fn()
        except Exception:
            pass
    seen, uniq = set(), []
    for it in items:
        key = re.sub(r"\W+", "", it["title"].lower())[:60]
        if it["title"] and key not in seen:
            seen.add(key)
            uniq.append(it)
    return uniq[:20]


def fetch_macro_news(demo: bool = False) -> list[dict]:
    if demo:
        return demo_news("macro")
    items = []
    for q in MACRO_QUERIES:
        try:
            items += _google_news(q, 6)
        except Exception:
            pass
    return items


# ----------------------------------------------------------------------------- scoring

def score_headline(title: str) -> tuple[int, list[str]]:
    t = title.lower()
    s = 0
    for word, w in POSITIVE.items():
        if re.search(rf"\b{re.escape(word)}\b", t):
            s += w
    for word, w in NEGATIVE.items():
        if re.search(rf"\b{re.escape(word)}\b", t):
            s -= w
    if re.search(r"\b(not|no|fails to|despite)\b", t) and s:
        s = int(s * 0.5)
    tags = [k for k, pat in EVENTS.items() if re.search(pat, t)]
    return s, tags


def summarize_news(items: list[dict]) -> dict:
    scored = []
    for it in items:
        s, tags = score_headline(it["title"])
        scored.append({**it, "score": s, "tags": tags})
    total = sum(x["score"] for x in scored)
    n = max(1, len(scored))
    tone = total / n
    label = "positive" if tone > 0.4 else "negative" if tone < -0.4 else "mixed/neutral"
    tags = sorted({t for x in scored for t in x["tags"]})
    return {"items": scored, "tone": round(tone, 2), "label": label, "tags": tags,
            "high_impact": sorted(set(tags) & HIGH_IMPACT),
            "most_positive": max(scored, key=lambda x: x["score"], default=None),
            "most_negative": min(scored, key=lambda x: x["score"], default=None)}


# ----------------------------------------------------------------------------- market backdrop

def market_backdrop(get_data, add_indicators, cfg, demo: bool) -> dict:
    """S&P 500 trend (the 'truth teller'), VIX fear level, US dollar trend."""
    out = {"spy": "unknown", "vix": None, "dollar": "unknown", "risk": "normal", "notes": []}
    spy = get_data("SPY", cfg, demo)
    if spy is not None and len(spy) > 60:
        spy = add_indicators(spy)
        r = spy.iloc[-1]
        sma200 = spy["Close"].rolling(200).mean().iat[-1]
        above50 = r["Close"] > r["SMA50"]
        above200 = (not math.isnan(sma200)) and r["Close"] > sma200
        out["spy"] = ("uptrend" if above50 and above200 else "downtrend" if not above50 and not above200
                      else "mixed")
        out["notes"].append(f"S&P 500 (SPY) {r['Close']:.2f}: {'above' if above50 else 'below'} 50-day"
                            + ("" if math.isnan(sma200) else f", {'above' if above200 else 'below'} 200-day"))
    if not demo:
        vix = get_data("^VIX", cfg, demo)
        if vix is not None and len(vix):
            out["vix"] = float(vix["Close"].iat[-1])
        tnx = get_data("^TNX", cfg, demo)
        if tnx is not None and len(tnx) > 50:
            c = tnx["Close"]
            rising = c.iat[-1] > c.rolling(50).mean().iat[-1]
            out["notes"].append(f"10-year yield {c.iat[-1]:.2f}% {'rising (pressure on stocks)' if rising else 'falling'}")
        dxy = get_data("DX-Y.NYB", cfg, demo)
        if dxy is not None and len(dxy) > 50:
            c = dxy["Close"]
            out["dollar"] = "rising" if c.iat[-1] > c.rolling(50).mean().iat[-1] else "falling"
    else:
        out["vix"], out["dollar"] = 17.5, "falling"
    if out["vix"] is not None:
        v = out["vix"]
        out["notes"].append(f"VIX {v:.1f} ({'calm' if v < 16 else 'normal' if v < 22 else 'nervous' if v < 30 else 'fearful'})")
    if out["dollar"] != "unknown":
        out["notes"].append(f"US dollar {out['dollar']} (a rising dollar is usually a headwind for stocks)")
    if out["spy"] == "downtrend" or (out["vix"] or 0) >= 30:
        out["risk"] = "high"
    elif out["spy"] == "mixed" or (out["vix"] or 0) >= 22:
        out["risk"] = "elevated"
    return out


# ----------------------------------------------------------------------------- chart helpers

def unfilled_gaps(df: pd.DataFrame, lookback: int = 120, min_atr: float = 0.3) -> list[dict]:
    """Gaps (open beyond prior bar's range) that price has not come back to fill yet."""
    gaps = []
    start = max(1, len(df) - lookback)
    # Gold futures trade through the night, but only US-hours bars are kept. The "gap" between
    # yesterday's last bar and today's first bar is then not a real gap if the night's trading
    # already covered it (ON_Low/ON_High) - only count it if price really jumped past the night.
    night = "ON_High" in df.columns
    for i in range(start, len(df)):
        ph, pl = df["High"].iat[i - 1], df["Low"].iat[i - 1]
        lo, hi = df["Low"].iat[i], df["High"].iat[i]
        if night and df.index[i].date() != df.index[i - 1].date():
            on_lo, on_hi = df["ON_Low"].iat[i], df["ON_High"].iat[i]
            if lo > ph and on_lo == on_lo and on_lo <= ph:
                continue                                   # filled overnight
            if hi < pl and on_hi == on_hi and on_hi >= pl:
                continue                                   # filled overnight
        atr = df["ATR"].iat[i] if "ATR" in df else 0
        after = df.iloc[i + 1:]
        if lo > ph and (lo - ph) >= min_atr * (atr or 0):          # gap up -> fill level is ph
            if after.empty or after["Low"].min() > ph:
                gaps.append({"date": df.index[i], "type": "gap up", "fill": float(ph), "edge": float(lo)})
        elif hi < pl and (pl - hi) >= min_atr * (atr or 0):        # gap down -> fill level is pl
            if after.empty or after["High"].max() < pl:
                gaps.append({"date": df.index[i], "type": "gap down", "fill": float(pl), "edge": float(hi)})
    return gaps


def weekly_rsi_divergence(df: pd.DataFrame) -> str | None:
    w = df["Close"].resample("W").last().dropna()
    if len(w) < 30:
        return None
    d = w.diff()
    g = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + g / l.replace(0, np.nan))
    a, b = w.iloc[-26:-8], w.iloc[-8:]
    if b.max() > a.max() and rsi.loc[b.idxmax()] < rsi.loc[a.idxmax()] - 3:
        return "bearish weekly RSI divergence (price made a higher high, momentum a lower high)"
    if b.min() < a.min() and rsi.loc[b.idxmin()] > rsi.loc[a.idxmin()] + 3:
        return "bullish weekly RSI divergence (price made a lower low, momentum a higher low)"
    return None


# ----------------------------------------------------------------------------- outlook

def build_outlook(ticker, df, news: dict, market: dict, levels, earnings_days, bias: str, horizon: int = 5) -> dict:
    r = df.iloc[-1]
    price, atr = float(r["Close"]), float(r["ATR"])
    daily_vol = float(np.log(df["Close"]).diff().tail(60).std())
    move1 = price * daily_vol * math.sqrt(horizon)          # ~68% of weeks stay inside +/- this
    move2 = 2 * move1                                        # ~95%
    if earnings_days is not None and 0 <= earnings_days <= horizon:
        move1 *= 1.5
        move2 *= 1.5
    supports = sorted([lv for lv, _ in levels if lv < price], reverse=True)
    resists = sorted([lv for lv, _ in levels if lv > price])
    gaps = unfilled_gaps(df)
    gap_above = sorted([g["fill"] for g in gaps if g["fill"] > price])
    gap_below = sorted([g["fill"] for g in gaps if g["fill"] < price], reverse=True)
    sup = supports[0] if supports else price - move1
    res = resists[0] if resists else price + move1
    bull_tgt = min([x for x in (resists[1:2] + gap_above[:1]) if x > res] or [res + (res - sup)])
    bear_tgt = max([x for x in (supports[1:2] + gap_below[:1]) if x < sup] or [sup - (res - sup)])

    # lean: chart bias + news tone + market backdrop (simple, transparent points)
    pts = {"up": 1, "down": -1}.get(bias, 0)
    pts += 1 if news["tone"] > 0.4 else -1 if news["tone"] < -0.4 else 0
    pts += {"uptrend": 1, "downtrend": -1}.get(market["spy"], 0)
    lean = "bullish" if pts >= 2 else "bearish" if pts <= -2 else "neutral"
    p_up = min(0.65, max(0.35, 0.5 + 0.05 * pts))           # deliberately modest

    unlikely = [f"A close above {price + move2:.2f} or below {price - move2:.2f} within {horizon} trading days "
                f"(outside the ~95% range) unless big news hits"]
    if not news["high_impact"] and (earnings_days is None or earnings_days > horizon):
        unlikely.append("A huge gap (more than 2 ATR) without a scheduled catalyst; none is flagged")
    warnings = []
    if earnings_days is not None and 0 <= earnings_days <= horizon:
        warnings.append(f"Earnings in {earnings_days} day(s): expect a bigger move, Soloway avoids entering right before")
    if news["high_impact"]:
        warnings.append("High-impact news in the last week: " + ", ".join(news["high_impact"]))
    div = weekly_rsi_divergence(df)
    if div:
        warnings.append(div)
    if market["risk"] != "normal":
        warnings.append(f"Market backdrop risk is {market['risk']}: cut position size")
    return {
        "ticker": ticker, "price": price, "lean": lean, "p_up": p_up,
        "range68": (price - move1, price + move1), "range95": (price - move2, price + move2),
        "support": sup, "resistance": res,
        "bull_case": f"Holds {sup:.2f} and closes above {res:.2f} -> room toward {bull_tgt:.2f}",
        "bear_case": f"Closes below {sup:.2f} -> likely slides toward {bear_tgt:.2f}",
        "gaps": gaps, "unlikely": unlikely, "warnings": warnings, "news": news,
    }


def size_multiplier(outlook: dict, side: str) -> tuple[float, str]:
    """How news/market should change position size (Soloway: halve size or skip into binary events)."""
    news, mult, why = outlook["news"], 1.0, []
    if any("Earnings in" in w for w in outlook["warnings"]):
        return 0.0, "earnings inside the trade window"
    if news["high_impact"]:
        mult *= 0.5
        why.append("high-impact news")
    if (side == "long" and news["label"] == "negative") or (side == "short" and news["label"] == "positive"):
        mult *= 0.5
        why.append(f"news tone {news['label']} against the trade")
    if outlook["lean"] == ("bearish" if side == "long" else "bullish"):
        mult *= 0.5
        why.append(f"overall lean {outlook['lean']}")
    return mult, ", ".join(why)


def print_outlook(o: dict, show_headlines: int = 5):
    lo68, hi68 = o["range68"]
    lo95, hi95 = o["range95"]
    print(f"\n=== {o['ticker']}  {o['price']:.2f}   lean: {o['lean'].upper()}  "
          f"(about {o['p_up']:.0%} chance of being higher in a week, a modest edge at best)")
    print(f"  Likely range next week (about 2 in 3 weeks): {lo68:.2f} - {hi68:.2f}")
    print(f"  Wide range (about 19 in 20 weeks):           {lo95:.2f} - {hi95:.2f}")
    print(f"  Bull case: {o['bull_case']}")
    print(f"  Bear case: {o['bear_case']}")
    for u in o["unlikely"]:
        print(f"  Unlikely:  {u}")
    for g in o["gaps"][-3:]:
        print(f"  Unfilled {g['type']} from {g['date'].date()}: fill level {g['fill']:.2f} (a magnet / target)")
    for w in o["warnings"]:
        print(f"  ! {w}")
    n = o["news"]
    print(f"  News tone: {n['label']} ({n['tone']:+.2f})   topics: {', '.join(n['tags']) or 'none'}")
    for it in sorted(n["items"], key=lambda x: abs(x["score"]), reverse=True)[:show_headlines]:
        print(f"    [{it['score']:+d}] {it['title'][:110]}")
