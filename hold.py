"""
QQQ buy-and-hold pretend account (Erik, 2026-12-27: "Let's make 19% a year with QQQ").

Separate from the main and practice accounts, which keep trading as before. At the first market
open after this was added it buys QQQ with $100,000 of pretend money (the main account's balance)
at the first live price, then simply holds it: no stop, no selling at the end of the day, no
trading. Its value is shown in REPORT.txt next to the other accounts. Never sent to a broker.

The evening test (run) also works out QQQ's return in each calendar year and its worst drop from
a high, from the long stored price history (measuring only).
"""
from __future__ import annotations

import json
from datetime import datetime

import soloway_trader as st

HERE = st.HERE
FILE = HERE / "qqq_hold.json"
TICKER = "QQQ"
START_CASH = 100000.0


def state() -> dict:
    try:
        return json.loads(FILE.read_text())
    except Exception:
        return {}


BUY_COST = 0.0002          # 0.02% slippage on the buy, like the trader's own trades


def on_price(px: float, when: datetime, main_value: float | None = None) -> None:
    """Called every live cycle with QQQ's latest price and the main account's value: buys once,
    then tracks both sides of the competition (value each day, peaks and worst drops)."""
    if not px or px <= 0:
        return
    s = state()
    if not s.get("shares"):
        s = {"ticker": TICKER, "bought_at": round(px, 2), "bought_on": f"{when:%Y-%m-%d %H:%M}",
             "shares": round(START_CASH / (px * (1 + BUY_COST)), 4), "start": START_CASH,
             "main_start": round(main_value, 2) if main_value else None, "daily": {}, "peak": {}, "worst": {}}
    s["last"] = round(px, 2)
    s["last_time"] = f"{when:%Y-%m-%d %H:%M}"
    vals = {"qqq": s["shares"] * px}
    if main_value and s.get("main_start"):
        vals["main"] = main_value
    for k, v in vals.items():
        start = s["start"] if k == "qqq" else s["main_start"]
        pct = (v / start - 1) * 100
        s.setdefault("peak", {})[k] = max(s.get("peak", {}).get(k, pct), pct)
        dd = pct - s["peak"][k]
        s.setdefault("worst", {})[k] = min(s.get("worst", {}).get(k, 0.0), round(dd, 3))
        s.setdefault("daily", {}).setdefault(f"{when:%Y-%m-%d}", {})[k] = round(pct, 4)
    if main_value:
        s["main_last"] = round(main_value, 2)
    FILE.write_text(json.dumps(s))


def line() -> str:
    s = state()
    if not s.get("shares"):
        return "QQQ BUY-AND-HOLD (pretend $100,000): buys QQQ at the next market open, then holds it."
    value = s["shares"] * s["last"]
    return (f"QQQ BUY-AND-HOLD (pretend money, no trading): bought {s['shares']:.2f} shares at ${s['bought_at']:.2f} "
            f"on {s['bought_on']}; now ${s['last']:.2f} -> ${value:,.2f} ({(value / s['start'] - 1) * 100:+.2f}%)")


def scoreboard(practice: str | None = None) -> str:
    """Competition (Erik, 2026-12-27): QQQ buy-and-hold vs the main day-trading account."""
    s = state()
    out = ["COMPETITION: QQQ BUY-AND-HOLD vs MAIN DAY-TRADING ACCOUNT (pretend money, costs on both sides)"]
    if not s.get("shares") or not s.get("main_start"):
        out.append("  Starts at the next market open: QQQ buys $100,000; the main account keeps trading as usual.")
        if practice:
            out.append(f"  (not in the contest) {practice}")
        return "\n".join(out)
    q = (s["shares"] * s["last"] / s["start"] - 1) * 100
    m = (s.get("main_last", s["main_start"]) / s["main_start"] - 1) * 100
    days = sorted(s.get("daily", {}))
    wq = wm = 0
    prev = {"qqq": 0.0, "main": 0.0}
    for d in days:
        v = s["daily"][d]
        if "qqq" in v and "main" in v:
            gq, gm = v["qqq"] - prev["qqq"], v["main"] - prev["main"]
            wq += gq > gm
            wm += gm > gq
            prev = {"qqq": v["qqq"], "main": v["main"]}
    lead = "QQQ" if q > m else "Main account" if m > q else "Nobody"
    out.append(f"  Since {s['bought_on']} ({len(days)} trading day{'s' if len(days) != 1 else ''}):")
    out.append(f"    QQQ hold     : {q:+.2f}%  (${s['shares'] * s['last']:,.2f})   worst drop so far {s.get('worst', {}).get('qqq', 0):.2f}%")
    out.append(f"    Main account : {m:+.2f}%  (${s.get('main_last', s['main_start']):,.2f})   worst drop so far {s.get('worst', {}).get('main', 0):.2f}%")
    out.append(f"    Leader: {lead}" + (f" by {abs(q - m):.2f} points" if lead != "Nobody" else "")
               + f".  Days won: QQQ {wq}, main {wm}.")
    if practice:
        out.append(f"    (not in the contest) {practice}")
    return "\n".join(out)


def run(cfg=None, out="hold.txt", load=None) -> str:
    """QQQ's return each year and its worst drop, from the long stored price history."""
    import history
    load = load or history.load
    lines = [f"QQQ BUY-AND-HOLD HISTORY ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             "From the stored 5-minute prices (split-adjusted; dividends, about 0.5-0.7% a year, are not included).",
             line(), ""]
    df = load(TICKER)
    if df is None or not len(df):
        lines.append("No long history for QQQ stored yet.")
    else:
        rth = df[(df.index.strftime("%H:%M") >= "09:30") & (df.index.strftime("%H:%M") < "16:00")]
        daily = rth["Close"].groupby(rth.index.date).last()
        lows = rth["Low"].groupby(rth.index.date).min()
        years = len(daily) / 252
        cagr = ((daily.iloc[-1] / daily.iloc[0]) ** (1 / years) - 1) * 100
        lines.append(f"{daily.index[0]} to {daily.index[-1]}: ${daily.iloc[0]:.2f} -> ${daily.iloc[-1]:.2f}, "
                     f"about {cagr:+.1f}% a year")
        lines.append("Return by calendar year (first to last close in the data):")
        prev = None
        for y in sorted({d.year for d in daily.index}):
            ys = daily[[d.year == y for d in daily.index]]
            base = prev if prev is not None else ys.iloc[0]
            lines.append(f"  {y}: {(ys.iloc[-1] / base - 1) * 100:+6.1f}%" + ("  (part year)" if prev is None or y == daily.index[-1].year else ""))
            prev = ys.iloc[-1]
        # worst drop from a high (daily closes), and the intraday version
        peak, worst, wp, wt = daily.iloc[0], 0.0, None, None
        pk_date = daily.index[0]
        for d, c in daily.items():
            if c > peak:
                peak, pk_date = c, d
            dd = c / peak - 1
            if dd < worst:
                worst, wp, wt = dd, pk_date, d
        rec = next((d for d, c in daily.items() if wt and d > wt and c >= daily[wp]), None)
        lines.append("")
        lines.append(f"Worst drop from a high (closing prices): {worst * 100:.1f}%, from {wp} to {wt}; "
                     + (f"back to the old high on {rec}." if rec else "not back to the old high yet."))
        # each year's worst drop within the year
        lines.append("Worst drop within each year (closing prices):")
        for y in sorted({d.year for d in daily.index}):
            ys = daily[[d.year == y for d in daily.index]]
            dd = (ys / ys.cummax() - 1).min() * 100
            lines.append(f"  {y}: {dd:.1f}%")
        lines.append("")
        lines.append("Holding means riding out drops like these with no stop; a stop would sell near the bottom.")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
