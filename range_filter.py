"""
Daily-range target filter (measuring only; nothing here trades or changes either account).

Idea from a video Erik shared on 2026-12-23: don't take a trade whose profit target asks the stock
to move further than it normally moves in a day. Our own exact rule (the video gave no numbers):
  average daily range = mean of (high - low) over the last 14 FINISHED days before the trade;
  a buy is "skipped" if its target is above yesterday's close + that range,
  a short is "skipped" if its target is below yesterday's close - that range.
The target is the trader's quick target as it was when the trade was taken: the smaller of the
target % (1%, or 1.5% for the practice account's wider-stop trial) and 2x the risk.

It looks back at the trades the program has already made (main, practice and study trades in
lessons.json, all with their real costs) and compares the would-be-skipped trades with the kept
ones, overall and in the older and newer halves (split by date). The filter would only be worth
recommending if the skipped trades did clearly worse in BOTH halves, with a luck chance below 1%.

PREDICTION, written before the first run: few trades are skipped (under 15%), because a 1% target
is usually well inside a stock's normal daily range; those that are skipped come late in big-move
days and do slightly worse, but not clearly (difference under 0.1R, luck chance above 1%, not in
both halves).
"""
from __future__ import annotations

import json
import math
from datetime import datetime

import soloway_trader as st

HERE = st.HERE
PREDICTION = ("Prediction written before the first run: under 15% of trades skipped; skipped trades slightly "
              "worse but not clearly (under 0.1R, luck chance above 1%, not in both halves).")


def _target(t: dict) -> float | None:
    entry = float(t.get("entry") or 0)
    sp = float((t.get("ctx") or {}).get("stop_pct") or 0)
    if not entry or not sp:
        return None
    acct = (t.get("ctx") or {}).get("acct")
    tp = 1.5 if (acct == "practice" and t.get("entry_date", "") >= "2026-12-23 11:30") else 1.0
    move = entry * min(tp, 2 * sp) / 100
    return entry + move if t.get("side") == "long" else entry - move


def _welch(a, b):
    """Chance that a's average is below b's by luck alone (one-sided, normal approximation)."""
    if len(a) < 2 or len(b) < 2:
        return 1.0
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    se = math.sqrt(va / len(a) + vb / len(b))
    if not se:
        return 1.0
    return 0.5 * math.erfc((mb - ma) / se / math.sqrt(2))


def run(cfg=None, demo=False, out="range_filter.txt", trades=None, daily=None) -> str:
    cfg = cfg or st.load_config()
    if trades is None:
        try:
            trades = json.loads((HERE / "lessons.json").read_text()).get("trades", [])
        except Exception:
            trades = []
    trades = [t for t in trades if t.get("entry_date") and t.get("side") in ("long", "short")]
    if daily is None:
        from autopilot import get_daily_many
        daily = get_daily_many(sorted({t["ticker"] for t in trades}), cfg, demo)
    rows = []                                    # (date, skipped?, R, acct)
    for t in trades:
        d = daily.get(t["ticker"])
        tgt = _target(t)
        if d is None or tgt is None:
            continue
        day = t["entry_date"][:10]
        past = d[d.index.strftime("%Y-%m-%d") < day]
        if len(past) < 14:
            continue
        rng = float((past["High"] - past["Low"]).tail(14).mean())
        yc = float(past["Close"].iat[-1])
        skip = tgt > yc + rng if t["side"] == "long" else tgt < yc - rng
        rows.append((t["entry_date"], skip, float(t.get("R", 0)), (t.get("ctx") or {}).get("acct") or "study"))
    rows.sort()
    lines = [f"DAILY-RANGE TARGET FILTER ({datetime.now():%Y-%m-%d %H:%M})  - measuring only, from a video Erik shared",
             "Skip a buy whose target is above yesterday's close + the 14-day average daily range (shorts: below "
             "yesterday's close - that range). Uses the trades already made, with their real costs.",
             PREDICTION, ""]
    if not rows:
        lines.append("No trades with daily prices to check yet.")
    else:
        def part(name, rs):
            sk = [r for _, s, r, _ in rs if s]
            kp = [r for _, s, r, _ in rs if not s]
            p = _welch(sk, kp)
            f = lambda xs: (f"{len(xs):>5} trades  won {sum(x > 0 for x in xs) / len(xs) * 100:>3.0f}%  avg {sum(xs) / len(xs):+.3f}R"
                            if xs else "    0 trades")
            lines.append(f"{name}: skipped {f(sk)} | kept {f(kp)} | luck chance skipped is worse: {p:.3f}")
            return sk, kp, p
        sk, kp, p_all = part("ALL       ", rows)
        h = len(rows) // 2
        o = part(f"OLDER half (to {rows[h - 1][0][:10]})", rows[:h])
        n = part(f"NEWER half (from {rows[h][0][:10]})", rows[h:])
        for acct in ("main", "practice", "study"):
            sub = [r for r in rows if r[3] == acct]
            if sub:
                part(f"  {acct:8}", sub)
        share = len(sk) / len(rows) * 100
        worse_both = all(x[0] and x[1] and sum(x[0]) / len(x[0]) < sum(x[1]) / len(x[1]) for x in (o, n))
        good = worse_both and p_all < 0.01 and o[2] < 0.05 and n[2] < 0.05
        lines.append("")
        lines.append(f"{share:.0f}% of trades would have been skipped.")
        lines.append("Verdict: " + ("skipped trades did clearly worse in both halves - worth recommending to Erik"
                                     if good else "no clear proof the filter helps - not recommended"))
        diff = (sum(sk) / len(sk) - sum(kp) / len(kp)) if sk and kp else 0
        held = share < 15 and abs(diff) < 0.1 and not good
        lines.append(f"Prediction {'held' if held else 'did not hold'} (skipped minus kept: {diff:+.3f}R).")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
