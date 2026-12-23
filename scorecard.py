"""
Daily scorecard: for each trading day, how many trades, what share won (win rate) and the
average result per trade in R (1R = the amount risked). Shown for the main $100,000 account
and for the practice account that trades every setup on live prices, with a 5-day trend.

Win rate alone can mislead (many tiny wins and a few big losses still lose money), so the
average R per trade is shown next to it; that is the number that has to rise over time.
"""
from __future__ import annotations

from collections import defaultdict

COSTS_FROM = "2026-12-23"
WIDE_FROM = "2026-12-23"      # practice account allowed stops up to 0.75% (1.5% target) from this day (Erik restarted it mid-day)     # first day trades are charged slippage on the exit as well as the entry


def _days(rows):
    by = defaultdict(list)
    for day, r in rows:
        by[day].append(r)
    out = []
    for day in sorted(by):
        rs = by[day]
        out.append({"old_costs": day < COSTS_FROM, "day": day, "trades": len(rs), "win_rate": round(sum(r > 0 for r in rs) / len(rs) * 100),
                    "avg_R": round(sum(rs) / len(rs), 2)})
    # 5-day trend (all trades in the last 5 trading days)
    for k, d in enumerate(out):
        window = [r for x in out[max(0, k - 4):k + 1] for r in by[x["day"]]]
        d["win_rate_5d"] = round(sum(r > 0 for r in window) / len(window) * 100)
        d["avg_R_5d"] = round(sum(window) / len(window), 2)
    return out


def build(account: dict, lessons: dict, days: int = 10, practice_today: dict | None = None) -> dict:
    main = [(c["exit_date"][:10], c.get("R", 0)) for c in account.get("closed", [])]
    practice = [(t.get("entry_date", "")[:10], t.get("R", 0)) for t in lessons.get("trades", [])
                if t.get("ctx", {}).get("acct") == "practice"]
    # today's practice trades come from the small file saved after every practice trade,
    # because the big lessons file only saves every 20 practice trades
    if practice_today and practice_today.get("date"):
        day = practice_today["date"]
        practice = [p for p in practice if p[0] != day] + [(day, c.get("R", 0)) for c in practice_today.get("closed", [])]
    # what the older trades would have looked like with the exit cost too
    old = [t for t in lessons.get("trades", []) if not t.get("exit_cost")][-3000:]
    cc = None
    if old:
        slip = 0.02
        adj = [t.get("R", 0) - slip / max(float(t.get("ctx", {}).get("stop_pct") or 0.5), 0.05) for t in old]
        cc = {"n": len(old), "as_recorded": round(sum(t.get("R", 0) for t in old) / len(old), 3),
              "with_exit_cost": round(sum(adj) / len(adj), 3)}
    # practice trades since the wider stop began, split by stop size
    wide = {}
    rows = [(t.get("entry_date", "")[:10], t) for t in lessons.get("trades", []) if t.get("ctx", {}).get("acct") == "practice"]
    rows = [(d, t.get("R", 0), t.get("ctx", {}).get("stop_pct")) for d, t in rows]
    if practice_today and practice_today.get("date"):
        rows = [r for r in rows if r[0] != practice_today["date"]] + [
            (practice_today["date"], c.get("R", 0), c.get("stop_pct")) for c in practice_today.get("closed", [])]
    for d, r, sp in rows:
        if d < WIDE_FROM or sp is None:
            continue
        g = wide.setdefault("over 0.5%" if float(sp) > 0.5 else "0.5% or less", [0, 0, 0.0])
        g[0] += 1; g[1] += r > 0; g[2] += r
    return {"main": _days(main)[-days:], "practice": _days(practice)[-days:], "cost_check": cc, "wide": wide}


def text(sc: dict) -> str:
    lines = ["DAILY SCORECARD (win rate, and average result per trade in R; the 5-day trend should rise)",
             f"  From {COSTS_FROM} trades also pay the exit cost, so results are a little lower than before "
             "that date (about 0.04R a trade) - not a real drop. Days before it are marked *."]
    for key, label in (("main", "Main $100,000 account"), ("practice", "Practice account (every setup, live prices)")):
        rows = sc.get(key, [])
        lines.append(f"  {label}:")
        if not rows:
            lines.append("    no trades yet")
        for d in rows:
            mark = "*" if d["day"] < COSTS_FROM else " "
            lines.append(f"   {mark}{d['day']}: {d['trades']:>4} trades  won {d['win_rate']:>3}%  avg {d['avg_R']:+.2f}R"
                         f"   | 5-day: won {d['win_rate_5d']}%, avg {d['avg_R_5d']:+.2f}R")
    w = sc.get("wide")
    lines.append(f"  Practice wider-stop trial (since {WIDE_FROM}: stops up to 0.75%, target 1.5%):")
    if not w:
        lines.append("    no trades yet")
    for k in ("0.5% or less", "over 0.5%"):
        if k in w:
            n, won, tot = w[k]
            lines.append(f"    stop {k:12}: {n:>4} trades  won {won / n * 100:>3.0f}%  avg {tot / n:+.2f}R")
    cc = sc.get("cost_check")
    if cc:
        lines.append(f"  Older trades without the exit cost ({cc['n']}): avg {cc['as_recorded']:+.3f}R as recorded, "
                     f"{cc['with_exit_cost']:+.3f}R with the exit cost added (left as recorded in the files).")
    return "\n".join(lines)
