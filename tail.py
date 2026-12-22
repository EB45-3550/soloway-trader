"""
"Bottoming tail" test (idea from Gareth Soloway's show, 2026-12-22): a day when price drops
sharply and then recovers by the close (long lower wick, close near the high). Does buying at the
next day's open and selling at that day's close do better than an ordinary next day?

Daily bars from Yahoo, 20 years, SPY/QQQ/IWM/DIA and all S&P 500 stocks. A bottoming tail day:
lower wick (lower of open/close minus the low) at least 1x the 14-day average range (ATR), and the
close in the top 30% of the day's range. Costs 0.03% each way. Compared with every ordinary next
day of the same stocks. Judged in the older and newer halves of the years, and year by year;
several ideas are tried, so it needs a luck chance below 1%. Measuring only.
Run: python3 tail.py   Writes tail.txt (uploaded as reports/bottoming_tail.txt).
"""
from __future__ import annotations

import math
from datetime import datetime

import pandas as pd

import soloway_trader as st

HERE = st.HERE
COST = 0.03            # % each way
LUCK_LIMIT = 0.01


def _download(tickers, demo):
    if demo:
        cfg = st.load_config()
        return {t: st.get_data(t, {**cfg, "history_days": 2500}, True) for t in tickers}
    import yfinance as yf
    out = {}
    for k in range(0, len(tickers), 100):
        try:
            d = yf.download(tickers[k:k + 100], period="20y", interval="1d", auto_adjust=True,
                            progress=False, group_by="ticker", threads=True, timeout=30)
        except Exception:
            continue
        for t in tickers[k:k + 100]:
            try:
                x = d[t][["Open", "High", "Low", "Close"]].dropna()
                if len(x) > 300:
                    out[t] = x
            except Exception:
                continue
    return out


def _cmp(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    se = math.sqrt(va / len(a) + vb / len(b))
    z = (ma - mb) / se if se else 0
    return ma - mb, 0.5 * math.erfc(z / math.sqrt(2))      # one-sided: tail days better


def run(cfg=None, demo=False, out="tail.txt") -> str:
    from sp500 import SP500
    tickers = ["SPY", "QQQ", "IWM", "DIA"] + list(SP500)
    if demo:
        tickers = tickers[:30]
    data = _download(tickers, demo)
    tail, normal = [], []                  # (date, next-day % result)
    for t, d in data.items():
        if d is None or len(d) < 30:
            continue
        rng = d["High"] - d["Low"]
        atr = rng.rolling(14).mean()
        wick = d[["Open", "Close"]].min(axis=1) - d["Low"]
        pos = (d["Close"] - d["Low"]) / rng.where(rng > 0)
        is_tail = (wick >= atr) & (pos >= 0.7)
        nxt = (d["Close"] / d["Open"] - 1) * 100 - 2 * COST
        for k in range(15, len(d) - 1):
            r = float(nxt.iat[k + 1])
            if math.isnan(r):
                continue
            (tail if bool(is_tail.iat[k]) else normal).append((d.index[k + 1], r))
    lines = [f"BOTTOMING-TAIL TEST ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             f"{len(data)} stocks and index funds, daily bars about 20 years. Next day: buy at the open, sell at the close, "
             f"costs {COST}% each way."]
    if len(tail) < 30:
        lines.append(f"Too few bottoming-tail days ({len(tail)}).")
    else:
        def block(label, tl, nl):
            a, b = [r for _, r in tl], [r for _, r in nl]
            if len(a) < 10 or len(b) < 10:
                return [f"  {label}: too few"]
            gap, p = _cmp(a, b)
            return [f"  {label}: after a tail {len(a)} days, won {sum(x > 0 for x in a) / len(a) * 100:.0f}%, "
                    f"avg {sum(a) / len(a):+.3f}% | ordinary {len(b)} days, avg {sum(b) / len(b):+.3f}% | "
                    f"gap {gap:+.3f}%, luck chance {p:.3f}"]
        years = sorted({d.year for d, _ in tail})
        cut = years[len(years) // 2]
        lines += block("ALL", tail, normal)
        lines += block(f"OLDER years (before {cut})", [x for x in tail if x[0].year < cut], [x for x in normal if x[0].year < cut])
        lines += block(f"NEWER years (from {cut})", [x for x in tail if x[0].year >= cut], [x for x in normal if x[0].year >= cut])
        lines.append("  by year (after a tail, avg % a day):  " + ", ".join(
            f"{y}: {sum(r for d, r in tail if d.year == y) / max(1, sum(1 for d, _ in tail if d.year == y)):+.2f}"
            for y in years))
        a = [r for _, r in tail]; b = [r for _, r in normal]
        gap, p = _cmp(a, b)
        old_ok = _cmp([r for d, r in tail if d.year < cut], [r for d, r in normal if d.year < cut])
        new_ok = _cmp([r for d, r in tail if d.year >= cut], [r for d, r in normal if d.year >= cut])
        good = p < LUCK_LIMIT and old_ok[0] > 0 and new_ok[0] > 0 and sum(a) / len(a) > 0
        lines.append("VERDICT: " + ("BETTER than an ordinary day, beyond luck and in both halves" if good
                                    else "not proven better than an ordinary day"))
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    import sys
    print(run(demo="--demo" in sys.argv))
