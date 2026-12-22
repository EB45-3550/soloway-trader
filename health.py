"""
Market-health yardstick: does a fuller 0-100 "market health" score tell good trading days
from bad ones better than the simple check the trader uses now?

Now: half size when the S&P 500 (SPY) is in a downtrend or the VIX is 30 or more.
Fuller score (0-100, average of six signs, each worked out from the previous day's close only):
  1. SPY above its 200-day average
  2. VIX level (calm = good: 1 at VIX 16 or less, 0 at 30 or more)
  3. VIX falling (below its 20-day average)
  4. share of S&P 500 stocks above their 200-day average
  5. share of S&P 500 stocks above their 50-day average
  6. new 52-week highs versus new lows among S&P 500 stocks

Test, walk-forward: the cut-offs for "low / middle / high" days are set on the older half of
the trading days only, then both rules are judged on the newer half (normal size on high-score
days, half on middle, none on low). Measuring only; it changes nothing in the trading.
Run: python3 health.py   Writes health.txt (uploaded as reports/market_health.txt).
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime

import pandas as pd

import soloway_trader as st

HERE = st.HERE


def _download(tickers, demo):
    if demo:
        cfg = st.load_config()
        return {t: d for t in tickers if (d := st.get_data(t, {**cfg, "history_days": 500}, True)) is not None}
    import yfinance as yf
    out = {}
    for k in range(0, len(tickers), 100):
        chunk = tickers[k:k + 100]
        try:
            d = yf.download(chunk, period="2y", interval="1d", auto_adjust=True, progress=False,
                            group_by="ticker", threads=True, timeout=30)
        except Exception:
            continue
        for t in chunk:
            try:
                x = d[t][["Close"]].dropna() if isinstance(d.columns, pd.MultiIndex) else d[["Close"]].dropna()
                if len(x) > 60:
                    x.index = pd.to_datetime(x.index).tz_localize(None) if getattr(x.index, "tz", None) else pd.to_datetime(x.index)
                    out[t] = x
            except Exception:
                continue
    return out


def daily_scores(demo=False) -> pd.DataFrame:
    """One row per day: the current rule (risk high/normal) and the six-sign score, both as known
    at that day's open (computed from the previous close)."""
    from sp500 import SP500
    data = _download(["SPY", "^VIX"] + list(SP500), demo)
    spy, vix = data["SPY"]["Close"], data["^VIX"]["Close"]
    closes = pd.DataFrame({t: d["Close"] for t, d in data.items() if t not in ("SPY", "^VIX")})
    above200 = (closes > closes.rolling(200).mean()).where(closes.rolling(200).count() >= 200)
    above50 = (closes > closes.rolling(50).mean()).where(closes.rolling(50).count() >= 50)
    hi = closes >= closes.rolling(252, min_periods=200).max()
    lo = closes <= closes.rolling(252, min_periods=200).min()
    s20, s50, s200 = spy.rolling(20).mean(), spy.rolling(50).mean(), spy.rolling(200).mean()
    df = pd.DataFrame(index=spy.index)
    df["spy_down"] = (spy < s50) & (s20 < s50)
    df["vix"] = vix.reindex(spy.index).ffill()
    df["now_risk_high"] = df["spy_down"] | (df["vix"] >= 30)
    n_hi, n_lo = hi.sum(axis=1), lo.sum(axis=1)
    signs = pd.DataFrame({
        "spy_200": (spy > s200).astype(float),
        "vix_level": ((30 - df["vix"]) / 14).clip(0, 1),
        "vix_falling": (df["vix"] < df["vix"].rolling(20).mean()).astype(float),
        "breadth_200": above200.mean(axis=1),
        "breadth_50": above50.mean(axis=1),
        "highs_lows": ((n_hi - n_lo) / (n_hi + n_lo).replace(0, math.nan) * 0.5 + 0.5).fillna(0.5),
    })
    df["score"] = signs.mean(axis=1) * 100
    df = df.join(signs)
    out = df.shift(1)                     # known before the day starts: yesterday's close
    out.index = [d.date() for d in out.index]
    return out.dropna(subset=["score"])


def _stats(rs):
    if not rs:
        return "none"
    return f"{len(rs)} trades, won {sum(r > 0 for r in rs) / len(rs) * 100:.0f}%, avg {sum(rs) / len(rs):+.3f}R"


def _sized(rows):
    """Average result per unit of risk and total, when each trade is scaled by its size."""
    tot = sum(r * s for r, s in rows)
    risk = sum(s for _, s in rows)
    return f"kept {sum(1 for _, s in rows if s > 0)} trades, avg {tot / risk if risk else 0:+.3f}R per full-size unit, total {tot:+.1f}R"


def run(demo=False, out="health.txt") -> str:
    sc = daily_scores(demo)
    trades = json.loads((HERE / "lessons.json").read_text()).get("trades", [])
    rows = []
    for t in trades:
        try:
            d = datetime.strptime(t["entry_date"][:10], "%Y-%m-%d").date()
        except Exception:
            continue
        if d in sc.index:
            rows.append((d, t["side"], float(t.get("R", 0)), sc.loc[d]))
    lines = [f"MARKET-HEALTH YARDSTICK ({datetime.now():%Y-%m-%d %H:%M})"]
    if len(rows) < 200:
        lines.append(f"Too few trades with market data ({len(rows)}).")
        text = "\n".join(lines)
        (HERE / out).write_text(text)
        return text
    days = sorted({r[0] for r in rows})
    cut = days[len(days) // 2]
    old = [r for r in rows if r[0] < cut]
    new = [r for r in rows if r[0] >= cut]
    old_scores = sorted(sc.loc[[d for d in days if d < cut], "score"])
    lo_cut = old_scores[len(old_scores) // 3]
    hi_cut = old_scores[2 * len(old_scores) // 3]
    lines += [f"{len(rows)} trades on {len(days)} days; cut-offs set on days before {cut}, judged on {len(new)} newer trades.",
              f"Score cut-offs from the older days: low below {lo_cut:.0f}, high from {hi_cut:.0f}.", ""]

    def bucket(s):
        return "low" if s < lo_cut else "high" if s >= hi_cut else "middle"

    for label, part in (("OLDER (cut-offs set here)", old), ("NEWER (the real test)", new)):
        lines.append(label + ":")
        lines.append(f"  all trades: {_stats([r[2] for r in part])}")
        for side in ("long", "short", "all"):
            sub = [r for r in part if side == "all" or r[1] == side]
            lines.append(f"  {side:5} | current rule: risk normal {_stats([r[2] for r in sub if not r[3]['now_risk_high']])}"
                         f" | risk high {_stats([r[2] for r in sub if r[3]['now_risk_high']])}")
            lines.append(f"        | six-sign score: high {_stats([r[2] for r in sub if bucket(r[3]['score']) == 'high'])}"
                         f" | middle {_stats([r[2] for r in sub if bucket(r[3]['score']) == 'middle'])}"
                         f" | low {_stats([r[2] for r in sub if bucket(r[3]['score']) == 'low'])}")
        cur = [(r[2], 0.5 if r[3]["now_risk_high"] else 1.0) for r in part]
        full = [(r[2], {"high": 1.0, "middle": 0.5, "low": 0.0}[bucket(r[3]["score"])]) for r in part]
        # longs like healthy markets, shorts like weak ones: the mirror rule for shorts
        mirror = [(r[2], {"high": 1.0, "middle": 0.5, "low": 0.0}[bucket(r[3]["score"] if r[1] == "long" else 100 - r[3]["score"])])
                  for r in part]
        lines.append(f"  sizing by current rule:            {_sized(cur)}")
        lines.append(f"  sizing by six-sign score:          {_sized(full)}")
        lines.append(f"  six-sign score, mirrored for shorts: {_sized(mirror)}")
        # does the score line up with how good the day was?
        by_day = defaultdict(list)
        for r in part:
            by_day[r[0]].append(r[2])
        xs = [sc.loc[d, "score"] for d in by_day]
        ys = [sum(v) / len(v) for v in by_day.values()]
        if len(xs) > 5:
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            vx = math.sqrt(sum((x - mx) ** 2 for x in xs)); vy = math.sqrt(sum((y - my) ** 2 for y in ys))
            lines.append(f"  link between score and the day's average result (-1 to +1): {cov / (vx * vy) if vx and vy else 0:+.2f} over {len(xs)} days")
        lines.append("")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    import sys
    print(run(demo="--demo" in sys.argv))
