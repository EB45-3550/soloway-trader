"""
QQQ 200-day trend rule vs simply holding QQQ (measuring only; Erik said "Yes test it", 2026-12-28).

Rule (from a short video; "rising" defined by us as higher than 20 trading days ago, because the clip
doesn't define it): after each close, if QQQ is above its 200-day average AND that average is higher
than 20 trading days ago, own QQQ from the next open; otherwise sell at the next open and hold cash
(cash earns nothing here, which is a little unfair to the rule: T-bills paid 0-5% a year).
Costs: 0.02% on every buy and every sell. Prices: Yahoo daily, adjusted for splits AND dividends, for
both sides. Nothing here changes the trader, the practice account or the QQQ competition account.

PREDICTION (written 2026-12-28 before the first run): over the last 10 years the rule has a smaller
worst drop than holding (about -20 to -25% vs about -36%) but a lower yearly return (about 14-16% vs
about 19-20% with dividends), with roughly 10-25 switches; over the full history since 1999 it avoids
most of the 2000-2002 and 2008 crashes, so there its worst drop is far smaller and its yearly return
may be higher than holding.
"""
from __future__ import annotations

from datetime import datetime

import soloway_trader as st

HERE = st.HERE
COST = 0.0002
TICKER = "QQQ"


def _download():
    import yfinance as yf
    d = yf.download(TICKER, period="max", interval="1d", auto_adjust=True, progress=False, threads=False)
    if d is None or not len(d):
        return None
    if hasattr(d.columns, "levels"):
        d.columns = d.columns.get_level_values(0)
    return d[["Open", "Close"]].dropna()


def simulate(d, ma_days=200, rise_days=20, cost=COST):
    """Daily returns of the rule and of holding. Signal at close t -> position from open t+1."""
    import numpy as np
    import pandas as pd
    c, o = d["Close"], d["Open"]
    ma = c.rolling(ma_days).mean()
    sig = ((c > ma) & (ma > ma.shift(rise_days))).fillna(False)
    pos_prev = sig.shift(1, fill_value=False)        # what we hold during day t (decided at close t-1)
    pos_prev2 = sig.shift(2, fill_value=False)       # what we held during day t-1
    cc = c / c.shift(1) - 1
    oc = c / o - 1
    co = o / c.shift(1) - 1                          # overnight gap into day t
    r = pd.Series(0.0, index=d.index)
    hold_on = pos_prev & pos_prev2                   # held through: close-to-close
    buy = pos_prev & ~pos_prev2                      # bought at today's open
    sell = ~pos_prev & pos_prev2                     # sold at today's open
    r[hold_on] = cc[hold_on]
    r[buy] = (1 + oc[buy]) * (1 - cost) - 1
    r[sell] = (1 + co[sell]) * (1 - cost) - 1
    start = ma.first_valid_index()
    start = d.index[d.index.get_loc(start) + rise_days + 1]
    r, h = r[r.index >= start], cc[cc.index >= start].fillna(0)
    return r, h, buy[buy.index >= start], pos_prev[pos_prev.index >= start]


def _stats(r):
    v = (1 + r).cumprod()
    yrs = max((r.index[-1] - r.index[0]).days / 365.25, 0.1)
    return {"cagr": (v.iloc[-1] ** (1 / yrs) - 1) * 100, "tot": (v.iloc[-1] - 1) * 100,
            "dd": (v / v.cummax() - 1).min() * 100, "end": 100000 * v.iloc[-1]}


def _block(label, r, h, buys, inpct):
    a, b = _stats(r), _stats(h)
    lines = [f"{label} ({r.index[0]:%Y-%m-%d} to {r.index[-1]:%Y-%m-%d})",
             f"  Hold QQQ:   $100,000 -> ${b['end']:,.0f}  {b['cagr']:+.1f}% a year, worst drop {b['dd']:.0f}%",
             f"  Trend rule: $100,000 -> ${a['end']:,.0f}  {a['cagr']:+.1f}% a year, worst drop {a['dd']:.0f}%"
             f"   ({buys} buys, in QQQ {inpct * 100:.0f}% of days)"]
    yr = []
    for y in sorted({x.year for x in r.index}):
        m = [x.year == y for x in r.index]
        yr.append(f"{y}: rule {((1 + r[m]).prod() - 1) * 100:+.0f}% / hold {((1 + h[m]).prod() - 1) * 100:+.0f}%")
    lines.append("  by year: " + ", ".join(yr))
    return lines, a, b


def run(cfg=None, out="trend200.txt", data=None) -> str:
    d = data if data is not None else _download()
    lines = [f"QQQ 200-DAY TREND RULE vs HOLDING QQQ ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             "Rule: own QQQ from the next open while it closed above its 200-day average and that average is higher "
             "than 20 trading days ago; otherwise cash (earning nothing). 0.02% cost per buy and per sell. "
             "Yahoo daily prices with dividends, both sides.",
             "PREDICTION (before the first run): last 10 years - smaller worst drop (about -20 to -25% vs -36%) but "
             "lower yearly return (about 14-16% vs 19-20%), 10-25 switches; since 1999 - avoids most of the "
             "2000-02 and 2008 crashes.", ""]
    if d is None or len(d) < 400:
        lines.append("Could not download QQQ daily prices.")
        (HERE / out).write_text("\n".join(lines))
        return "\n".join(lines)
    import pandas as pd
    r, h, buy, pos = simulate(d)
    res = {}
    for label, since in (("FULL HISTORY", r.index[0]), ("LAST 10 YEARS", pd.Timestamp("2016-12-27"))):
        m = r.index >= since
        bl, a, b = _block(label, r[m], h[m], int(buy[m].sum()), float(pos[m].mean()))
        lines += bl + [""]
        res[label] = (a, b)
    half = r.index[len(r) // 2]
    for label, m in (("older half", r.index < half), ("newer half", r.index >= half)):
        a, b = _stats(r[m]), _stats(h[m])
        lines.append(f"{label} ({r.index[m][0]:%Y}-{r.index[m][-1]:%Y}): rule {a['cagr']:+.1f}%/yr (drop {a['dd']:.0f}%) "
                     f"vs hold {b['cagr']:+.1f}%/yr (drop {b['dd']:.0f}%)")
    a, b = res["LAST 10 YEARS"]
    lines += ["", f"VERDICT (last 10 years): rule {a['cagr']:+.1f}%/yr, worst drop {a['dd']:.0f}%; "
              f"hold {b['cagr']:+.1f}%/yr, worst drop {b['dd']:.0f}%. "
              + ("The rule made less money but fell less." if a["cagr"] < b["cagr"] and a["dd"] > b["dd"] else
                 "The rule made more and fell less." if a["cagr"] >= b["cagr"] and a["dd"] > b["dd"] else
                 "The rule did not reduce the worst drop.")]
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
