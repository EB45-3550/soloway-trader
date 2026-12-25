"""
Noise-band breakout at different trading costs, next to buy-and-hold (measuring only; nothing here
trades or changes either account).

The 10-year test of the noise-band idea (ideas.py, Zarattini, Aziz & Barbon 2024) charges 0.03% each
way (0.01% + the trader's 0.02% slippage) and loses a little. A review (2026-12-25) noted that 0.03%
looks high for SPY and QQQ, two of the most traded funds in the world (their spread is about one
cent on a $400-$600 price, roughly 0.002%, and many brokers charge no commission), so the result
could flip at a realistic cost. This test reruns it, with the study's exits, at 0%, 0.01%, 0.02% and
0.03% each way, and shows buying and holding the same fund over the same days.

Realistic cost for SPY/QQQ with small orders at a US broker: about 0.005%-0.01% each way (half the
one-cent spread plus a little slippage; the study itself used $0.0035 a share commission plus
$0.001 slippage, about 0.001%). 0.01% is the realistic-but-careful line; 0.03% is pessimistic.
Long price history (Massive) is used only for this test, never for learning.

PREDICTION, written before the first run: QQQ is slightly positive at 0% and 0.01% (about +0.03% a
trade at 0.01%), SPY about flat; neither beats buy-and-hold per year, because the strategy is in the
market only part of the day and gives up the overnight moves.
"""
from __future__ import annotations

import math
from datetime import datetime

import soloway_trader as st
from ideas import noise_band, _luck

HERE = st.HERE
COSTS = (0.0, 0.01, 0.02, 0.03)
PREDICTION = ("Prediction written before the first run: QQQ slightly positive at 0% and 0.01% (about +0.03% a trade at "
              "0.01%), SPY about flat; neither beats buy-and-hold per year.")


def run(cfg=None, out="noise_costs.txt", load=None) -> str:
    import history
    cfg = cfg or st.load_config()
    load = load or history.load
    try:
        watch = __import__("watchdog")
    except Exception:
        watch = None
    lines = [f"NOISE BAND AT DIFFERENT COSTS ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             "Study's exits, 5-minute bars, checks every half hour; cost is % of the price each way. "
             "Realistic for SPY/QQQ: about 0.005-0.01%; 0.03% is pessimistic.", PREDICTION, ""]
    for t in ("QQQ", "SPY"):
        df = load(t)
        if df is None or not len(df):
            lines.append(f"{t}: no long history stored yet")
            continue
        rth = df[(df.index.strftime("%H:%M") >= "09:30") & (df.index.strftime("%H:%M") < "16:00")]
        days = sorted(set(rth.index.date))
        years = max(len(days) / 252, 0.1)
        first, last = float(rth["Open"].iat[0]), float(rth["Close"].iat[-1])
        bh = ((last / first) ** (1 / years) - 1) * 100
        lines.append(f"{t}: {len(days)} days ({days[0]} to {days[-1]}). Buy-and-hold: {bh:+.1f}% a year.")
        for c in COSTS:
            if watch:
                watch.beat(f"noise band costs {t}")
            tr, dr = noise_band(df, cfg, (0, 30), False, cost=c)
            if not tr:
                lines.append(f"   cost {c:.2f}%: no trades")
                continue
            ks = sorted(dr)
            h = len(ks) // 2
            older = [dr[k] for k in ks[:h]]
            newer = [dr[k] for k in ks[h:]]
            per_year = sum(dr.values()) / years
            yrs = {}
            for k, v in dr.items():
                yrs[k.year] = yrs.get(k.year, 0.0) + v
            good = sum(1 for v in yrs.values() if v > 0)
            lines.append(f"   cost {c:.2f}% each way: {len(tr)} trades, avg {sum(tr) / len(tr):+.3f}% a trade, "
                         f"about {per_year:+.1f}% a year (simple sum) vs buy-and-hold {bh:+.1f}%; "
                         f"older half {sum(older) / max(len(older), 1):+.4f}%/day, newer {sum(newer) / max(len(newer), 1):+.4f}%/day; "
                         f"good years {good}/{len(yrs)}; luck {_luck(list(dr.values())):.3f}")
        lines.append("")
    lines.append("A result counts only with luck below 1% on daily results, positive in both halves and most years, "
                 "at a realistic cost - and it should also be compared with simply holding the fund.")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
