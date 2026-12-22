"""
Idea tests from Erik's videos (measuring only; nothing here trades):

1. Noise-band breakout on SPY and QQQ - Zarattini, Aziz & Barbon (2024), "Beat the Market: An
   Effective Intraday Momentum Strategy for S&P500 ETF (SPY)",
   https://www.alexandria.unisg.ch/entities/publication/71ef0a23-34e3-4b37-a8d7-d98285579662
   Each time of day has a normal move from the open (the average over the last 14 days). The band
   is that move above max(open, yesterday's close) and below min(open, yesterday's close).
   Checked every half hour: above the band -> long, below -> short. Study's exit: when price goes
   back through the band or VWAP (whichever is closer), checked every half hour, and everything
   closed at the end of the day. Tested twice: with the study's exits, and with Erik's rules
   (0.5% stop and stop for the day after a 1% loss).
   Run on 5-minute bars (about 59 days, checks at :00 and :30) and, as a rougher but longer
   check, on 1-hour bars (about 2 years, checks on the hour).

2. "Trend Join": after 10:00, buy a strong stock (up 2% or more on the day) that closed yesterday
   above its 200-day average, when it breaks above yesterday's high, its premarket high and the
   day's high so far. Usual rules: 0.5% stop, 1% target (2R), out by 15:50, once per stock a day.
   All S&P 500 stocks, about 59 days of 5-minute bars (with premarket where Yahoo has it).

Costs: 0.01% of the price each way plus the trader's slippage setting.
Several ideas are tested tonight, so a result needs a luck chance below 1% to count.
Run: python3 ideas.py   Writes ideas.txt (uploaded as reports/ideas.txt).
"""
from __future__ import annotations

import math
from datetime import datetime

import pandas as pd

import soloway_trader as st

HERE = st.HERE
LUCK_LIMIT = 0.01


def _cost_pct(cfg):
    return 0.01 + float(cfg.get("intraday", {}).get("slippage_pct", 0.02))      # % per side


def _luck(xs):
    if len(xs) < 5:
        return 1.0
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))
    if sd == 0:
        return 1.0
    z = m / (sd / math.sqrt(len(xs)))
    return 0.5 * math.erfc(z / math.sqrt(2))            # chance of an average this good by luck


def _summ(name, trades, day_rets):
    if not trades:
        return [f"  {name}: no trades"]
    n = len(trades)
    tot = sum(day_rets.values())
    days = len(day_rets)
    sharpe = 0
    if days > 2:
        m = tot / days
        sd = math.sqrt(sum((x - m) ** 2 for x in day_rets.values()) / (days - 1))
        sharpe = m / sd * math.sqrt(252) if sd else 0
    p = _luck(list(day_rets.values()))
    ok = "HOLDS UP (beats luck)" if p < LUCK_LIMIT and tot > 0 else "not proven"
    return [f"  {name}: {n} trades on {days} days, won {sum(t > 0 for t in trades) / n * 100:.0f}%, "
            f"avg {sum(trades) / n:+.3f}% a trade, total {tot:+.2f}% (about {tot / days * 252:+.0f}% a year), "
            f"Sharpe {sharpe:.2f}, luck chance {p:.3f} -> {ok}"]


# ----------------------------------------------------------------- 1. noise band
def _download(tickers, period, interval, prepost=False):
    import yfinance as yf
    d = yf.download(tickers, period=period, interval=interval, auto_adjust=True, progress=False,
                    prepost=prepost, group_by="ticker", threads=True, timeout=30)
    out = {}
    for t in tickers:
        try:
            x = d[t] if isinstance(d.columns, pd.MultiIndex) else d
            x = x[["Open", "High", "Low", "Close", "Volume"]].dropna()
            if x.index.tz is None:
                x.index = x.index.tz_localize("UTC")
            out[t] = x.tz_convert("America/New_York")
        except Exception:
            continue
    return out


def noise_band(df: pd.DataFrame, cfg, check_minutes=(0, 30), tight=False, lookback=14):
    """Returns (list of trade % results, {day: day % result})."""
    cost = _cost_pct(cfg)
    df = df[(df.index.strftime("%H:%M") >= "09:30") & (df.index.strftime("%H:%M") < "16:00")]
    days = [g for _, g in df.groupby(df.index.date)]
    moves = []                                    # per day: {time: |close/open - 1|}
    trades, day_rets = [], {}
    for n, g in enumerate(days):
        op = float(g["Open"].iat[0])
        hm = list(g.index.strftime("%H:%M"))
        move = {h: abs(float(c) / op - 1) for h, c in zip(hm, g["Close"])}
        if n >= lookback and n > 0:
            prev_close = float(days[n - 1]["Close"].iat[-1])
            hist = moves[-lookback:]
            up_ref, dn_ref = max(op, prev_close), min(op, prev_close)
            tp = (g["High"] + g["Low"] + g["Close"]) / 3
            vwap = (tp * g["Volume"]).cumsum() / g["Volume"].cumsum().replace(0, math.nan)
            pos, entry, day_ret, stopped = 0, 0.0, 0.0, False
            for i, h in enumerate(hm):
                px = float(g["Close"].iat[i])
                # tight version: 0.5% stop checked on every bar
                if tight and pos:
                    lo, hi = float(g["Low"].iat[i]), float(g["High"].iat[i])
                    stop = entry * (1 - 0.005 * pos)
                    if (pos > 0 and lo <= stop) or (pos < 0 and hi >= stop):
                        r = -0.5 - 2 * cost
                        trades.append(r); day_ret += r; pos = 0
                        if day_ret <= -1.0:
                            stopped = True
                        continue
                last = i == len(hm) - 1 or h >= "15:55"
                if not last and int(h[3:]) not in check_minutes:
                    continue
                sig = [m.get(h) for m in hist if m.get(h) is not None]
                if len(sig) < lookback // 2:
                    continue
                s = sum(sig) / len(sig)
                upper, lower = up_ref * (1 + s), dn_ref * (1 - s)
                vw = float(vwap.iat[i]) if not math.isnan(vwap.iat[i]) else px
                if pos > 0 and (px < max(upper, vw) or last):
                    r = (px / entry - 1) * 100 - 2 * cost; trades.append(r); day_ret += r; pos = 0
                elif pos < 0 and (px > min(lower, vw) or last):
                    r = (entry / px - 1) * 100 - 2 * cost; trades.append(r); day_ret += r; pos = 0
                if tight and day_ret <= -1.0:
                    stopped = True
                if pos == 0 and not last and not stopped:
                    if px > upper:
                        pos, entry = 1, px
                    elif px < lower:
                        pos, entry = -1, px
            day_rets[g.index[0].date()] = day_ret
        moves.append(move)
    return trades, day_rets


# ----------------------------------------------------------------- 3. QQQ opening-range breakout
def orb(df: pd.DataFrame, cfg, mode="long", tight=False):
    """First 30 minutes' high and low; a 5-minute close above the high buys (and, for "both", a
    close below the low sells short); stop at the other side of the range (tight: no more than
    0.5% away); out at the close. mode="10am": just buy at 10:00 and sell at the close."""
    cost = _cost_pct(cfg)
    df = df[(df.index.strftime("%H:%M") >= "09:30") & (df.index.strftime("%H:%M") < "16:00")]
    trades, day_rets = [], {}
    for day, g in df.groupby(df.index.date):
        hm = list(g.index.strftime("%H:%M"))
        first = g[[h < "10:00" for h in hm]]
        if len(first) < 5 or len(g) < 60:
            continue
        hi, lo = float(first["High"].max()), float(first["Low"].min())
        start = len(first)
        r = None
        if mode == "10am":
            entry = float(g["Close"].iat[start - 1])
            r = (float(g["Close"].iat[-1]) / entry - 1) * 100 - 2 * cost
        else:
            for i in range(start, len(g)):
                c = float(g["Close"].iat[i])
                side = 1 if c > hi else -1 if (mode == "both" and c < lo) else 0
                if not side:
                    continue
                entry = c
                stop = lo if side > 0 else hi
                if tight:
                    stop = max(stop, entry * 0.995) if side > 0 else min(stop, entry * 1.005)
                r = (float(g["Close"].iat[-1]) / entry - 1) * 100 * side
                for j in range(i + 1, len(g)):
                    if (side > 0 and float(g["Low"].iat[j]) <= stop) or (side < 0 and float(g["High"].iat[j]) >= stop):
                        r = (stop / entry - 1) * 100 * side
                        break
                r -= 2 * cost
                break
        if r is not None:
            trades.append(r)
            day_rets[day] = r
    return trades, day_rets


def _orb_block(df, cfg, by_year=False):
    out = []
    for mode, tight, name in (("long", False, "buy-only, stop at the range low (video)"),
                              ("long", True, "buy-only, stop no wider than 0.5%"),
                              ("both", False, "two-sided (buys and short sales), stop at the other side"),
                              ("both", True, "two-sided, stop no wider than 0.5%"),
                              ("10am", False, "just buy at 10:00 every day, sell at the close")):
        tr, dr = orb(df, cfg, mode, tight)
        out += _summ(name, tr, dr)
        if by_year and dr:
            out.append(f"      by year: {_by_year(dr)}")
    return out


# ----------------------------------------------------------------- 2. trend join
def trend_join(frames: dict, daily: dict, cfg):
    cost = _cost_pct(cfg)
    trades, day_rets = [], {}
    has_pre = 0
    for t, df in frames.items():
        d = daily.get(t)
        if d is None or len(d) < 210:
            continue
        dc = d["Close"]
        sma200 = dc.rolling(200).mean()
        dmap = {ix.date(): k for k, ix in enumerate(d.index)}
        for day, g in df.groupby(df.index.date):
            k = dmap.get(day)
            if not k or k < 200:
                continue
            prev_close, prev_high = float(dc.iat[k - 1]), float(d["High"].iat[k - 1])
            if not prev_close > float(sma200.iat[k - 1]):
                continue
            hm = g.index.strftime("%H:%M")
            pre = g[hm < "09:30"]
            reg = g[(hm >= "09:30") & (hm < "16:00")]
            if len(reg) < 60:
                continue
            if len(pre):
                has_pre += 1
            pre_high = float(pre["High"].max()) if len(pre) else 0.0
            rhm = list(reg.index.strftime("%H:%M"))
            for i in range(1, len(reg)):
                if rhm[i] < "10:00" or rhm[i] > "15:30":
                    continue
                px = float(reg["Close"].iat[i])
                high_so_far = float(reg["High"].iloc[:i].max())
                if px / prev_close - 1 < 0.02:
                    continue
                if px > max(prev_high, pre_high, high_so_far):
                    entry, stop, target = px, px * 0.995, px * 1.01
                    r = None
                    for j in range(i + 1, len(reg)):
                        if float(reg["Low"].iat[j]) <= stop:
                            r = -0.5; break
                        if float(reg["High"].iat[j]) >= target:
                            r = 1.0; break
                        if rhm[j] >= "15:50":
                            r = (float(reg["Close"].iat[j]) / entry - 1) * 100; break
                    if r is None:
                        r = (float(reg["Close"].iat[-1]) / entry - 1) * 100
                    r -= 2 * cost
                    trades.append((day, r))
                    day_rets[day] = day_rets.get(day, 0) + r / 10     # spread over 10 slots, as the trader would
                    break
    trades.sort(key=lambda x: x[0])
    return [r for _, r in trades], day_rets, has_pre


def run(cfg=None, demo=False, out="ideas.txt") -> str:
    cfg = cfg or st.load_config()
    lines = [f"IDEA TESTS ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             f"Costs {_cost_pct(cfg):.3f}% each way. Seven ideas tested in all, so a result counts only with a luck chance below {LUCK_LIMIT:.0%}."]
    try:
        watch = __import__("watchdog")
    except Exception:
        watch = None
    # 1. noise band
    lines += ["", "1. NOISE-BAND BREAKOUT (Zarattini, Aziz & Barbon 2024)"]
    try:
        for interval, period, checks, label in (("5m", "59d", (0, 30), "5-minute bars, checks every half hour"),
                                                 ("60m", "729d", (0, 30), "1-hour bars, checks every hour (rougher, longer)")):
            if watch:
                watch.beat("idea tests")
            data = {} if demo else _download(["SPY", "QQQ"], period, interval)
            if demo:
                from autopilot import demo_intraday
                data = {t: demo_intraday(t, 59, 5) for t in ("SPY", "QQQ")}
            for t, df in data.items():
                ndays = len(set(df.index.date))
                lines.append(f"  {t}, {label}: {ndays} days of data ({df.index[0]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d})")
                for tight, name in ((False, "study's exits"), (True, "with 0.5% stop and 1% daily limit")):
                    tr, dr = noise_band(df, cfg, checks, tight)
                    lines += ["  " + x for x in _summ(name, tr, dr)]
                bh = (float(df["Close"].iat[-1]) / float(df["Open"].iat[0]) - 1) * 100
                lines.append(f"    (holding {t} the whole time: {bh:+.1f}%)")
            if demo:
                break
    except Exception as e:
        lines.append(f"  failed: {e}")
    # 3. QQQ opening-range breakout
    lines += ["", "3. QQQ OPENING-RANGE BREAKOUT (first 30 minutes), costs included"]
    try:
        if demo:
            from autopilot import demo_intraday
            q = demo_intraday("QQQ", 59, 5)
        else:
            q = _download(["QQQ"], "59d", "5m").get("QQQ")
        if q is None:
            lines.append("  no QQQ data")
        else:
            lines.append(f"  QQQ: {len(set(q.index.date))} days of 5-minute data (far too few to confirm the video's 61%)")
            lines += _orb_block(q, cfg)
    except Exception as e:
        lines.append(f"  failed: {e}")
    # 2. trend join
    lines += ["", "2. TREND JOIN (buy strong stocks breaking above yesterday's high, premarket high and today's high)"]
    try:
        from sp500 import SP500
        from autopilot import get_daily_many, demo_intraday
        tickers = list(SP500)
        if demo:
            tickers = tickers[:20]
            frames = {t: demo_intraday(t, 59, 5) for t in tickers}
            daily = {t: st.get_data(t, {**cfg, "history_days": 400}, True) for t in tickers}
        else:
            frames = {}
            for k in range(0, len(tickers), 50):
                if watch:
                    watch.beat("idea tests")
                frames.update(_download(tickers[k:k + 50], "59d", "5m", prepost=True))
            daily = {}
            for k in range(0, len(tickers), 100):
                if watch:
                    watch.beat("idea tests")
                for t, x in _download(tickers[k:k + 100], "2y", "1d").items():
                    x.index = x.index.tz_localize(None)
                    daily[t] = x
            for t in daily:
                daily[t].index = pd.to_datetime([ix.date() for ix in daily[t].index])
        tr, dr, pre = trend_join(frames, daily, cfg)
        nd = len({d for f in frames.values() for d in set(f.index.date)})
        lines.append(f"  {len(frames)} stocks, {nd} days of 5-minute data; premarket data found on {pre} stock-days"
                     + ("" if pre else " (NONE: premarket high could not be used)"))
        lines += _summ("0.5% stop, 1% target, out by 15:50", tr, dr)
        if tr:
            cut = len(tr) // 2
            lines.append(f"  older half of trades (by date) avg {sum(tr[:cut]) / max(cut, 1):+.3f}%, newer half avg {sum(tr[cut:]) / max(len(tr) - cut, 1):+.3f}%")
    except Exception as e:
        lines.append(f"  failed: {e}")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    import sys
    print(run(demo="--demo" in sys.argv))


def _group_stats(name, rows):
    """rows: (day, % result). Luck judged on daily averages (same-day trades move together)."""
    if not rows:
        return [f"  {name}: no trades"]
    byd = {}
    for d, r in rows:
        byd.setdefault(d, []).append(r)
    dm = {d: sum(v) / len(v) for d, v in byd.items()}
    p = _luck(list(dm.values()))
    rs = [r for _, r in rows]
    ok = "HOLDS UP (beats luck)" if p < LUCK_LIMIT and sum(rs) > 0 else "not proven"
    return [f"  {name}: {len(rs)} trades on {len(dm)} days, won {sum(r > 0 for r in rs) / len(rs) * 100:.0f}%, "
            f"avg {sum(rs) / len(rs):+.3f}% a trade, luck chance {p:.3f} -> {ok}"]


def orb_busy(frames: dict, cfg, rvol_min=2.0):
    """Two-sided 30-minute opening-range breakout on every stock, split by how busy the first
    30 minutes were versus that stock's last 14 days (relative volume). Stop at the other side of
    the range but no wider than 0.5%; out at the close; costs both ways."""
    cost = _cost_pct(cfg)
    busy, rest = [], []
    for t, df in frames.items():
        hmall = df.index.strftime("%H:%M")
        df = df[(hmall >= "09:30") & (hmall < "16:00")]
        hist = []
        for day, g in df.groupby(df.index.date):
            hm = list(g.index.strftime("%H:%M"))
            first = g[[h < "10:00" for h in hm]]
            if len(first) < 5 or len(g) < 60:
                continue
            v = float(first["Volume"].sum())
            rvol = v / (sum(hist[-14:]) / len(hist[-14:])) if len(hist) >= 10 and sum(hist[-14:]) > 0 else None
            hist.append(v)
            if rvol is None:
                continue
            hi, lo = float(first["High"].max()), float(first["Low"].min())
            for i in range(len(first), len(g)):
                c = float(g["Close"].iat[i])
                side = 1 if c > hi else -1 if c < lo else 0
                if not side:
                    continue
                stop = max(lo, c * 0.995) if side > 0 else min(hi, c * 1.005)
                r = (float(g["Close"].iat[-1]) / c - 1) * 100 * side
                for j in range(i + 1, len(g)):
                    if (side > 0 and float(g["Low"].iat[j]) <= stop) or (side < 0 and float(g["High"].iat[j]) >= stop):
                        r = (stop / c - 1) * 100 * side
                        break
                (busy if rvol >= rvol_min else rest).append((day, r - 2 * cost))
                break
    return busy, rest


def late_momentum(frames: dict, cfg, at="15:30"):
    """Near the close, follow the day's direction: at the close of the 15:30 bar go the way the
    day has moved since the open, out at the last bar; 0.5% stop; costs. Big days (move of 1% or
    more for index funds, 2% for stocks) versus all days."""
    cost = _cost_pct(cfg)
    big, alld = [], []
    for t, df in frames.items():
        etf = t in ("SPY", "QQQ", "IWM", "DIA")
        hmall = df.index.strftime("%H:%M")
        df = df[(hmall >= "09:30") & (hmall < "16:00")]
        for day, g in df.groupby(df.index.date):
            hm = list(g.index.strftime("%H:%M"))
            if at not in hm or len(g) < 70:
                continue
            k = hm.index(at)
            op, c = float(g["Open"].iat[0]), float(g["Close"].iat[k])
            move = c / op - 1
            side = 1 if move > 0 else -1
            stop = c * (1 - 0.005 * side)
            r = (float(g["Close"].iat[-1]) / c - 1) * 100 * side
            for j in range(k + 1, len(g)):
                if (side > 0 and float(g["Low"].iat[j]) <= stop) or (side < 0 and float(g["High"].iat[j]) >= stop):
                    r = -0.5
                    break
            r -= 2 * cost
            alld.append((day, r))
            if abs(move) >= (0.01 if etf else 0.02):
                big.append((day, r))
    return big, alld


def _by_year(day_rets: dict) -> str:
    ys = {}
    for d, r in day_rets.items():
        ys[d.year] = ys.get(d.year, 0) + r
    return ", ".join(f"{y}: {v:+.1f}%" for y, v in sorted(ys.items()))


def run_long(cfg=None, out="ideas_long.txt", load=None) -> str:
    """The same two idea tests on the long stored price history (history.py), year by year."""
    import history
    from autopilot import daily_from_intraday
    cfg = cfg or st.load_config()
    load = load or history.load
    try:
        watch = __import__("watchdog")
    except Exception:
        watch = None
    lines = [f"LONG-HISTORY IDEA TESTS ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             f"Costs {_cost_pct(cfg):.3f}% each way. A result counts only with a luck chance below {LUCK_LIMIT:.0%} "
             "and a positive result in most years."]
    lines += ["", "1. NOISE-BAND BREAKOUT (Zarattini, Aziz & Barbon 2024), 5-minute bars, checks every half hour"]
    for t in ("SPY", "QQQ"):
        df = load(t)
        if df is None:
            lines.append(f"  {t}: no long history stored yet")
            continue
        lines.append(f"  {t}: {len(set(df.index.date))} days ({df.index[0]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d})")
        for tight, name in ((False, "study's exits"), (True, "with 0.5% stop and 1% daily limit")):
            if watch:
                watch.beat("idea tests (long)")
            tr, dr = noise_band(df, cfg, (0, 30), tight)
            lines += ["  " + x for x in _summ(name, tr, dr)]
            lines.append(f"      by year: {_by_year(dr)}")
    lines += ["", "3. QQQ OPENING-RANGE BREAKOUT (first 30 minutes), costs included"]
    q = load("QQQ")
    if q is None:
        lines.append("  QQQ: no long history stored yet")
    else:
        lines.append(f"  QQQ: {len(set(q.index.date))} days ({q.index[0]:%Y-%m-%d} to {q.index[-1]:%Y-%m-%d})")
        lines += _orb_block(q, cfg, by_year=True)
    frames, daily = {}, {}
    for t in history.stored():
        if t in history.ETFS:
            continue
        if watch:
            watch.beat("idea tests (long)")
        full = load(t, premarket=True)
        if full is None:
            continue
        hm = full.index.strftime("%H:%M")
        frames[t] = full
        daily[t] = daily_from_intraday(full[(hm >= "09:30") & (hm < "16:00")])
    lines += ["", "4. OPENING BREAKOUT ONLY ON UNUSUALLY BUSY STOCKS (first 30 minutes' volume 2x its usual)"]
    lines += ["", "5. FOLLOW THE DAY'S DIRECTION NEAR THE CLOSE, ONLY ON BIG DAYS (from 15:30, out at the close)"]
    if frames:
        if watch:
            watch.beat("idea tests (long)")
        busy, rest = orb_busy(frames, cfg)
        k4 = lines.index("4. OPENING BREAKOUT ONLY ON UNUSUALLY BUSY STOCKS (first 30 minutes' volume 2x its usual)")
        add4 = _group_stats("busy stocks", busy) + _group_stats("all the other days", rest)
        cutb = sorted({d for d, _ in busy})
        if cutb:
            mid = cutb[len(cutb) // 2]
            add4 += _group_stats("  busy, older half", [x for x in busy if x[0] < mid])
            add4 += _group_stats("  busy, newer half", [x for x in busy if x[0] >= mid])
        lines[k4 + 1:k4 + 1] = add4
        etfs = {t: load(t) for t in history.ETFS if t != "GLD"}
        late_frames = {**{t: f for t, f in etfs.items() if f is not None}, **frames}
        big, alld = late_momentum(late_frames, cfg)
        lines += _group_stats("big days", big) + _group_stats("every day", alld)
        cutg = sorted({d for d, _ in big})
        if cutg:
            mid = cutg[len(cutg) // 2]
            lines += _group_stats("  big days, older half", [x for x in big if x[0] < mid])
            lines += _group_stats("  big days, newer half", [x for x in big if x[0] >= mid])
    else:
        lines.append("  no long history stored yet")
    lines += ["", "2. TREND JOIN on the stored stocks (premarket high included)"]
    if not frames:
        lines.append("  no long history stored yet")
    else:
        tr, dr, pre = trend_join(frames, daily, cfg)
        lines.append(f"  {len(frames)} stocks; premarket prices found on {pre} stock-days")
        lines += _summ("0.5% stop, 1% target, out by 15:50", tr, dr)
        lines.append(f"      by year: {_by_year(dr)}")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text
