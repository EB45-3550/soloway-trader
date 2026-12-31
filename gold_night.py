"""
Gold overnight pretend account (Erik, 2026-12-31: "you can add overnight part to gold"; he chose its own
pretend account, like the QQQ one). Nothing here touches the main or practice accounts, which still
close everything by 15:50. Never sent to a broker. Only this account and the QQQ hold account may hold
anything overnight, both by Erik's choice.

The idea (source): Blose, Gondhalekar & Kort, "Overnight versus day returns in gold and gold related
assets", Journal of Economics and Finance 42(3), 2018, pp. 526-549: for COMEX gold futures, the London
fix and gold funds, the return from the close to the next open is positive and the return from the open
to the close is negative, in up and down gold markets, and they report it stays economically important
after transaction costs.

Live rule: with $100,000 of pretend money (all of it, compounding), buy GLD (the gold fund) at the
price 5 minutes before the close (the close of the 15:50 bar; the 12:50 bar on a 1 pm early close),
and sell it at the next trading day's opening price (the open of the 09:30 bar). If the program was
not running in time to sell by 09:45, it sells at the latest price instead and marks the sale "late".
No stop (a stop cannot protect against a jump at the open). 0.02% cost on every buy and every sale.

Evening test (run): the same rule on the stored 10-year GLD 5-minute history, at 0%, 0.01% and 0.02%
costs each way, against the day side (open to 5 minutes before the close) and against simply holding
GLD; by year, older and newer halves, luck chance. Measuring only; derived percentages only.

PREDICTION (written 2026-12-31, before the first run): with no costs the overnight side makes money,
clearly more than the day side (which is about flat or negative), in most years, luck below 1%. But a
round trip every night costs about 0.04% at 0.02% each way, about 10% a year, so at 0.02% the
overnight side makes only about +2% to +8% a year and earns LESS than just holding GLD
(about +12% to +18% a year over these years). At 0.01% each way it is closer but still behind holding.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta

import soloway_trader as st

HERE = st.HERE
FILE = HERE / "gold_night.json"
TICKER = "GLD"
START_CASH = 100000.0
COST = 0.0002                  # 0.02% on every buy and every sale, like the trader's own trades
SELL_BY = "09:45"              # later than this the opening price is gone: sell at the latest price


def state() -> dict:
    try:
        return json.loads(FILE.read_text())
    except Exception:
        return {}


def _save(s: dict) -> None:
    FILE.write_text(json.dumps(s))


def _close_bar(close_time: str) -> str:
    """Start time of the bar whose close is 5 minutes before the market close (15:50 normally)."""
    h, m = map(int, close_time.split(":"))
    t = datetime(2000, 1, 1, h, m) - timedelta(minutes=10)
    return f"{t:%H:%M}"


def on_bars(df, now: datetime, close_time: str = "16:00") -> str | None:
    """Called each live cycle with GLD's completed 5-minute bars (New York time). Sells at the open,
    buys 5 minutes before the close. Returns a short log message when it bought or sold."""
    if df is None or not len(df):
        return None
    s = state()
    if not s:
        s = {"start": START_CASH, "cash": START_CASH, "shares": 0.0, "nights": [], "started": f"{now:%Y-%m-%d}"}
    today = f"{now:%Y-%m-%d}"
    hm = now.strftime("%H:%M")
    msg = None
    day = df[df.index.strftime("%Y-%m-%d") == today]
    s["last"] = round(float(df["Close"].iat[-1]), 4)
    s["last_time"] = f"{df.index[-1]:%Y-%m-%d %H:%M}"
    # 1) sell at the open of a later day
    if s.get("shares") and s.get("buy_date", today) < today and len(day):
        first = day.iloc[0]
        if day.index[0].strftime("%H:%M") == "09:30" and hm <= SELL_BY:
            px, how = float(first["Open"]), "open"
        else:
            px, how = float(df["Close"].iat[-1]), "late"
        cash = s["shares"] * px * (1 - COST)
        ret = (cash / s["cost_basis"] - 1) * 100
        s["nights"].append({"buy": s["buy_date"], "buy_px": s["buy_px"], "sell": today, "sell_px": round(px, 4),
                            "pct": round(ret, 4), "how": how})
        s.update(cash=cash, shares=0.0)
        msg = f"Gold overnight account: sold GLD at ${px:.2f} ({how}), night {ret:+.2f}%"
    # 2) buy 5 minutes before the close (only once per day, never while still holding)
    cb = _close_bar(close_time)
    if not s.get("shares") and s.get("bought_on") != today and hm < close_time:
        bar = day[day.index.strftime("%H:%M") == cb]
        if len(bar) and day.index[-1].strftime("%H:%M") == cb:
            px = float(bar["Close"].iat[-1])
            s["shares"] = s["cash"] * (1 - COST) / px
            s.update(cost_basis=s["cash"], cash=0.0, buy_px=round(px, 4), buy_date=today, bought_on=today)
            s.setdefault("first_px", round(px, 4))           # "GLD itself since then" starts at the first buy
            msg = (msg + "; " if msg else "") + f"Gold overnight account: bought GLD at ${px:.2f} to hold overnight"
        elif hm >= cb and s.get("missed") != today:                # last cycle before the close, no 15:50 bar
            close_dt = datetime.strptime(f"{today} {close_time}", "%Y-%m-%d %H:%M")
            if now.replace(tzinfo=None) >= close_dt - timedelta(minutes=5):
                s["missed"] = today
                msg = (msg + "; " if msg else "") + f"Gold overnight account: no buy today (the {cb} GLD bar was missing)"
    _save(s)
    return msg


def value(s: dict | None = None) -> float:
    s = s if s is not None else state()
    if not s:
        return START_CASH
    if s.get("shares"):                          # while holding: worth the shares less the sale cost
        return s["shares"] * s.get("last", s.get("buy_px", 0)) * (1 - COST)
    return s.get("cash", START_CASH)


def line() -> str:
    s = state()
    if not s or (not s.get("nights") and not s.get("shares")):
        return ("GOLD OVERNIGHT (pretend $100,000, Erik 2026-12-31): buys GLD 5 minutes before the close, "
                "sells at the next open. Starts at the next close.")
    v = value(s)
    n = s.get("nights", [])
    won = sum(1 for x in n if x["pct"] > 0)
    gld = (s["last"] / s["first_px"] - 1) * 100 if s.get("first_px") else 0.0
    hold_now = f"holding GLD tonight (bought ${s['buy_px']:.2f})" if s.get("shares") else "in cash during the day"
    return (f"GOLD OVERNIGHT (pretend money, Erik 2026-12-31): ${v:,.2f} ({(v / s['start'] - 1) * 100:+.2f}%) "
            f"since {s.get('started')}; {len(n)} nights, {won} up"
            + (f", average {sum(x['pct'] for x in n) / len(n):+.3f}% a night" if n else "")
            + f"; {hold_now}. GLD itself since then: {gld:+.2f}%.")


# ----------------------------------------------------------------------------- evening test

def _p_above_zero(xs: list[float]) -> float:
    """One-sided chance that luck alone gives an average this far above 0 (normal approximation)."""
    n = len(xs)
    if n < 10:
        return 1.0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    if sd == 0:
        return 0.0 if m > 0 else 1.0
    return 0.5 * math.erfc(m / (sd / math.sqrt(n)) / math.sqrt(2))


def nights_and_days(df) -> list[tuple]:
    """(date, night %, day %) from 5-minute bars: night = close of the bar 5 minutes before the close
    -> open of the next session's 09:30 bar; day = 09:30 open -> close of the bar 5 minutes before
    the close. Sessions after a data hole of more than 5 calendar days are skipped."""
    rows = []
    days = list(df.groupby(df.index.date))
    prev = None
    for d, g in days:
        if len(g) < 20 or g.index[0].strftime("%H:%M") != "09:30":
            prev = None
            continue
        # the session's last bar starts 5 minutes before the close (15:55, or 12:55 on an early close);
        # the price 5 minutes before the close is the close of the bar before it (15:50 / 12:50), as live
        hm = list(g.index.strftime("%H:%M"))
        if hm[-1] not in ("15:55", "12:55"):
            prev = None
            continue
        want = _close_bar("16:00" if hm[-1] == "15:55" else "13:00")      # 15:50 or 12:50
        if want not in hm:
            prev = None
            continue
        last_px = float(g["Close"].iat[hm.index(want)])
        open_px = float(g["Open"].iat[0])
        night = (open_px / prev[1] - 1) * 100 if prev and (d - prev[0]).days <= 5 else None
        rows.append((d, night, (last_px / open_px - 1) * 100))
        prev = (d, last_px)
    return rows


def _summ(name: str, rets: list[tuple], cost: float, unit: str = "trades") -> list[str]:
    """rets: (date, % before costs). cost in % each way."""
    xs = [(d, (1 + r / 100) * (1 - cost / 100) ** 2 * 100 - 100) for d, r in rets]
    if not xs:
        return [f"  {name}: no data"]
    vals = [x for _, x in xs]
    eq, peak, worst = 1.0, 1.0, 0.0
    for v in vals:
        eq *= 1 + v / 100
        peak = max(peak, eq)
        worst = min(worst, eq / peak - 1)
    yrs = len(vals) / 252
    cagr = (eq ** (1 / yrs) - 1) * 100 if yrs > 0 and eq > 0 else float("nan")
    half = len(xs) // 2
    o, nw = vals[:half], vals[half:]
    by = {}
    for d, v in xs:
        by.setdefault(d.year, []).append(v)
    good = sum(1 for y, v in by.items() if math.prod(1 + a / 100 for a in v) > 1)
    out = [f"  {name}, cost {cost:.2f}% each way: {len(vals)} {unit}, {sum(v > 0 for v in vals) / len(vals) * 100:.0f}% up, "
           f"avg {sum(vals) / len(vals):+.4f}% each, about {cagr:+.1f}% a year (compounded), worst drop {worst * 100:.0f}%; "
           f"older half {sum(o) / max(len(o), 1):+.4f}%, newer half {sum(nw) / max(len(nw), 1):+.4f}%; "
           f"good years {good}/{len(by)}; luck {_p_above_zero(vals):.3f}"]
    out.append("      by year: " + ", ".join(f"{y}: {(math.prod(1 + a / 100 for a in v) - 1) * 100:+.1f}%"
                                         for y, v in sorted(by.items())))
    return out


def run(cfg=None, out="gold_night.txt", load=None) -> str:
    import history
    load = load or history.load
    lines = [f"GOLD OVERNIGHT TEST ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             "Buy GLD 5 minutes before the close, sell at the next open (Blose, Gondhalekar & Kort 2018), vs the day side "
             "(open to 5 minutes before the close) and vs holding GLD. Stored 5-minute prices; derived percentages only.",
             "PREDICTION (before the first run): no costs - overnight makes money, clearly more than the day side, most years, "
             "luck below 1%; at 0.02% each way only about +2% to +8% a year, LESS than holding GLD (about +12% to +18% a year); "
             "at 0.01% closer but still behind holding.",
             line(), ""]
    df = load(TICKER)
    if df is None or not len(df):
        lines.append("No long history for GLD stored yet.")
    else:
        rows = nights_and_days(df)
        nights = [(d, n) for d, n, _ in rows if n is not None]
        dayside = [(d, x) for d, _, x in rows]
        both = [(d, (1 + n / 100) * (1 + x / 100) * 100 - 100) for d, n, x in rows if n is not None]
        lines.append(f"GLD: {len(rows)} trading days, {rows[0][0]} to {rows[-1][0]}.")
        lines.append("HOLD GLD (bought once, never sold; no trading costs):")
        lines += [x.replace(", cost 0.00% each way", "") for x in _summ("hold GLD (15:50 to 15:50)", both, 0.0, "days")]
        for c in (0.0, 0.01, 0.02):
            lines.append(f"COSTS {c:.2f}% EACH WAY:")
            lines += _summ("overnight (the new account)", nights, c)
            lines += _summ("day side", dayside, c)
        lines.append("")
        lines.append("A result counts only with luck below 1%, positive in both halves and most years, at a realistic cost, "
                     "and it must also beat simply holding GLD.")
        lines.append("(The pretend gold overnight account runs live whatever this test says - that was Erik's choice. "
                     "This test is for the record.)")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
