"""
Buy-and-hold each stock vs QQQ over the long price history (measuring only; Erik, 2026-12-27:
"show me result of the last 10 years stocks against QQQ").

For every stock stored in history/ (the most-traded S&P 500 stocks plus SPY, IWM, DIA, GLD): what
buying on its first day in the data and holding to the last day returned (total and per year), its
return in each calendar year and its worst drop from a high, next to QQQ over the same days. Also an
equal split of $100,000 across all stocks with the full 10 years (bought on day one, never traded).
Prices are split-adjusted; dividends are not included (they would add about 1-2% a year to many
stocks and about 0.6% to QQQ).

HINDSIGHT WARNING: the stocks are today's most-traded S&P 500 members, so companies that shrank,
went bust or left the index are missing. Past winners are over-represented, and the "beat QQQ"
count is too flattering. Stocks with less than ~10 years of prices are marked (short).

The day-trading strategies' 10-year result is taken from the win-rate search (winrate.txt).
A phone-sized chart is saved as stocks_vs_qqq.png (and uploaded with the report).
"""
from __future__ import annotations

from datetime import datetime

import soloway_trader as st

HERE = st.HERE
FULL_DAYS = 2400                 # about 9.5 years of trading days counts as "full 10 years"


def _daily(df):
    rth = df[(df.index.strftime("%H:%M") >= "09:30") & (df.index.strftime("%H:%M") < "16:00")]
    return rth["Close"].groupby(rth.index.date).last()


BREAK_GAP_DAYS = 60             # no prices for this many calendar days = a break in the data
BREAK_JUMP = 3.0                 # one close to the next up 3x or down to a third = a break (ticker reused)


def _clean(d):
    """Keep only the prices after the last break in the data (bug fix 2026-12-28: tickers reused by another
    company, e.g. SN, AXON and BNY, showed impossible years like +14,090%). Returns (series, break date or None)."""
    if len(d) < 2:
        return d, None
    idx = list(d.index)
    vals = d.values
    cut = None
    for i in range(1, len(idx)):
        gap = (idx[i] - idx[i - 1]).days
        r = vals[i] / vals[i - 1] if vals[i - 1] else float("inf")
        if gap > BREAK_GAP_DAYS or r >= BREAK_JUMP or r <= 1 / BREAK_JUMP:
            cut = i
    if cut is None:
        return d, None
    return d.iloc[cut:], idx[cut]


def _stats(d):
    yrs = max((d.index[-1] - d.index[0]).days / 365.25, 0.1)   # calendar years (missing days don't shrink it)
    tot = d.iloc[-1] / d.iloc[0] - 1
    cagr = (1 + tot) ** (1 / max(yrs, 0.1)) - 1
    dd = (d / d.cummax() - 1).min()
    years, prev = {}, None
    for y in sorted({x.year for x in d.index}):
        ys = d[[x.year == y for x in d.index]]
        base = prev if prev is not None else ys.iloc[0]
        years[y] = ys.iloc[-1] / base - 1
        prev = ys.iloc[-1]
    return {"tot": tot * 100, "cagr": cagr * 100, "dd": dd * 100, "years": years, "n": len(d),
            "first": d.index[0], "last": d.index[-1]}


def _chart(rows, q, eq, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return False
    full = [r for r in rows if not r["short"]]
    vals = [r["cagr"] for r in full]
    fig, ax = plt.subplots(figsize=(6, 7.5), dpi=150)
    ax.hist(vals, bins=30, color="#9aa5b1", edgecolor="white")
    ax.axvline(q["cagr"], color="#c0392b", lw=3, label=f"QQQ {q['cagr']:+.1f}%/yr")
    if eq is not None:
        ax.axvline(eq, color="#2471a3", lw=3, ls="--", label=f"Equal split {eq:+.1f}%/yr")
    beat = sum(v > q["cagr"] for v in vals)
    ax.set_title(f"10 years, buy and hold: {beat} of {len(vals)} stocks beat QQQ\n(today's big stocks - hindsight flatters them)",
                 fontsize=12)
    ax.set_xlabel("Return per year (%)", fontsize=12)
    ax.set_ylabel("Number of stocks", fontsize=12)
    ax.legend(fontsize=12, loc="upper right")
    ax.tick_params(labelsize=11)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


def run(cfg=None, out="stocks_vs_qqq.txt", load=None) -> str:
    import history
    cfg = cfg or st.load_config()
    load = load or history.load
    try:
        watch = __import__("watchdog")
    except Exception:
        watch = None
    lines = [f"STOCKS vs QQQ, BUY AND HOLD ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             "HINDSIGHT WARNING: these are today's most-traded S&P 500 stocks, so companies that shrank, failed or "
             "left the index are missing - past winners are over-represented and 'beat QQQ' looks better than it "
             "really was. Split-adjusted prices, dividends not included. (short) = less than ~10 years of prices. "
             "(data break) = the prices had a long gap or an impossible one-day jump (usually a ticker reused by "
             "another company), so only the prices after it are counted.", ""]
    qdf = load("QQQ")
    if qdf is None or not len(qdf):
        lines.append("No long history for QQQ stored yet.")
        (HERE / out).write_text("\n".join(lines))
        return "\n".join(lines)
    qd = _daily(qdf)
    q = _stats(qd)
    lines.append(f"QQQ: {q['first']} to {q['last']}: {q['tot']:+.0f}% total, {q['cagr']:+.1f}% a year, worst drop {q['dd']:.0f}%")
    lines.append("  by year: " + ", ".join(f"{y} {v * 100:+.0f}%" for y, v in q["years"].items()))
    rows, dropped = [], []
    for t in history.stored():
        if t == "QQQ":
            continue
        if watch:
            watch.beat(f"stocks vs QQQ {t}")
        try:
            df = load(t)
            if df is None or len(df) < 1000:
                continue
            d, brk = _clean(_daily(df))
            if len(d) < 60:
                dropped.append(t)
                continue
            s = _stats(d)
            qs = _stats(qd[(qd.index >= s["first"]) & (qd.index <= s["last"])])
            rows.append({"t": t, **s, "q_cagr": qs["cagr"], "short": s["n"] < FULL_DAYS, "d": d, "brk": brk})
        except Exception:
            continue
    full = [r for r in rows if not r["short"]]
    eq = None
    if full:
        import pandas as pd
        start = max(r["d"].index[0] for r in full)
        common = sorted(d for d in set().union(*[set(r["d"].index) for r in full]) if d >= start)
        if len(common) > 250:
            panel = pd.DataFrame({r["t"]: r["d"].reindex(common) for r in full}).ffill().bfill()
            value = (panel / panel.iloc[0]).mean(axis=1) * 100000
            es = _stats(value)
            eq = es["cagr"]
            lines.append(f"EQUAL SPLIT of $100,000 across {len(full)} stocks with ~10 years (bought day one, never traded): "
                         f"${value.iloc[-1]:,.0f}, {es['cagr']:+.1f}% a year, worst drop {es['dd']:.0f}%")
            lines.append("  by year: " + ", ".join(f"{y} {v * 100:+.0f}%" for y, v in es["years"].items()))
            qs = _stats(qd[(qd.index >= value.index[0]) & (qd.index <= value.index[-1])])
            lines.append(f"  QQQ over the same days ({value.index[0]} to {value.index[-1]}): "
                         f"${100000 * (1 + qs['tot'] / 100):,.0f}, {qs['cagr']:+.1f}% a year")
    beat = sum(r["cagr"] > r["q_cagr"] for r in rows)
    lines.append(f"{beat} of {len(rows)} stocks beat QQQ over the same days "
                 f"({sum(r['cagr'] > q['cagr'] for r in full)} of {len(full)} with the full 10 years).")
    try:
        txt = (HERE / "winrate.txt").read_text()
        best = [l.strip() for l in txt.splitlines() if l.strip().startswith("trader stop, target 1R")]
        if best:
            lines.append("DAY-TRADING STRATEGIES over the same 10 years (win-rate search, all setups, trader's 0.5% stop, "
                         f"1R target, costs): {best[0]} - they lost money, while holding QQQ made about {q['cagr']:.0f}% a year.")
    except Exception:
        pass
    if dropped:
        lines.append("Left out (too few prices after a data break): " + ", ".join(dropped))
    lines += ["", f"{'stock':7} {'per year':>9} {'QQQ same days':>14} {'total':>8} {'worst drop':>11}  years (return each calendar year)"]
    for r in sorted(rows, key=lambda r: -r["cagr"]):
        lines.append(f"{r['t']:7} {r['cagr']:>+8.1f}% {r['q_cagr']:>+13.1f}% {r['tot']:>+7.0f}% {r['dd']:>10.0f}%  "
                     + ", ".join(f"{y % 100:02d}:{v * 100:+.0f}" for y, v in r["years"].items())
                     + ("  (short)" if r["short"] else "")
                     + (f"  (data break: counted from {r['brk']})" if r.get("brk") else ""))
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    png = HERE / "stocks_vs_qqq.png"
    if _chart(rows, q, eq, png):
        try:
            import report_upload
            report_upload._put(cfg, "reports/stocks_vs_qqq.png", png.read_bytes(), "Chart: stocks vs QQQ")
        except Exception:
            pass
    return text


if __name__ == "__main__":
    print(run())
