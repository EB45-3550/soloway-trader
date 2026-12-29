"""
Win-rate search (measuring only; nothing here trades or changes either account).

Erik's goal (2026-12-25): a 70% win rate. A higher win rate is easy to get with a closer target,
but each win then pays less, so the question is which combinations reach about 70% wins AND still
make money after costs.

For the 100 most-traded stored stocks, every 5th trading day over the long price history, every
setup the trader knows (Soloway setups and the strategy book) is replayed on 5-minute bars from 9:45
to 15:30, first signal of each setup each day, entry at the bar's close plus slippage. Each signal
is then played out with every combination of:
  stop:   "trader" = the setup's stop widened to the learned minimum of 0.5%, as autopilot._try_entry
          does (skipped if the chart needs more than 0.5%); "practice" = the same but allowed up to
          0.75% (the practice trial); "wide" = 1.5x the trader stop (0.75%); "raw" = the setup's own
          stop with no minimum (kept as a separate line: tiny raw stops make costs huge in R)
  target: 0.25, 0.33, 0.5, 0.75, 1, 1.5, 2 times the risk
= 28 combinations per setup, each at 0.02% cost each way; for all setups together also at 0% and
0.01% each way (to show how much of the result is costs). The median stop size is recorded.
(Fixed 2026-12-25 after a review found the first version used raw stops only.) Out by 15:50, slippage paid on entry AND exit (costs grow as the stop
shrinks, which is what punishes tiny targets). A win is a trade that made money after costs.

Only counts are kept (book_winrate/, per setup, combination and month: trades, wins, total R), never
prices. Massive data is used only for this test, never for learning.

Judging: every setup x combination counts as one test (about 600), so a combination counts only if
its luck chance on monthly averages passes Benjamini-Hochberg at 1% across all of them, and it makes
money in both the older and newer halves of the months.

PREDICTION, written before the first run: about 70% wins only comes with targets of 0.25-0.33R (or
0.5R with the wider stops); all of those lose after costs (roughly -0.1R to -0.2R a trade) because
the costs take most of such a small win. No combination with 65%+ wins passes the luck and both-
halves checks.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime

import soloway_trader as st
import strategies as sb

HERE = st.HERE
OUT = HERE / "book_winrate2"          # v2 (trader's minimum stop); book_winrate/ was v1
EVERY = 5
STOCKS = 100
MIN_STOP = 0.5
STOPS = (("trader", 0.5, 1.0), ("practice", 0.75, 1.0), ("wide", 0.75, 1.5), ("raw", 0.5, None))
COSTS = (0.0, 0.01, 0.02)                 # % each way; per-setup detail is kept at 0.02
TARGETS = (0.25, 0.33, 0.5, 0.75, 1.0, 1.5, 2.0)
PREDICTION = ("Prediction written before the first run (unchanged for v2): ~70% wins only with targets of 0.25-0.33R (or "
              "0.5R with wider stops); all of those lose after costs (about -0.1R to -0.2R); none with 65%+ wins passes "
              "the checks. Added for v2 before its first run: with no costs, the trader-stop lines are close to 0R (no "
              "edge before costs either).")


def _name(sm, tr):
    return f"{sm} stop, target {tr:g}R"


def _play(g, i, side, sig_entry, sig_stop, cost_pct):
    """Play one signal through every stop/target combination at one cost. Returns {name: R}."""
    sgn = 1 if side == "long" else -1
    slip = cost_pct / 100
    entry = float(g["Close"].iat[i]) if sig_entry is None else sig_entry
    raw = abs(entry - sig_stop) / entry * 100          # the setup's own stop, % of price
    out = {}
    hi = g["High"].to_numpy(float)
    lo = g["Low"].to_numpy(float)
    cl = g["Close"].to_numpy(float)
    hm = list(g.index.strftime("%H:%M"))
    fill = entry * (1 + sgn * slip)
    for name, cap, mult in STOPS:
        sp = raw if mult is None else max(raw, MIN_STOP) * mult
        if sp <= 0 or sp > cap + 1e-9:
            continue
        dist = fill * sp / 100
        stop = fill - sgn * dist
        for tr in TARGETS:
            tgt = fill + sgn * dist * tr
            px = cl[-1]
            for j in range(i + 1, len(g)):
                if (lo[j] <= stop) if sgn > 0 else (hi[j] >= stop):
                    px = stop
                    break
                if (hi[j] >= tgt) if sgn > 0 else (lo[j] <= tgt):
                    px = tgt
                    break
                if hm[j] >= "15:50":
                    px = cl[j]
                    break
            px *= (1 - sgn * slip)
            out[_name(name, tr)] = (px - fill) * sgn / dist
    return out


def study_stock(ticker: str, cfg, load, should_stop=lambda: False) -> bool:
    try:
        import watchdog
    except Exception:
        watchdog = None
    OUT.mkdir(exist_ok=True)
    res = {"ticker": ticker, "by_month": {}, "all_costs": {}, "stops": []}
    # by_month: setup -> combo -> quarter -> [n, wins, sumR] at 0.02%; all_costs: cost -> combo -> quarter
    full = load(ticker)
    if full is None or len(full) < 500:
        (OUT / f"{ticker}.json").write_text(json.dumps(res))
        return True
    ic = {**cfg, **cfg["intraday"]}
    df = st.add_indicators(full)
    pos = {d: k for k, d in enumerate(df.index)}
    days = sorted(set(df.index.date))
    for n, day in enumerate(days[20::EVERY]):
        if should_stop():
            return False
        if watchdog and n % 20 == 0:
            watchdog.beat(f"win-rate search {ticker}")
        g = df[df.index.date == day]
        if len(g) < 60:
            continue
        hm = list(g.index.strftime("%H:%M"))
        seen = set()
        month = f"{day.year}-Q{(day.month - 1) // 3 + 1}"
        for i, h in enumerate(hm):
            if h < "09:45" or h > "15:30":
                continue
            k = pos[g.index[i]]
            lo_ = max(0, k - 800)
            win = df.iloc[lo_:k + 1]
            sigs = []
            try:
                s = st.find_signal(win, k - lo_, ticker, ic)
                if s:
                    sigs.append(s)
            except Exception:
                pass
            try:
                sigs += sb.find_signals(win, k - lo_, ticker, ic)
            except Exception:
                pass
            for s in sigs:
                if s.setup in seen:
                    continue
                seen.add(s.setup)
                res["stops"].append(round(abs(s.entry - s.stop) / s.entry * 100, 3))
                for cost in COSTS:
                    for combo, r in _play(g, i, s.side, s.entry, s.stop, cost).items():
                        c = res["all_costs"].setdefault(str(cost), {}).setdefault(combo, {}).setdefault(month, [0, 0, 0.0])
                        c[0] += 1
                        c[1] += int(r > 0)
                        c[2] = round(c[2] + float(r), 4)
                        if cost == 0.02:
                            c = res["by_month"].setdefault(s.setup, {}).setdefault(combo, {}).setdefault(month, [0, 0, 0.0])
                            c[0] += 1
                            c[1] += int(r > 0)
                            c[2] = round(c[2] + float(r), 4)
    (OUT / f"{ticker}.json").write_text(json.dumps(res))
    return True


def done() -> set:
    return {p.stem for p in OUT.glob("*.json")} if OUT.exists() else set()


def todo(cfg, have) -> list:
    import history
    return [t for t in history.wanted(cfg) if t in have][:STOCKS]


def _p_above0(xs):
    if len(xs) < 3:
        return 1.0
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))
    return 0.5 * math.erfc(m / (sd / math.sqrt(len(xs))) / math.sqrt(2)) if sd else 1.0


def run(cfg=None, out="winrate.txt") -> str:
    agg = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0, 0.0])))
    stocks = 0
    stops_all = []
    for p in (OUT.glob("*.json") if OUT.exists() else []):
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        stocks += 1
        for setup, combos in r.get("by_month", {}).items():
            for combo, months in combos.items():
                for m, (n, w, s) in months.items():
                    x = agg[setup][combo][m]
                    x[0] += n; x[1] += w; x[2] += s
    # "all setups together" for each combination, at each cost
    for p in (OUT.glob("*.json") if OUT.exists() else []):
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        stops_all.extend(r.get("stops", []))
        for cost, combos in r.get("all_costs", {}).items():
            key = "ALL SETUPS" if cost == "0.02" else f"ALL SETUPS (cost {cost}%)"
            for combo, months in combos.items():
                for m, (n, w, s_) in months.items():
                    x = agg[key][combo][m]
                    x[0] += n; x[1] += w; x[2] += s_
    lines = [f"WIN-RATE SEARCH ({datetime.now():%Y-%m-%d %H:%M})  - measuring only, for Erik's 70% goal",
             f"{stocks} stocks done (planned {STOCKS}; every {EVERY}th trading day of the long history). Each setup x stop x target "
             "combination is one test; costs on entry and exit; out by 15:50.",
             PREDICTION, ""]
    if stops_all:
        ss = sorted(stops_all)
        lines.append(f"Setups' own stops: median {ss[len(ss) // 2]:.3f}% of the price ({len(ss)} signals); "
                     f"{sum(x < MIN_STOP for x in ss) / len(ss) * 100:.0f}% were under the trader's 0.5% minimum.")
        lines.append("")
    rows = []
    for setup, combos in agg.items():
        for combo, months in combos.items():
            n = sum(v[0] for v in months.values())
            if n < 200:
                continue
            w = sum(v[1] for v in months.values())
            tot = sum(v[2] for v in months.values())
            ms = sorted(months)
            monthly = [months[m][2] / months[m][0] for m in ms if months[m][0]]   # per quarter
            h = len(ms) // 2
            old = [months[m] for m in ms[:h]]
            new = [months[m] for m in ms[h:]]
            ro = sum(v[2] for v in old) / max(sum(v[0] for v in old), 1)
            rn = sum(v[2] for v in new) / max(sum(v[0] for v in new), 1)
            rows.append({"setup": setup, "combo": combo, "n": n, "wr": w / n * 100, "avg": tot / n,
                         "old": ro, "new": rn, "p": _p_above0(monthly)})
    if not rows:
        lines.append("No results yet (needs the long price history; runs in spare hours on the Mac).")
    else:
        tests = [r for r in rows if not r["setup"].startswith("ALL SETUPS")]
        tests.sort(key=lambda r: r["p"])
        cut = 0
        for k, r in enumerate(tests, 1):
            if r["p"] <= 0.01 * k / len(tests):
                cut = k
        passed = {(r["setup"], r["combo"]) for r in tests[:cut]}
        winners = [r for r in tests if (r["setup"], r["combo"]) in passed and r["avg"] > 0 and r["old"] > 0 and r["new"] > 0]
        lines.append(f"{len(tests)} setup x combination tests counted for luck (Benjamini-Hochberg at 1%).")
        hi = [r for r in rows if r["wr"] >= 65 and r["setup"] != "ALL SETUPS (cost 0.0%)"
              and r["setup"] != "ALL SETUPS (cost 0.01%)"]
        lines.append(f"Combinations with 65%+ wins: {len(hi)}; of those making money after costs: "
                     f"{sum(r['avg'] > 0 for r in hi)}; passing luck and both halves: "
                     f"{sum((r['setup'], r['combo']) in passed and r['old'] > 0 and r['new'] > 0 for r in hi)}.")
        lines.append("")
        for key, label in (("ALL SETUPS", "0.02% cost each way (as the trader)"),
                           ("ALL SETUPS (cost 0.01%)", "0.01% cost each way"),
                           ("ALL SETUPS (cost 0.0%)", "NO costs (shows how much is costs)")):
            lines.append(f"ALL SETUPS TOGETHER, {label}:")
            for r in sorted([r for r in rows if r["setup"] == key], key=lambda r: (r["combo"].split()[0], -r["wr"])):
                lines.append(f"  {r['combo']:28} {r['n']:>8} trades  won {r['wr']:>3.0f}%  avg {r['avg']:+.3f}R  "
                             f"(older {r['old']:+.3f}, newer {r['new']:+.3f})")
            lines.append("")
        lines.append("")
        lines.append("HIGHEST WIN RATES (65%+), with their average result:")
        for r in sorted(hi, key=lambda r: -r["wr"])[:25]:
            if r["setup"].startswith("ALL SETUPS"):
                continue
            lines.append(f"  {r['setup'][:28]:28} {r['combo']:28} {r['n']:>7}  won {r['wr']:>3.0f}%  avg {r['avg']:+.3f}R  "
                         f"older {r['old']:+.3f} newer {r['new']:+.3f}  luck {r['p']:.3f}")
        lines.append("")
        lines.append("BEST AVERAGE RESULTS (any win rate):")
        for r in sorted(tests, key=lambda r: -r["avg"])[:10]:
            lines.append(f"  {r['setup'][:28]:28} {r['combo']:28} {r['n']:>7}  won {r['wr']:>3.0f}%  avg {r['avg']:+.3f}R  "
                         f"older {r['old']:+.3f} newer {r['new']:+.3f}  luck {r['p']:.3f}")
        lines.append("")
        if winners:
            lines.append("PASSED (makes money in both halves, beyond luck after counting every test):")
            for r in winners:
                lines.append(f"  {r['setup']} - {r['combo']}: won {r['wr']:.0f}%, avg {r['avg']:+.3f}R")
        else:
            lines.append("PASSED: none. No combination makes money in both halves beyond luck.")
        p70 = [r for r in hi if r["wr"] >= 68]
        held = all(r["avg"] < 0 for r in p70) and not any(
            (r["setup"], r["combo"]) in passed and r["old"] > 0 and r["new"] > 0 for r in hi)
        lines.append(f"Prediction {'held' if held else 'did not hold'}.")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
