"""
Daily scorecard: for each trading day, how many trades, what share won (win rate) and the
average result per trade in R (1R = the amount risked). Shown for the main $100,000 account
and for the practice account that trades every setup on live prices, with a 5-day trend.

Win rate alone can mislead (many tiny wins and a few big losses still lose money), so the
average R per trade is shown next to it; that is the number that has to rise over time.
"""
from __future__ import annotations

from collections import defaultdict


def _days(rows):
    by = defaultdict(list)
    for day, r in rows:
        by[day].append(r)
    out = []
    for day in sorted(by):
        rs = by[day]
        out.append({"day": day, "trades": len(rs), "win_rate": round(sum(r > 0 for r in rs) / len(rs) * 100),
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
    return {"main": _days(main)[-days:], "practice": _days(practice)[-days:]}


def text(sc: dict) -> str:
    lines = ["DAILY SCORECARD (win rate, and average result per trade in R; the 5-day trend should rise)"]
    for key, label in (("main", "Main $100,000 account"), ("practice", "Practice account (every setup, live prices)")):
        rows = sc.get(key, [])
        lines.append(f"  {label}:")
        if not rows:
            lines.append("    no trades yet")
        for d in rows:
            lines.append(f"    {d['day']}: {d['trades']:>4} trades  won {d['win_rate']:>3}%  avg {d['avg_R']:+.2f}R"
                         f"   | 5-day: won {d['win_rate_5d']}%, avg {d['avg_R_5d']:+.2f}R")
    return "\n".join(lines)
