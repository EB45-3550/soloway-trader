"""
"Outside value" day filter (measuring only; nothing here trades or changes either account).

Idea from a short video Erik shared on 2026-12-24 (market-profile style trading): each day has a
"value area", the price range where about 70% of the day's shares traded. When price is outside
yesterday's value area, the market is out of balance and tends to move. Our own reading (the clip
gives no exact rule and no results): today is an OUTSIDE day if yesterday closed outside yesterday's
value area, or today opened outside it. Everything else is an inside day.

Value area: yesterday's 5-minute bars (9:30-16:00), each bar's volume put at its typical price
(high+low+close)/3 in 40 price steps; start at the busiest step and add the busier neighbouring
step until 70% of the volume is covered.

It uses the 10-year strategy replay's results (book_long/, every strategy's raw setups, 0.5% stop,
own target, full costs both ways) and splits each stock's trades by whether that stock's day was
outside or inside. Long price history from Massive is used only for this test, never for learning.

Worth recommending only if outside-day trades make money after costs in BOTH halves of the data
(older and newer by date) and beat inside days by more than luck explains (below 1%, on daily
averages).

PREDICTION, written before the first run: about a third of days are outside days; trades on them do
a little better than on inside days (bigger moves), but still lose after costs and the gap is not
clearly beyond luck.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime

import numpy as np

import soloway_trader as st

HERE = st.HERE
PREDICTION = ("Prediction written before the first run: about a third of days are outside days; trades on them do a "
              "little better than inside days but still lose after costs, and the gap is not clearly beyond luck.")
STEPS = 40


def value_area(day_bars) -> tuple[float, float] | None:
    """(low, high) of the range holding 70% of the day's volume."""
    if day_bars is None or len(day_bars) < 30:
        return None
    tp = ((day_bars["High"] + day_bars["Low"] + day_bars["Close"]) / 3).to_numpy(float)
    vol = day_bars["Volume"].to_numpy(float)
    lo, hi = float(day_bars["Low"].min()), float(day_bars["High"].max())
    if hi <= lo or vol.sum() <= 0:
        return None
    edges = np.linspace(lo, hi, STEPS + 1)
    idx = np.clip(np.searchsorted(edges, tp, side="right") - 1, 0, STEPS - 1)
    prof = np.bincount(idx, weights=vol, minlength=STEPS)
    a = b = int(prof.argmax())
    got, need = prof[a], 0.7 * prof.sum()
    while got < need and (a > 0 or b < STEPS - 1):
        up = prof[b + 1] if b < STEPS - 1 else -1
        dn = prof[a - 1] if a > 0 else -1
        if up >= dn:
            b += 1
            got += up
        else:
            a -= 1
            got += dn
    return float(edges[a]), float(edges[b + 1])


def outside_days(df) -> dict[str, bool]:
    """date -> True if that day is an outside day (vs the day before's value area)."""
    rth = df[(df.index.strftime("%H:%M") >= "09:30") & (df.index.strftime("%H:%M") < "16:00")]
    out, prev = {}, None
    for day, g in rth.groupby(rth.index.date):
        if prev is not None:
            va = value_area(prev)
            if va:
                lo, hi = va
                yc = float(prev["Close"].iat[-1])
                op = float(g["Open"].iat[0])
                out[str(day)] = not (lo <= yc <= hi) or not (lo <= op <= hi)
        prev = g
    return out


def _mean_sd(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return m, sd


def _p_above0(xs):
    if len(xs) < 2:
        return 1.0
    m, sd = _mean_sd(xs)
    return 0.5 * math.erfc(m / (sd / math.sqrt(len(xs))) / math.sqrt(2)) if sd else 1.0


def _p_greater(a, b):
    """One-sided chance a's average beats b's by luck alone (Welch, normal approximation)."""
    if len(a) < 2 or len(b) < 2:
        return 1.0
    ma, sa = _mean_sd(a)
    mb, sb_ = _mean_sd(b)
    se = math.sqrt(sa ** 2 / len(a) + sb_ ** 2 / len(b))
    return 0.5 * math.erfc((ma - mb) / se / math.sqrt(2)) if se else 1.0


def run(cfg=None, out="value_area.txt", load=None) -> str:
    import history
    import book_long
    load = load or history.load
    rows = []                                    # (day, outside?, n, wins, sumR)
    stocks = days_seen = days_out = 0
    try:
        watch = __import__("watchdog")
    except Exception:
        watch = None
    for p in sorted(book_long.OUT.glob("*.json")) if book_long.OUT.exists() else []:
        try:
            res = json.loads(p.read_text())
        except Exception:
            continue
        if not res.get("by_day"):
            continue
        if watch:
            watch.beat(f"value-area test {p.stem}")
        df = load(p.stem)
        if df is None or not len(df):
            continue
        od = outside_days(df)
        stocks += 1
        days_seen += len(od)
        days_out += sum(od.values())
        for setup, days in res["by_day"].items():
            if "@" in setup:                     # only the trader's own 0.5% stop version
                continue
            for d, (n, w, s) in days.items():
                if d in od:
                    rows.append((d, od[d], n, w, s))
    lines = [f"OUTSIDE-VALUE DAY TEST ({datetime.now():%Y-%m-%d %H:%M})  - measuring only, from a video Erik shared",
             "Outside day = yesterday closed, or today opened, outside yesterday's value area (70% of its volume). "
             "Trades: the 10-year strategy replay (raw setups, 0.5% stop, full costs).",
             PREDICTION, ""]
    if not rows:
        lines.append("No results yet (needs the long price history and the 10-year strategy replay).")
    else:
        lines.append(f"{stocks} stocks; {days_out} of {days_seen} stock-days were outside days ({days_out / max(days_seen, 1) * 100:.0f}%).")
        rows.sort()

        def part(name, rs):
            res = {}
            for flag in (True, False):
                sub = [r for r in rs if r[1] == flag]
                n = sum(r[2] for r in sub)
                w = sum(r[3] for r in sub)
                tot = sum(r[4] for r in sub)
                by_day = defaultdict(lambda: [0, 0.0])
                for d, _, k, _, s in sub:
                    by_day[d][0] += k
                    by_day[d][1] += s
                daily = [s / k for k, s in by_day.values() if k]
                res[flag] = (n, w, tot, daily)
            (no, wo, to, do), (ni, wi, ti, di) = res[True], res[False]
            p_pos = _p_above0(do)
            p_gap = _p_greater(do, di)
            f = lambda n, w, t: f"{n:>7} trades  won {w / n * 100:>3.0f}%  avg {t / n:+.3f}R" if n else "      0 trades"
            lines.append(f"{name}")
            lines.append(f"   outside days: {f(no, wo, to)}   (luck chance it's above 0: {p_pos:.3f})")
            lines.append(f"   inside days : {f(ni, wi, ti)}   (luck chance outside beats inside: {p_gap:.3f})")
            return (to / no if no else 0), (ti / ni if ni else 0), p_pos, p_gap

        a = part("ALL", rows)
        h = len(rows) // 2
        o = part(f"OLDER half (to {rows[h - 1][0]})", rows[:h])
        n = part(f"NEWER half (from {rows[h][0]})", rows[h:])
        good = all(x[0] > 0 and x[0] > x[1] for x in (o, n)) and a[3] < 0.01 and a[2] < 0.01
        lines.append("")
        lines.append("Verdict: " + ("outside days make money in both halves and beat inside days beyond luck - worth "
                                     "recommending to Erik" if good else "no proof that outside days are worth trading "
                                                                         "differently - not recommended"))
        share = days_out / max(days_seen, 1)
        held = 0.2 <= share <= 0.45 and a[0] < 0 and a[0] >= a[1] and a[3] >= 0.01
        lines.append(f"Prediction {'held' if held else 'did not hold'} (outside share {share * 100:.0f}%, outside "
                     f"{a[0]:+.3f}R vs inside {a[1]:+.3f}R).")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
