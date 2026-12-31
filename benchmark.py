"""
Random-entry yardstick: does each strategy pick better moments than chance?

For every past trade it knows (lessons.json) whose day still has 5-minute data, it replays
the trade's entry and 20 random entries on the same stock and day, with the same side, the
same stop size, a target at 2x the stop, and the same 15:50 exit. Both use the same simple
exit, so only the choice of entry moment is compared. A strategy "beats random" only if its
edge over the random entries is bigger than luck would explain, after allowing for the fact
that many strategies are being compared at once (Benjamini-Hochberg, 5% false-discovery rate).

This only measures; it changes nothing in the trading. Run: python3 benchmark.py
Writes benchmark.txt (and the Mac uploads it as reports/random_benchmark.txt).
"""
from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from datetime import datetime

import soloway_trader as st

HERE = st.HERE
RANDOM_PER_TRADE = 20


def _run_to_close(day_bars, k, side, stop_pct, out_at="15:45"):
    """Let it run: original stop only (no half-sale, target, break-even or time stop), out at the
    close of the 15:45 bar. Result in R before costs."""
    entry = float(day_bars["Close"].iat[k])
    dist = entry * stop_pct / 100
    sgn = 1 if side == "long" else -1
    stop = entry - sgn * dist
    hm = day_bars.index.strftime("%H:%M")
    for j in range(k + 1, len(day_bars)):
        if (float(day_bars["Low"].iat[j]) <= stop) if sgn > 0 else (float(day_bars["High"].iat[j]) >= stop):
            return -1.0
        if hm[j] >= out_at:
            return (float(day_bars["Close"].iat[j]) - entry) * sgn / dist
    return (float(day_bars["Close"].iat[-1]) - entry) * sgn / dist


def _sim(day_bars, k, side, stop_pct):
    """R result of entering at the close of bar k, stop stop_pct%, target 2R, out at 15:50."""
    entry = float(day_bars["Close"].iat[k])
    dist = entry * stop_pct / 100
    if dist <= 0:
        return None
    sgn = 1 if side == "long" else -1
    stop, target = entry - sgn * dist, entry + sgn * 2 * dist
    hm = day_bars.index.strftime("%H:%M")
    for j in range(k + 1, len(day_bars)):
        hi, lo = float(day_bars["High"].iat[j]), float(day_bars["Low"].iat[j])
        if (lo <= stop) if sgn > 0 else (hi >= stop):
            return -1.0
        if (hi >= target) if sgn > 0 else (lo <= target):
            return 2.0
        if hm[j] >= "15:50":
            return (float(day_bars["Close"].iat[j]) - entry) * sgn / dist
    return (float(day_bars["Close"].iat[-1]) - entry) * sgn / dist


def run(cfg=None, demo=False, out="benchmark.txt") -> str:
    import history
    cfg = cfg or st.load_config()
    trades = json.loads((HERE / "lessons.json").read_text()).get("trades", [])
    by_t = defaultdict(list)
    for t in trades:
        by_t[t["ticker"]].append(t)
    rng = random.Random(7)
    rows = defaultdict(list)                     # strategy -> [(day, actual R, mean random R)]
    run_rows = []                                # (day, R as traded with full costs, R letting it run)
    try:
        import watchdog
    except Exception:
        watchdog = None
    for ticker, ts in by_t.items():
        if watchdog:
            watchdog.beat("random yardstick")
        df = history.bars(ticker, cfg, demo, 59)
        if df is None or not len(df):
            continue
        days = {d: g for d, g in df.groupby(df.index.date)}
        for t in ts:
            try:
                when = datetime.strptime(t["entry_date"][:16], "%Y-%m-%d %H:%M")
            except Exception:
                continue
            g = days.get(when.date())
            if g is None or len(g) < 40:
                continue
            hm = list(g.index.strftime("%H:%M"))
            k = next((i for i, h in enumerate(hm) if h >= when.strftime("%H:%M")), None)
            stop_pct = float(t.get("ctx", {}).get("stop_pct") or 0.5)
            if k is None:
                continue
            a = _sim(g, k, t["side"], stop_pct)
            # only from the signal onward: the side was chosen at the signal, so earlier moments
            # would use information the random entry could not have had (fix 2026-12-25)
            pool = [i for i, h in enumerate(hm) if i >= k and "09:45" <= h <= "15:30"]
            if not pool:
                continue
            rs = [_sim(g, i, t["side"], stop_pct) for i in rng.sample(pool, min(RANDOM_PER_TRADE, len(pool)))]
            rs = [r for r in rs if r is not None]
            if a is None or not rs:
                continue
            rows[t["setup"]].append((when.date(), a, sum(rs) / len(rs)))
            cost_R = 2 * 0.02 / max(stop_pct, 0.05)          # entry + exit slippage, in R
            real = float(t.get("R", 0)) - (0 if t.get("exit_cost") else 0.02 / max(stop_pct, 0.05))
            run_rows.append((when.date(), real, _run_to_close(g, k, t["side"], stop_pct) - cost_R))
    all_days = sorted({d for v in rows.values() for d, _, _ in v})
    half = all_days[len(all_days) // 2] if all_days else None
    res = []
    for s, v in rows.items():
        n = len(v)
        # luck is judged on daily averages of the edge (trades on the same day move together;
        # fix 2026-12-31 - before, each trade counted as independent, which made luck look too small)
        byd = defaultdict(list)
        for d, a, r in v:
            byd[d].append(a - r)
        dd = [sum(x) / len(x) for x in byd.values()]
        m = sum(dd) / len(dd)
        sd = math.sqrt(sum((x - m) ** 2 for x in dd) / (len(dd) - 1)) if len(dd) > 1 else 0
        z = m / (sd / math.sqrt(len(dd))) if sd > 0 else 0
        p = 0.5 * math.erfc(z / math.sqrt(2))                # chance luck alone gives an edge this big
        old = [a - r for d, a, r in v if d < half]
        new = [a - r for d, a, r in v if d >= half]
        res.append({"strategy": s, "n": n, "days": len(dd), "actual": sum(a for _, a, _ in v) / n,
                    "random": sum(r for _, _, r in v) / n, "edge": sum(a - r for _, a, r in v) / n, "dmean": m, "p": p,
                    "old": sum(old) / len(old) if old else None, "new": sum(new) / len(new) if new else None})
    res.sort(key=lambda r: r["p"])
    tested = [r for r in res if r["n"] >= 30]
    # Benjamini-Hochberg: allow for many strategies being compared at once
    cutoff = 0
    for i, r in enumerate(tested, 1):
        if r["p"] <= 0.05 * i / len(tested):
            cutoff = i
    for i, r in enumerate(tested, 1):
        r["beats"] = i <= cutoff and r["edge"] > 0 and r["dmean"] > 0
    lines = [f"RANDOM-ENTRY YARDSTICK ({datetime.now():%Y-%m-%d %H:%M})",
             "Same stock, day, side and stop; target 2x stop; out at 15:50. Only the entry moment differs.",
             "No costs on either side (they cancel in the edge). Luck p is judged on daily averages of the edge",
             f"(since 2026-12-31; earlier nights counted each trade alone, so their p were too small). Older/newer split at {half or '-'}.",
             f"{'strategy':34} {'trades':>6} {'days':>4} {'strategy R':>10} {'random R':>9} {'edge':>7} {'older':>6} {'newer':>6} {'luck p':>7}  verdict"]
    for r in res:
        verdict = ("BEATS RANDOM" if r.get("beats") else "no better than random") if r["n"] >= 30 else "too few trades"
        if r["n"] >= 30 and r["edge"] < 0 and r["dmean"] < 0 and r["p"] > 0.95:
            verdict = "WORSE than random"
        fo = lambda x: f"{x:>+6.3f}" if x is not None else f"{'-':>6}"
        lines.append(f"{r['strategy'][:34]:34} {r['n']:>6} {r['days']:>4} {r['actual']:>+10.3f} {r['random']:>+9.3f} "
                     f"{r['edge']:>+7.3f} {fo(r['old'])} {fo(r['new'])} {r['p']:>7.3f}  {verdict}")
    lines += ["", "LET WINNERS RUN (idea): same entries and original stop, no half-sale, target, break-even",
              "move or time stop, out at the close of the 15:45 bar; both with entry and exit costs.",
              "Luck is judged on daily averages (trades on the same day move together)."]
    if len(run_rows) < 100:
        lines.append(f"  too few trades with price data ({len(run_rows)})")
    else:
        days = sorted({d for d, _, _ in run_rows})
        cut = days[len(days) // 2]
        for label, part in (("ALL", run_rows), (f"OLDER (before {cut})", [r for r in run_rows if r[0] < cut]),
                            (f"NEWER (from {cut})", [r for r in run_rows if r[0] >= cut])):
            if not part:
                continue
            n = len(part)
            a = sum(r[1] for r in part) / n
            b = sum(r[2] for r in part) / n
            byd = defaultdict(list)
            for d, x, y in part:
                byd[d].append(y - x)
            dd = [sum(v) / len(v) for v in byd.values()]
            m = sum(dd) / len(dd)
            sd = math.sqrt(sum((x - m) ** 2 for x in dd) / (len(dd) - 1)) if len(dd) > 1 else 0
            z = m / (sd / math.sqrt(len(dd))) if sd else 0
            p = 0.5 * math.erfc(z / math.sqrt(2))
            lines.append(f"  {label}: {n} trades | as traded: won {sum(r[1] > 0 for r in part) / n * 100:.0f}%, avg {a:+.3f}R"
                         f" | letting it run: won {sum(r[2] > 0 for r in part) / n * 100:.0f}%, avg {b:+.3f}R"
                         f" | gap {b - a:+.3f}R, luck chance {p:.3f} over {len(dd)} days")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    import sys
    print(run(demo="--demo" in sys.argv))
