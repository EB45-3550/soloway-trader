"""
Every strategy in the trader, replayed over the long stored price history (10 years with Massive's
Developer plan) - measuring only. Nothing here feeds the learner (Massive's terms forbid training
models on its data), and nothing changes how either account trades.

For each stored stock, every 3rd trading day (to keep it to a few nights of spare time), all the
trader's setups (the Soloway setups and the strategy book) are checked on each 5-minute bar from
9:45 to 15:30, the way the trader sees them. The first signal of each strategy each day is taken:
entry at that bar's close plus slippage, the strategy's own stop (skipped if wider than 0.5%, like
the trader) and target, out by 15:50, slippage paid on the way out too. (The daily-trend filter,
the learner's skips and the half-sale at 1R are left out, so this measures the raw setups.)

Work is done a stock at a time in spare hours (always_on.history_batch); only the results (counts and
averages, no prices) are kept in book_long/. The evening test writes the summary book_long.txt:
per strategy, trades, win rate, average R, how many years were positive, and the chance that luck
alone explains it (on daily averages, corrected for testing many strategies at once).
"""
from __future__ import annotations

import json
import math
from datetime import datetime

import soloway_trader as st
import strategies as sb

HERE = st.HERE
OUT = HERE / "book_long"
EVERY = 3


# stop limit / target pairs compared (main account: 0.5%; practice: 0.75% stop with 1.5% target).
# None = each strategy's own target.
VARIANTS = ((0.5, None), (0.75, None), (1.0, None), (0.5, 1.0), (0.75, 1.5))


def _vname(cap, tp):
    return f"stop<={cap}%" + (f" target {tp}%" if tp else "")


def _sim(g, i, sig, slip, cap=0.5, target_pct=None):
    sgn = 1 if sig.side == "long" else -1
    entry = sig.entry * (1 + sgn * slip)
    dist = abs(entry - sig.stop)
    if dist <= 0 or dist / entry * 100 > cap:
        return None
    if target_pct:            # the trader's quick target: target_pct or 2x the risk, whichever is smaller
        from types import SimpleNamespace
        tgt = sig.entry + sgn * min(sig.entry * target_pct / 100, 2 * abs(sig.entry - sig.stop))
        sig = SimpleNamespace(side=sig.side, entry=sig.entry, stop=sig.stop, target=tgt)
    hm = g.index.strftime("%H:%M")
    for j in range(i + 1, len(g)):
        hi, lo = float(g["High"].iat[j]), float(g["Low"].iat[j])
        if (lo <= sig.stop) if sgn > 0 else (hi >= sig.stop):
            px = sig.stop
            break
        if (hi >= sig.target) if sgn > 0 else (lo <= sig.target):
            px = sig.target
            break
        if hm[j] >= "15:50":
            px = float(g["Close"].iat[j])
            break
    else:
        px = float(g["Close"].iat[-1])
    px *= (1 - sgn * slip)
    return (px - entry) * sgn / dist


def study_stock(ticker: str, cfg, load, should_stop=lambda: False) -> bool:
    """Replay one stock. Returns True when finished (results saved)."""
    try:
        import watchdog
    except Exception:
        watchdog = None
    full = load(ticker)
    OUT.mkdir(exist_ok=True)
    res = {"ticker": ticker, "by_day": {}}        # setup -> {day: [n, wins, sumR]}
    if full is None or len(full) < 500:
        (OUT / f"{ticker}.json").write_text(json.dumps(res))
        return True
    ic = {**cfg, **cfg["intraday"]}
    slip = float(ic.get("slippage_pct", 0.02)) / 100
    df = st.add_indicators(full)
    pos = {d: k for k, d in enumerate(df.index)}
    days = sorted(set(df.index.date))
    for n, day in enumerate(days[20::EVERY]):
        if should_stop():
            return False
        if watchdog and n % 20 == 0:
            watchdog.beat(f"10-year strategy test {ticker}")
        g = df[df.index.date == day]
        if len(g) < 60:
            continue
        hm = list(g.index.strftime("%H:%M"))
        done = set()
        for i, h in enumerate(hm):
            if h < "09:45" or h > "15:30":
                continue
            k = pos[g.index[i]]
            lo = max(0, k - 800)
            win = df.iloc[lo:k + 1]
            sigs = []
            try:
                s = st.find_signal(win, k - lo, ticker, ic)
                if s:
                    sigs.append(s)
            except Exception:
                pass
            sigs += sb.find_signals(win, k - lo, ticker, ic)
            for s in sigs:
                if s.setup in done:
                    continue
                done.add(s.setup)
                for cap, tp in VARIANTS:
                    r = _sim(g, i, s, slip, cap, tp)
                    if r is None:
                        continue
                    key = s.setup if (cap, tp) == (0.5, None) else f"{s.setup} @{_vname(cap, tp)}"
                    c = res["by_day"].setdefault(key, {}).setdefault(str(day), [0, 0, 0.0])
                    c[0] += 1
                    c[1] += int(r > 0)
                    c[2] = round(c[2] + float(r), 4)
    (OUT / f"{ticker}.json").write_text(json.dumps(res))
    return True


def done() -> set:
    return {p.stem for p in OUT.glob("*.json")} if OUT.exists() else set()


def run(cfg=None, out="book_long.txt") -> str:
    import history
    agg = {}                                       # setup -> {day: [n, wins, sumR]}
    stocks = 0
    for p in (OUT.glob("*.json") if OUT.exists() else []):
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        stocks += 1
        for setup, days in r.get("by_day", {}).items():
            a = agg.setdefault(setup, {})
            for d, (n, w, s) in days.items():
                x = a.setdefault(d, [0, 0, 0.0])
                x[0] += n; x[1] += w; x[2] += s
    have = len(history.stored())
    lines = [f"10-YEAR STRATEGY TEST ({datetime.now():%Y-%m-%d %H:%M})  - measuring only, not used for learning",
             f"{stocks} of {have} stored stocks done so far (every {EVERY}rd trading day; raw setups: own stop and target, "
             "0.5% stop cap, out by 15:50, slippage both ways; no daily-trend filter or half-sale)."]
    rows = []
    for setup, days in agg.items():
        if "@" in setup:
            continue
        n = sum(v[0] for v in days.values())
        if not n:
            continue
        w = sum(v[1] for v in days.values())
        tot = sum(v[2] for v in days.values())
        daily = [v[2] / v[0] for v in days.values() if v[0]]
        m = sum(daily) / len(daily)
        sd = math.sqrt(sum((x - m) ** 2 for x in daily) / (len(daily) - 1)) if len(daily) > 1 else 0
        z = m / (sd / math.sqrt(len(daily))) if sd else 0
        p = 0.5 * math.erfc(z / math.sqrt(2))
        years = {}
        for d, v in days.items():
            y = years.setdefault(d[:4], [0, 0.0])
            y[0] += v[0]; y[1] += v[2]
        pos_years = sum(1 for v in years.values() if v[1] > 0)
        rows.append((setup, n, w / n * 100, tot / n, pos_years, len(years), p, years))
    rows.sort(key=lambda r: r[6])
    # Benjamini-Hochberg over all strategies tested
    m_tests = len([r for r in rows if r[1] >= 100])
    cutoff = 0
    for k, r in enumerate([r for r in rows if r[1] >= 100], 1):
        if r[6] <= 0.01 * k / max(m_tests, 1):
            cutoff = k
    passed = {r[0] for r in [r for r in rows if r[1] >= 100][:cutoff]}
    lines.append(f"{'strategy':34} {'trades':>7} {'won':>5} {'avg R':>7} {'good years':>11} {'luck':>7}  verdict")
    for setup, n, wr, avg, py, ny, p, years in rows:
        if n < 100:
            verdict = "too few trades"
        elif setup in passed and avg > 0 and py >= 0.7 * ny:
            verdict = "HELD UP over the years"
        elif avg < 0:
            verdict = "loses over the years"
        else:
            verdict = "not proven"
        lines.append(f"{setup[:34]:34} {n:>7} {wr:>4.0f}% {avg:>+7.3f} {py:>5}/{ny:<5} {p:>7.3f}  {verdict}")
        lines.append("      by year (avg R): " + ", ".join(f"{y}: {v[1] / v[0]:+.2f}" for y, v in sorted(years.items()) if v[0]))
    # wider stop limits, all strategies together (each trade risks the same amount, results in R)
    lines += ["", "STOP LIMIT COMPARISON (all strategies together; a wider limit lets in setups the 0.5% limit turns away):"]
    for cap, tp in VARIANTS:
        name = _vname(cap, tp)
        keys = [k for k in agg if (("@" not in k) if (cap, tp) == (0.5, None) else k.endswith("@" + name))]
        own = "own targets" if tp is None else "quick target or 2R"
        n = sum(v[0] for k in keys for v in agg[k].values())
        if not n:
            lines.append(f"  {name} ({own}): no trades yet")
            continue
        w = sum(v[1] for k in keys for v in agg[k].values())
        tot = sum(v[2] for k in keys for v in agg[k].values())
        years = {}
        for k in keys:
            for d, v in agg[k].items():
                y = years.setdefault(d[:4], [0, 0.0]); y[0] += v[0]; y[1] += v[2]
        lines.append(f"  {name} ({own}): {n} trades, won {w / n * 100:.0f}%, avg {tot / n:+.3f}R; good years "
                     f"{sum(1 for v in years.values() if v[1] > 0)}/{len(years)}")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
