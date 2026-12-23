"""
Two-close breakout test (measuring only; nothing here trades or changes either account).

Idea from a Gareth Soloway live video Erik shared on 2026-12-23: don't trust the first candle that
breaks a chart pattern; wait for a second close past the level. Gareth gave no exact rule and was
talking about daily charts, so this is our own reading of it on 5-minute bars:

  A (as now):  enter at the close of the bar that breaks out.
  B (two-close): enter only if the NEXT 5-minute bar also closes past the breakout level,
               at that bar's close, with the same stop and target (skipped if the stop is then
               wider than 0.5%, or the target is already reached).

Pattern breakouts tested: every setup whose name has flag, triangle or breakout in it
(bull/bear flag, ascending/descending triangle, opening-range, Bollinger squeeze, inside-bar,
channel and flag breakouts), on the S&P picks with about 59 days of 5-minute bars.
Both pay costs on entry and exit (0.01% + the trader's slippage, each way), out by 15:50.

PREDICTION, written before the first run: waiting a bar filters some false breakouts but enters
later, nearer the target and further from the stop, so each win is smaller in R. Expected result:
no real difference (average R per trade within about 0.05R of each other, luck chance above 1%).
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
from datetime import datetime

import soloway_trader as st
import strategies as sb

HERE = st.HERE
WORDS = ("flag", "triangle", "breakout")
BUDGET_MIN = 25
PREDICTION = ("Prediction written before the first run: no real difference (average R within about 0.05R, "
              "luck chance above 1%), because waiting a bar enters later, nearer the target.")


def _is_breakout(setup: str) -> bool:
    s = setup.lower()
    return any(w in s for w in WORDS) and "gold" not in s


def _trade(g, j, side, entry_px, stop, target, cost):
    """Enter at bar j's close. Returns R after costs, or None if the trade isn't valid."""
    sgn = 1 if side == "long" else -1
    entry = entry_px * (1 + sgn * cost)
    dist = (entry - stop) * sgn
    if dist <= 0 or dist / entry * 100 > 0.5 or (target - entry) * sgn <= 0:
        return None
    hm = g.index.strftime("%H:%M")
    px = float(g["Close"].iat[-1])
    for k in range(j + 1, len(g)):
        hi, lo = float(g["High"].iat[k]), float(g["Low"].iat[k])
        if (lo <= stop) if sgn > 0 else (hi >= stop):
            px = stop
            break
        if (hi >= target) if sgn > 0 else (lo <= target):
            px = target
            break
        if hm[k] >= "15:50":
            px = float(g["Close"].iat[k])
            break
    px *= (1 - sgn * cost)
    return (px - entry) * sgn / dist


def _p_greater(xs):
    """One-sided chance that the mean of xs is above 0 by luck alone (normal approximation)."""
    n = len(xs)
    if n < 2:
        return 1.0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    if not sd:
        return 1.0
    return 0.5 * math.erfc(m / (sd / math.sqrt(n)) / math.sqrt(2))


def run(cfg=None, demo=False, out="confirm.txt", tickers=None) -> str:
    from autopilot import get_intraday_many
    cfg = cfg or st.load_config()
    ic = {**cfg, **cfg["intraday"]}
    cost = (0.01 + float(ic.get("slippage_pct", 0.02))) / 100
    try:
        watch = __import__("watchdog")
    except Exception:
        watch = None
    if tickers is None:
        import history
        tickers = history.wanted(cfg)
    t0 = time.time()
    A = defaultdict(list)          # setup -> [(day, R)]
    B = defaultdict(list)
    no_confirm = defaultdict(int)
    done = 0
    for n0 in range(0, len(tickers), 25):
        if time.time() - t0 > BUDGET_MIN * 60:
            break
        frames = get_intraday_many(tickers[n0:n0 + 25], cfg, demo, 59)
        for t, raw in frames.items():
            if time.time() - t0 > BUDGET_MIN * 60:
                break
            if raw is None or len(raw) < 400:
                continue
            if watch:
                watch.beat(f"two-close test {t}")
            df = st.add_indicators(raw)
            pos = {d: k for k, d in enumerate(df.index)}
            for day in sorted(set(df.index.date))[5:]:
                g = df[df.index.date == day]
                if len(g) < 60:
                    continue
                hm = list(g.index.strftime("%H:%M"))
                seen = set()
                for i, h in enumerate(hm[:-1]):
                    if h < "09:45" or h > "15:25":
                        continue
                    k = pos[g.index[i]]
                    win = df.iloc[max(0, k - 300):k + 1]
                    sigs = []
                    try:
                        s = st.find_signal(win, len(win) - 1, t, ic)
                        if s:
                            sigs.append(s)
                    except Exception:
                        pass
                    try:
                        sigs += sb.find_signals(win, len(win) - 1, t, ic)
                    except Exception:
                        pass
                    for s in sigs:
                        if not _is_breakout(s.setup) or s.setup in seen:
                            continue
                        seen.add(s.setup)
                        a = _trade(g, i, s.side, float(g["Close"].iat[i]), s.stop, s.target, cost)
                        if a is None:
                            continue
                        A[s.setup].append((str(day), a))
                        sgn = 1 if s.side == "long" else -1
                        nxt = float(g["Close"].iat[i + 1])
                        if (nxt - s.level) * sgn > 0:
                            b = _trade(g, i + 1, s.side, nxt, s.stop, s.target, cost)
                            if b is not None:
                                B[s.setup].append((str(day), b))
                                continue
                        no_confirm[s.setup] += 1
            done += 1
    lines = [f"TWO-CLOSE BREAKOUT TEST ({datetime.now():%Y-%m-%d %H:%M})  - measuring only, from Gareth Soloway's live video",
             "A = enter on the first close past the level (as now). B = enter only if the next 5-minute bar also closes past it.",
             f"{done} of {len(tickers)} stocks, about 59 days of 5-minute bars; costs {cost * 100:.3f}% each way; out by 15:50.",
             PREDICTION, ""]

    def summ(rows):
        if not rows:
            return "no trades"
        rs = [r for _, r in rows]
        return f"{len(rs):>5} trades  won {sum(r > 0 for r in rs) / len(rs) * 100:>3.0f}%  avg {sum(rs) / len(rs):+.3f}R  total {sum(rs):+.1f}R"

    allA = [x for v in A.values() for x in v]
    allB = [x for v in B.values() for x in v]
    lines.append("ALL PATTERN BREAKOUTS")
    lines.append(f"  A first close : {summ(allA)}")
    lines.append(f"  B two closes  : {summ(allB)}   ({sum(no_confirm.values())} breakouts had no second close)")
    # paired by day: is B's AVERAGE R per trade on a day better than A's? (luck on daily differences)
    # Bug fix 2026-12-23: this used to compare daily TOTALS, which rewards B just for taking fewer
    # trades of a losing setup (fewer trades = smaller total loss), not for better trades.
    da, db = defaultdict(list), defaultdict(list)
    for d, r in allA:
        da[d].append(r)
    for d, r in allB:
        db[d].append(r)
    diffs = [sum(db[d]) / len(db[d]) - sum(da[d]) / len(da[d]) for d in sorted(da) if db.get(d)]
    if diffs:
        p = _p_greater(diffs)
        lines.append(f"  Per day, B's average R per trade minus A's: {sum(diffs) / len(diffs):+.3f}R over {len(diffs)} days "
                     f"with trades in both; chance luck alone makes B look this good: {p:.3f}")
        lines.append("  (B's total R is smaller mostly because it takes fewer trades; that alone is not an edge.)")
        ra = sum(r for _, r in allA) / max(len(allA), 1)
        rb = sum(r for _, r in allB) / max(len(allB), 1)
        md = sum(diffs) / len(diffs)
        verdict = ("B (two closes) did better per trade and passes the luck test" if p < 0.01 and md > 0 else
                   "No proof that waiting for a second close helps" if md >= 0 else
                   "Waiting for a second close did worse per trade")
        lines.append(f"  Verdict: {verdict}. Prediction {'held' if abs(rb - ra) <= 0.05 and p >= 0.01 else 'did not hold'}.")
    lines += ["", "BY PATTERN"]
    for setup in sorted(A, key=lambda s: -len(A[s])):
        lines.append(f"  {setup[:32]:32} A: {summ(A[setup])}")
        lines.append(f"  {'':32} B: {summ(B.get(setup, []))}   (no second close: {no_confirm[setup]})")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
