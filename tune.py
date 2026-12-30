"""
Setup tuning on the 10-year history (measuring only; Erik, 2026-12-30: "change set ups on the last 10
year stock test till its perfected"). Nothing here trades or changes either account.

How it avoids fooling itself (searching thousands of versions on the same years finds lucky ones):
  * TRAINING years 2017-2022 are the only years used to choose. HOLDOUT years 2023-2026 are never used
    to choose anything; they only check the versions that were chosen on the training years.
  * Every version tried is counted and reported. Each round's grid is written down below before it runs.
  * A chosen version counts as real only if, in the holdout years, it makes money after full costs and
    its luck chance (quarterly averages) passes Benjamini-Hochberg at 1% across all the chosen versions.

ROUND 1 grid (written 2026-12-30, before the first run). For every setup the trader knows, on the 100
most-traded stored stocks, every 5th trading day, first signal of each setup per day, 9:45-15:30:
  exits   stop 0.5%, 0.75% or 1% (the setup's own stop widened to that size; setups that need a wider
          stop are skipped; 1% added for Erik's question "would a 1% stop work better", 2026-12-30);
          target 1R, 2R, 3R or none (hold to 15:50);
          breakeven: none, or stop moved to the entry once the trade is up 1R  -> 24 exits
  filters entry time: any / 9:45-10:59 / 11:00-13:59 / 14:00-15:30;
          daily trend (yesterday's close vs its 20-day average, so no look-ahead): any / with / against;
          signal-bar volume vs the last 20 bars: any / heavy (1.5x or more) / not heavy  -> 36 filters
  = 864 versions per setup. Costs 0.02% each way on entry and exit (as the trader), out by 15:50.
  Breadth check (added 2026-12-30, still before the first run): a chosen version also fails unless at
  least 60% of the stocks with 10+ holdout trades made money with it after costs.
  Choosing: per setup, the version with the best training average R among those with at least 300
  training trades and money made in at least 4 of the 6 training years.

PREDICTION (written before the first run): the chosen versions will look profitable on the training
years (that is what choosing does), mostly with the wider stops (0.75-1%) and 2-3R or no target; on the holdout
years most will lose again, and at most 1-2 of about 20 will pass. Together the chosen versions will
make less than +0.03R a trade in the holdout years. On the 1% stop: it loses less per trade than 0.5%
(costs are a smaller share of a wider stop: about 0.04R instead of 0.08R), but still loses after
costs in both the training and holdout years, at every target.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime

import soloway_trader as st
import strategies as sb

HERE = st.HERE
ROUND = 1
OUT = HERE / f"book_tune{ROUND}"
EVERY = 5
STOCKS = 100
COST = 0.02
TRAIN_END = 2022                     # training years <= 2022, holdout >= 2023
MIN_TRAIN_N = 300
MIN_GOOD_YEARS = 4
MIN_STOCK_TRADES = 10                # breadth check (added 2026-12-30 before the first run): a passing version
MIN_STOCK_SHARE = 0.60               # must make money on 60%+ of the stocks with 10+ holdout trades
STOPS = (("0.5%", 0.5), ("0.75%", 0.75), ("1%", 1.0))        # stop size = max(own stop, this); skip if own is wider
TARGETS = (1.0, 2.0, 3.0, None)
BE = (False, True)
WINDOWS = (("any", "00:00", "99:99"), ("early", "09:45", "10:59"), ("mid", "11:00", "13:59"), ("late", "14:00", "15:30"))
TRENDS = ("any", "with", "against")
VOLS = ("any", "heavy", "not heavy")
PREDICTION = ("PREDICTION (before the first run): chosen versions look profitable on 2017-2022 (that is what choosing "
              "does), mostly the wider stops with 2-3R or no target; in 2023-2026 most lose again, at most 1-2 of ~20 pass, "
              "and together they make less than +0.03R a trade in the holdout years. 1% stop: loses less per trade than "
              "0.5% but still loses after costs in both periods, at every target.")


def exit_name(sm, tr, be):
    return f"{sm} stop, {'no target' if tr is None else f'{tr:g}R target'}{', breakeven at 1R' if be else ''}"


EXITS = [exit_name(s[0], t, b) for s in STOPS for t in TARGETS for b in BE]


def _play(g, i, side, entry, sig_stop):
    """One signal through every exit. Returns {exit_name: R} after costs."""
    sgn = 1 if side == "long" else -1
    slip = COST / 100
    raw = abs(entry - sig_stop) / entry * 100
    hi = g["High"].to_numpy(float)
    lo = g["Low"].to_numpy(float)
    cl = g["Close"].to_numpy(float)
    hm = list(g.index.strftime("%H:%M"))
    fill = entry * (1 + sgn * slip)
    out = {}
    for name, size in STOPS:
        if raw > size + 1e-9 or raw <= 0:
            continue
        sp = size
        dist = fill * sp / 100
        for tr in TARGETS:
            for be in BE:
                stop = fill - sgn * dist
                tgt = None if tr is None else fill + sgn * dist * tr
                one_r = fill + sgn * dist
                px = cl[-1]
                for j in range(i + 1, len(g)):
                    if (lo[j] <= stop) if sgn > 0 else (hi[j] >= stop):      # stop first (cautious)
                        px = stop
                        break
                    if tgt is not None and ((hi[j] >= tgt) if sgn > 0 else (lo[j] <= tgt)):
                        px = tgt
                        break
                    if hm[j] >= "15:50":
                        px = cl[j]
                        break
                    if be and ((hi[j] >= one_r) if sgn > 0 else (lo[j] <= one_r)):
                        stop = fill                                       # from the next bar on
                px *= (1 - sgn * slip)
                out[exit_name(name, tr, be)] = (px - fill) * sgn / dist
    return out


def _tags(df, g, i, k, side, day_trend):
    h = g.index[i].strftime("%H:%M")
    win = next(w for w, a, b in WINDOWS[1:] if a <= h <= b) if "09:45" <= h <= "15:30" else "late"
    tr = "with" if (day_trend > 0) == (side == "long") else "against"
    v = df["Volume"].iloc[max(0, k - 20):k].mean()
    vol = "heavy" if v and df["Volume"].iat[k] >= 1.5 * v else "not heavy"
    return win, tr, vol


def study_stock(ticker: str, cfg, load, should_stop=lambda: False) -> bool:
    """Store per setup -> 'exit|window|trend|vol' -> year -> [n, wins, sumR, sumR^2] (only counts)."""
    try:
        import watchdog
    except Exception:
        watchdog = None
    OUT.mkdir(exist_ok=True)
    res = {"ticker": ticker, "cells": {}, "q": {}}
    full = load(ticker)
    if full is None or len(full) < 500:
        (OUT / f"{ticker}.json").write_text(json.dumps(res))
        return True
    ic = {**cfg, **cfg["intraday"]}
    df = st.add_indicators(full)
    pos = {d: k for k, d in enumerate(df.index)}
    daily = df["Close"].groupby(df.index.date).last()
    trend = (daily - daily.rolling(20).mean()).shift(1)           # yesterday's close vs its 20-day average
    days = sorted(set(df.index.date))
    for n, day in enumerate(days[20::EVERY]):
        if should_stop():
            return False
        if watchdog and n % 20 == 0:
            watchdog.beat(f"setup tuning {ticker}")
        g = df[df.index.date == day]
        dt = trend.get(day)
        if len(g) < 60 or dt is None or dt != dt or dt == 0:
            continue
        hm = list(g.index.strftime("%H:%M"))
        seen = set()
        yr = str(day.year)
        qtr = f"{day.year}-Q{(day.month - 1) // 3 + 1}"
        for i, h in enumerate(hm):
            if h < "09:45" or h > "15:30":
                continue
            k = pos[g.index[i]]
            lo_ = max(0, k - 800)
            w = df.iloc[lo_:k + 1]
            sigs = []
            try:
                s = st.find_signal(w, k - lo_, ticker, ic)
                if s:
                    sigs.append(s)
            except Exception:
                pass
            try:
                sigs += sb.find_signals(w, k - lo_, ticker, ic)
            except Exception:
                pass
            for s in sigs:
                if s.setup in seen:
                    continue
                seen.add(s.setup)
                win, tr, vol = _tags(df, g, i, k, s.side, float(dt))
                for ex, r in _play(g, i, s.side, s.entry, s.stop).items():
                    r = float(r)
                    key = f"{ex}|{win}|{tr}|{vol}"
                    c = res["cells"].setdefault(s.setup, {}).setdefault(key, {}).setdefault(yr, [0, 0, 0.0, 0.0])
                    c[0] += 1; c[1] += int(r > 0); c[2] = round(c[2] + r, 4); c[3] = round(c[3] + r * r, 4)
                    if int(yr) > TRAIN_END:      # quarterly sums for the holdout luck check
                        q = res["q"].setdefault(s.setup, {}).setdefault(key, {}).setdefault(qtr, [0, 0.0])
                        q[0] += 1; q[1] = round(q[1] + r, 4)
    (OUT / f"{ticker}.json").write_text(json.dumps(res))
    return True


def done() -> set:
    return {p.stem for p in OUT.glob("*.json")} if OUT.exists() else set()


def todo(cfg, have) -> list:
    import history
    return [t for t in history.wanted(cfg) if t in have][:STOCKS]


def _match(key, ex, win, tr, vol):
    e, w, t, v = key.split("|")
    return e == ex and (win == "any" or w == win) and (tr == "any" or t == tr) and (vol == "any" or v == vol)


def _p_above0(xs):
    if len(xs) < 3:
        return 1.0
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))
    return 0.5 * math.erfc(m / (sd / math.sqrt(len(xs))) / math.sqrt(2)) if sd else (0.0 if m > 0 else 1.0)


def _versions():
    for ex in EXITS:
        for win, _, _ in WINDOWS:
            for tr in TRENDS:
                for vol in VOLS:
                    yield ex, win, tr, vol


def _vname(v):
    ex, win, tr, vol = v
    f = [x for x in (f"{win} entries" if win != "any" else "", f"{tr} the daily trend" if tr != "any" else "",
                     f"{vol} volume" if vol != "any" else "") if x]
    return ex + ("; " + ", ".join(f) if f else "")


def run(cfg=None, out="tune.txt") -> str:
    cells = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0, 0.0, 0.0])))
    qs = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0.0])))
    stocks = 0
    per_stock = []                       # holdout cells per stock, for the breadth check
    for p in (OUT.glob("*.json") if OUT.exists() else []):
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        stocks += 1
        per_stock.append({su: {k: {y: v for y, v in yrs.items() if int(y) > TRAIN_END} for k, yrs in keys.items()}
                          for su, keys in r.get("cells", {}).items()})
        for setup, keys in r.get("cells", {}).items():
            for key, yrs in keys.items():
                for y, (n, w, s, s2) in yrs.items():
                    c = cells[setup][key][y]
                    c[0] += n; c[1] += w; c[2] += s; c[3] += s2
        for setup, keys in r.get("q", {}).items():
            for key, qq in keys.items():
                for q, (n, s) in qq.items():
                    c = qs[setup][key][q]
                    c[0] += n; c[1] += s
    vers = list(_versions())
    lines = [f"SETUP TUNING, ROUND {ROUND} ({datetime.now():%Y-%m-%d %H:%M})  - measuring only, nothing changed in the trader",
             f"{stocks} of {STOCKS} stocks done (every {EVERY}th trading day). Choose on 2017-{TRAIN_END} only; check on "
             f"{TRAIN_END + 1}-2026 only. Costs 0.02% each way, out by 15:50.",
             PREDICTION, ""]
    if not cells:
        lines.append("No results yet (runs in spare hours on the Mac, on the long price history).")
        (HERE / out).write_text("\n".join(lines))
        return "\n".join(lines)
    tried = len(vers) * len(cells)
    lines.append(f"Versions tried this round: {tried:,} ({len(vers)} per setup x {len(cells)} setups). "
                 "Running total of versions tried, all rounds: " + f"{tried:,}.")
    lines.append("")

    def agg(setup, v, years):
        n = w = 0; s = 0.0; by = {}
        for key, yrs in cells[setup].items():
            if not _match(key, *v):
                continue
            for y, (a, b, c, _) in yrs.items():
                if years(int(y)):
                    n += a; w += b; s += c
                    t = by.setdefault(y, [0, 0.0]); t[0] += a; t[1] += c
        return n, w, s, by

    def qser(setup, v):
        out = defaultdict(lambda: [0, 0.0])
        for key, qq in qs[setup].items():
            if _match(key, *v):
                for q, (n, s) in qq.items():
                    out[q][0] += n; out[q][1] += s
        return [s / n for q, (n, s) in sorted(out.items()) if n]

    base_v = (exit_name("0.5%", 2.0, False), "any", "any", "any")
    picks = []
    for setup in sorted(cells):
        best = None
        for v in vers:
            n, w, s, by = agg(setup, v, lambda y: y <= TRAIN_END)
            if n < MIN_TRAIN_N:
                continue
            good = sum(1 for y, (a, c) in by.items() if a and c > 0)
            if good < MIN_GOOD_YEARS:
                continue
            if best is None or s / n > best[1]:
                best = (v, s / n, n, w / n)
        bn, bw, bs, _ = agg(setup, base_v, lambda y: y <= TRAIN_END)
        hn, hw, hs, _ = agg(setup, base_v, lambda y: y > TRAIN_END)
        row = {"setup": setup, "base_train": bs / bn if bn else None, "base_hold": hs / hn if hn else None,
               "base_hold_n": hn}
        if best:
            v = best[0]
            n2, w2, s2, by2 = agg(setup, v, lambda y: y > TRAIN_END)
            row.update(v=v, train=best[1], train_n=best[2], train_wr=best[3] * 100,
                       hold=s2 / n2 if n2 else None, hold_n=n2, hold_wr=w2 / n2 * 100 if n2 else None,
                       hold_years={y: c / a for y, (a, c) in sorted(by2.items()) if a},
                       p=_p_above0(qser(setup, v)))
        picks.append(row)
    def breadth(setup, v):
        """Stocks with 10+ holdout trades for this version, and how many of them made money after costs."""
        n_st = good = 0
        for ps in per_stock:
            n = 0; tot = 0.0
            for key, yrs in ps.get(setup, {}).items():
                if _match(key, *v):
                    for a, b, c, _ in yrs.values():
                        n += a; tot += c
            if n >= MIN_STOCK_TRADES:
                n_st += 1; good += tot > 0
        return n_st, good

    for r in picks:
        if "v" in r:
            r["st_n"], r["st_good"] = breadth(r["setup"], r["v"])
            r["st_ok"] = r["st_n"] > 0 and r["st_good"] / r["st_n"] >= MIN_STOCK_SHARE
    chosen = [r for r in picks if "v" in r and r["hold_n"]]
    chosen.sort(key=lambda r: r["p"])
    cut = 0
    for k, r in enumerate(chosen, 1):
        if r["p"] <= 0.01 * k / len(chosen):
            cut = k
    passed = [r for r in chosen[:cut] if r["hold"] > 0 and r["st_ok"]]
    for r in chosen:
        r["pass"] = r in passed

    lines.append("STOP SIZE COMPARISON (all setups together, no filters, no breakeven), training years | holdout years:")
    for sm, _ in STOPS:
        for tr in TARGETS:
            v = (exit_name(sm, tr, False), "any", "any", "any")
            a = [agg(su, v, lambda y: y <= TRAIN_END) for su in cells]
            b = [agg(su, v, lambda y: y > TRAIN_END) for su in cells]
            an, aw, as_ = sum(x[0] for x in a), sum(x[1] for x in a), sum(x[2] for x in a)
            bn, bw, bs = sum(x[0] for x in b), sum(x[1] for x in b), sum(x[2] for x in b)
            if an and bn:
                lines.append(f"  {exit_name(sm, tr, False):24} train {an:>7} trades {aw / an * 100:>3.0f}% won {as_ / an:+.3f}R"
                             f" | holdout {bn:>7} trades {bw / bn * 100:>3.0f}% won {bs / bn:+.3f}R")
    lines.append("")
    lines.append("PER SETUP: the current version (0.5% stop, 2R target, no filters) vs the best version chosen on "
                 f"2017-{TRAIN_END}, then checked on {TRAIN_END + 1}-2026:")
    for r in picks:
        bt = "n/a" if r["base_train"] is None else f"{r['base_train']:+.3f}R"
        bh = "n/a" if r["base_hold"] is None else f"{r['base_hold']:+.3f}R"
        lines.append(f"* {r['setup']}: current version train {bt}, holdout {bh} ({r['base_hold_n']} trades)")
        if "v" not in r:
            lines.append(f"    no version with {MIN_TRAIN_N}+ training trades made money in {MIN_GOOD_YEARS}+ training years")
            continue
        hy = ", ".join(f"{y}: {x:+.2f}" for y, x in r.get("hold_years", {}).items())
        lines.append(f"    chosen: {_vname(r['v'])}")
        lines.append(f"    train {r['train']:+.3f}R ({r['train_n']} trades, {r['train_wr']:.0f}% won) -> holdout "
                     + ("n/a" if r["hold"] is None else f"{r['hold']:+.3f}R ({r['hold_n']} trades, {r['hold_wr']:.0f}% won)")
                     + f", luck {r['p']:.3f}{'  PASSED' if r['pass'] else ''}")
        if hy:
            lines.append(f"    holdout by year: {hy}")
        if r["st_n"]:
            lines.append(f"    holdout stocks making money (10+ trades each): {r['st_good']} of {r['st_n']} "
                         f"({r['st_good'] / r['st_n'] * 100:.0f}%; needs {MIN_STOCK_SHARE * 100:.0f}%)"
                         + ("" if r["st_ok"] else "  - too few stocks, counts as failed"))
        else:
            lines.append(f"    holdout stocks making money: no stock had {MIN_STOCK_TRADES}+ trades - counts as failed")
    lines.append("")
    tn = sum(r["train_n"] for r in chosen); ts = sum(r["train"] * r["train_n"] for r in chosen)
    hn = sum(r["hold_n"] for r in chosen); hs = sum(r["hold"] * r["hold_n"] for r in chosen)
    if tn and hn:
        lines.append(f"ALL CHOSEN VERSIONS TOGETHER: train {ts / tn:+.3f}R a trade ({tn} trades) -> holdout "
                     f"{hs / hn:+.3f}R a trade ({hn} trades). The drop from train to holdout is how much choosing flattered them.")
    lines.append(f"PASSED (money in the holdout years, beyond luck after counting the {len(chosen)} chosen versions, and "
                 f"money on at least {MIN_STOCK_SHARE * 100:.0f}% of the stocks with {MIN_STOCK_TRADES}+ holdout trades): "
                 + (", ".join(f"{r['setup']} - {_vname(r['v'])} ({r['hold']:+.3f}R)" for r in passed) if passed else "none."))
    held = len(passed) <= 2 and (not hn or hs / hn < 0.03)
    lines.append(f"Prediction {'held' if held else 'did not hold'}."
                 + ("" if stocks >= STOCKS else f" (Partial: {stocks} of {STOCKS} stocks - wait for all before deciding.)"))
    lines.append("Next round: only after this one finishes. A new round may refine the setups again, but it chooses on "
                 "the training years only, and every version it tries is added to the running total.")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
