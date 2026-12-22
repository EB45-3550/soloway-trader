"""
Agreement yardstick: did trades do better when two or more strategies pointed the same way on
the same stock at about the same time?

For every past trade it knows (lessons.json) whose day still has 5-minute data, it re-runs all
strategies (the Soloway setups and the strategy book) on the entry bar and the two bars either
side (about 10 minutes), and sorts the trade into:
  alone          - no other strategy pointed the same way
  same family    - only related strategies agreed (similar signals often fire together,
                   so this counts as weak agreement)
  other family   - at least one unrelated strategy agreed (real agreement)
  conflict       - a strategy pointed the other way
Results are shown for the older and newer halves of the days separately (nothing is tuned, but
an effect only counts if it holds in both), with the chance that luck alone explains the gap.
Several ideas are being tested at once, so a gap needs a luck chance below 1% to count.
Measuring only; changes nothing in the trading. Run: python3 agreement.py
Writes agreement.txt (uploaded as reports/agreement.txt).
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime

import soloway_trader as st
import strategies as sb

HERE = st.HERE

FAMILY = {
    # breakouts
    "opening-range breakout": "breakout", "Bollinger squeeze breakout": "breakout",
    "channel breakout (Turtle)": "breakout", "inside-bar breakout": "breakout",
    "flag breakout": "breakout", "triangle breakout": "breakout",
    "overnight range breakout (gold)": "breakout", "Squeeze Momentum (LazyBear)": "breakout",
    # buy the dip / sell the rip
    "RSI-2 dip buy": "reversion", "gap fade": "reversion", "Williams VIX Fix bottom": "reversion",
    "Bollinger + RSI (ChartArt)": "reversion", "WaveTrend (LazyBear)": "reversion",
    "range-fade": "reversion", "overnight false break (gold)": "reversion",
    # follow the trend
    "trend pullback (Holy Grail)": "trend", "MACD trend cross": "trend", "SuperTrend flip": "trend",
    "VWAP reclaim": "trend", "break-and-back": "trend",
    # chart-pattern turns
    "double top/bottom break": "pattern", "head and shoulders break": "pattern",
    "double-top": "pattern", "double-bottom": "pattern",
}
LUCK_LIMIT = 0.01


def _fam(name):
    return FAMILY.get(name, name)


def _signals_near(df, k, ticker, cfg):
    out = []
    for i in range(max(60, k - 2), min(len(df), k + 3)):
        try:
            s = st.find_signal(df, i, ticker, cfg)
            if s:
                out.append(s)
        except Exception:
            pass
        out += sb.find_signals(df, i, ticker, cfg)
    return out


def _cmp(a, b):
    """Gap in average R between groups a and b, and the chance luck alone explains it."""
    if len(a) < 10 or len(b) < 10:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    se = math.sqrt(va / len(a) + vb / len(b))
    z = (ma - mb) / se if se else 0
    return ma - mb, math.erfc(abs(z) / math.sqrt(2))       # two-sided


def _stats(rs):
    if not rs:
        return "none"
    return f"{len(rs):>5} trades, won {sum(r > 0 for r in rs) / len(rs) * 100:3.0f}%, avg {sum(rs) / len(rs):+.3f}R"


def run(cfg=None, demo=False, out="agreement.txt") -> str:
    import history
    cfg = cfg or st.load_config()
    ic = {**cfg["intraday"]}
    trades = json.loads((HERE / "lessons.json").read_text()).get("trades", [])
    by_t = defaultdict(list)
    for t in trades:
        by_t[t["ticker"]].append(t)
    try:
        import watchdog
    except Exception:
        watchdog = None
    rows = []                                   # (day, group, R)
    for ticker, ts in by_t.items():
        if watchdog:
            watchdog.beat("agreement test")
        df = history.bars(ticker, cfg, demo, 59)
        if df is None or len(df) < 100:
            continue
        df = st.add_indicators(df)
        stamp = list(df.index.strftime("%Y-%m-%d %H:%M"))
        where = {s: i for i, s in enumerate(stamp)}
        for t in ts:
            k = where.get(t["entry_date"][:16])
            if k is None:
                continue
            lo = max(0, k - 800)                      # about 10 days before is plenty, and fast
            others = [s for s in _signals_near(df.iloc[lo:k + 3], k - lo, ticker, ic) if s.setup != t["setup"]]
            same = [s for s in others if s.side == t["side"]]
            if any(s.side != t["side"] for s in others):
                g = "conflict"
            elif any(_fam(s.setup) != _fam(t["setup"]) for s in same):
                g = "other family"
            elif same:
                g = "same family"
            else:
                g = "alone"
            rows.append((t["entry_date"][:10], g, float(t.get("R", 0))))
    lines = [f"AGREEMENT YARDSTICK ({datetime.now():%Y-%m-%d %H:%M})",
             "Did trades do better when other strategies pointed the same way within about 10 minutes?",
             f"A gap counts only if luck alone explains it less than {LUCK_LIMIT:.0%} of the time AND it holds in both halves."]
    if len(rows) < 100:
        lines.append(f"Too few trades with price data ({len(rows)}).")
    else:
        days = sorted({r[0] for r in rows})
        cut = days[len(days) // 2]
        verdict = {}
        for label, part in (("OLDER days", [r for r in rows if r[0] < cut]),
                            (f"NEWER days (from {cut})", [r for r in rows if r[0] >= cut]),
                            ("ALL", rows)):
            lines.append("")
            lines.append(label + ":")
            g = defaultdict(list)
            for _, grp, r in part:
                g[grp].append(r)
            for grp in ("alone", "same family", "other family", "conflict"):
                c = _cmp(g[grp], g["alone"]) if grp != "alone" else None
                extra = f"   vs alone: {c[0]:+.3f}R, luck chance {c[1]:.3f}" if c else ""
                lines.append(f"  {grp:13} {_stats(g[grp])}{extra}")
                if c and label != "ALL":
                    verdict.setdefault(grp, []).append((c[0], c[1]))
        lines.append("")
        lines.append("VERDICT:")
        for grp in ("same family", "other family", "conflict"):
            v = verdict.get(grp, [])
            if len(v) == 2 and all(p < LUCK_LIMIT for _, p in v) and (v[0][0] > 0) == (v[1][0] > 0):
                lines.append(f"  {grp}: {'BETTER' if v[0][0] > 0 else 'WORSE'} than trading alone, in both halves")
            else:
                lines.append(f"  {grp}: no reliable difference from trading alone")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    import sys
    print(run(demo="--demo" in sys.argv))
