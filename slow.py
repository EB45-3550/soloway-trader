"""
Slower strategies vs holding QQQ (measuring only; 2027-01-01, after Erik said "Pick the best option to
make money" and the 10-year tuning showed day-trade setups lose to costs). Nothing here trades or
changes any account.

Three well-known slow strategies with published evidence, fixed before the first run (no tuning):
  1. STOCK MOMENTUM (Jegadeesh & Titman 1993): at each month end, own the 10 S&P 500 stocks with the
     best return from 12 months ago to 1 month ago, equal weights; trade at the NEXT day's close.
  2. DUAL MOMENTUM (Antonacci 2014): at each month end, own the one fund of QQQ, SPY, IWM, GLD, TLT with
     the best 12-month return if that return is above zero, else cash; trade at the next day's close.
  3. SPY RSI-2 DIP (Connors & Alvarez 2008): when SPY closes above its 200-day average with a 2-day
     RSI under 10, buy at the next open; sell at the next open after a close above its 5-day average.
Costs: 0.05% on every buy and every sell (more than the trader's 0.02%, to be safe). Cash earns
nothing. Yahoo daily prices adjusted for splits and dividends, about 20 years where they exist.
Already covered elsewhere, so not repeated here: QQQ 200-day trend rule (trend200.txt), each stock
held vs QQQ (stocks_vs_qqq.txt), gold overnight (its own account).

HINDSIGHT WARNING for strategy 1: it picks from TODAY's S&P 500 list, so companies that failed or
left the index are missing; its result is flattered, probably by several points a year.

PREDICTION (written 2027-01-01, before the first run), judged on the last 10 years and on both halves
of the full period, after costs, against holding QQQ over the same days:
  1. Momentum: beats QQQ on yearly return in the full period (flattered by hindsight) but with a
     deeper worst drop; not clearly better in the last 10 years.
  2. Dual momentum: less than QQQ's yearly return over the last 10 years, with a smaller worst drop.
  3. RSI-2 dip: in the market only ~10-20% of days; yearly return well below QQQ, small worst drop.
None of them beats holding QQQ on yearly return in BOTH halves after costs, apart from the
hindsight-flattered momentum line.
"""
from __future__ import annotations

from datetime import datetime

import soloway_trader as st

HERE = st.HERE
COST = 0.0005
PREDICTION = ("PREDICTION (before the first run): momentum beats QQQ over the full period only thanks to hindsight, "
              "with a deeper drop, and not clearly in the last 10 years; dual momentum makes less than QQQ over 10 "
              "years with a smaller drop; RSI-2 dip is in the market 10-20% of days and makes well below QQQ. None "
              "beats QQQ in both halves after costs except the hindsight-flattered momentum.")
FUNDS = ["QQQ", "SPY", "IWM", "GLD", "TLT"]


def _download(tickers, period="max"):
    import yfinance as yf
    out = {}
    for k in range(0, len(tickers), 100):
        try:
            d = yf.download(tickers[k:k + 100], period=period, interval="1d", auto_adjust=True,
                            progress=False, group_by="ticker", threads=True, timeout=30)
        except Exception:
            continue
        for t in tickers[k:k + 100]:
            try:
                x = (d[t] if len(tickers[k:k + 100]) > 1 else d)[["Open", "Close"]].dropna()
                if len(x) > 300:
                    out[t] = x
            except Exception:
                continue
    return out


def _month_ends(idx):
    import pandas as pd
    s = pd.Series(idx, index=idx)
    return set(s.groupby([idx.year, idx.month]).max())


def run_weights(closes, pick, cost=COST):
    """closes: DataFrame of daily closes. pick(date) -> {ticker: weight} decided at that month-end close.
    Trades at the NEXT day's close. Returns (daily returns, turnover count of rebalances)."""
    import pandas as pd
    rets = closes.pct_change().fillna(0)
    ends = _month_ends(closes.index)
    w = {}
    pending = None
    out = []
    for k, d in enumerate(closes.index):
        r = sum(wt * rets.at[d, t] for t, wt in w.items()) if w else 0.0
        if pending is not None:                       # execute at today's close
            tw = set(w) | set(pending)
            turn = sum(abs(pending.get(t, 0) - w.get(t, 0)) for t in tw)
            r -= turn * cost
            w = pending
            pending = None
        out.append(r)
        if d in ends:
            pending = pick(d)
    return pd.Series(out, index=closes.index)


def momentum(data, top=10):
    import pandas as pd
    closes = pd.DataFrame({t: x["Close"] for t, x in data.items() if t not in FUNDS}).sort_index()
    m = closes.resample("ME").last()

    def pick(d):
        key = m.index[m.index.get_indexer([d], method="ffill")[0]]
        k = m.index.get_loc(key)
        if k < 12:
            return {}
        score = (m.iloc[k - 1] / m.iloc[k - 12] - 1).dropna()
        score = score[closes.loc[:d].iloc[-1].notna()]
        best = list(score.sort_values(ascending=False).index[:top])
        return {t: 1 / len(best) for t in best} if len(best) == top else {}
    r = run_weights(closes.ffill(), pick)
    return r, closes.index[0]


def dual(data):
    import pandas as pd
    have = [t for t in FUNDS if t in data]
    closes = pd.DataFrame({t: data[t]["Close"] for t in have}).sort_index().dropna()

    def pick(d):
        past = closes.loc[:d]
        if len(past) < 253:
            return {}
        r12 = past.iloc[-1] / past.iloc[-253] - 1
        best = r12.idxmax()
        return {best: 1.0} if r12[best] > 0 else {}
    return run_weights(closes, pick), closes.index[0], have


def rsi2(spy, cost=COST):
    import numpy as np
    import pandas as pd
    c, o = spy["Close"], spy["Open"]
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    ma200, ma5 = c.rolling(200).mean(), c.rolling(5).mean()
    r = pd.Series(0.0, index=c.index)
    inpos = False
    buy_next = sell_next = False
    entry = None
    trades = 0
    days_in = 0
    for k in range(1, len(c)):
        dday = c.index[k]
        if buy_next:                       # buy at today's open
            inpos, entry, buy_next = True, o.iat[k], False
            r.iat[k] = (c.iat[k] / o.iat[k]) * (1 - cost) - 1
            trades += 1
        elif sell_next:                    # sell at today's open
            r.iat[k] = (o.iat[k] / c.iat[k - 1]) * (1 - cost) - 1
            inpos, sell_next = False, False
        elif inpos:
            r.iat[k] = c.iat[k] / c.iat[k - 1] - 1
        if inpos:
            days_in += 1
            if c.iat[k] > ma5.iat[k]:
                sell_next = True
        elif ma200.iat[k] == ma200.iat[k] and c.iat[k] > ma200.iat[k] and rsi.iat[k] < 10:
            buy_next = True
    start = c.index[200]
    return r[r.index >= start], start, trades, days_in / max(1, (c.index >= start).sum())


def _stats(r):
    v = (1 + r).cumprod()
    yrs = max((r.index[-1] - r.index[0]).days / 365.25, 0.1)
    return {"cagr": (v.iloc[-1] ** (1 / yrs) - 1) * 100, "dd": (v / v.cummax() - 1).min() * 100,
            "end": 100000 * v.iloc[-1]}


def _compare(name, r, qret, extra=""):
    import pandas as pd
    lines = []
    qq = qret.reindex(r.index).fillna(0)
    for label, since in (("full period", r.index[0]), ("last 10 years", pd.Timestamp("2016-12-30"))):
        m = r.index >= since
        if m.sum() < 250:
            continue
        a, b = _stats(r[m]), _stats(qq[m])
        lines.append(f"  {label} ({r.index[m][0]:%Y-%m-%d} to {r.index[m][-1]:%Y-%m-%d}): {a['cagr']:+.1f}% a year, worst drop "
                     f"{a['dd']:.0f}%, $100k -> ${a['end']:,.0f}   | QQQ held: {b['cagr']:+.1f}% a year, worst drop {b['dd']:.0f}%, "
                     f"${b['end']:,.0f}")
    h = r.index[len(r) // 2]
    halves = []
    beat = 0
    for lab, m in (("older half", r.index < h), ("newer half", r.index >= h)):
        a, b = _stats(r[m]), _stats(qq[m])
        beat += a["cagr"] > b["cagr"]
        halves.append(f"{lab} {a['cagr']:+.1f}% vs QQQ {b['cagr']:+.1f}%")
    lines.append("  " + "; ".join(halves) + f"  -> beat QQQ in {beat} of 2 halves")
    return [f"{name}{extra}"] + lines, beat


def run(cfg=None, out="slow.txt", data=None) -> str:
    lines = [f"SLOWER STRATEGIES vs HOLDING QQQ ({datetime.now():%Y-%m-%d %H:%M})  - measuring only",
             "Costs 0.05% per buy and per sell; trades one day after the signal; cash earns nothing; Yahoo daily prices "
             "with dividends. HINDSIGHT: the stock momentum line picks from today's S&P 500 list (flattered).",
             PREDICTION, ""]
    try:
        if data is None:
            from sp500 import SP500
            data = _download(FUNDS + list(SP500))
    except Exception as e:
        data = {}
        lines.append(f"Download failed: {e}")
    if "QQQ" not in data:
        lines.append("Could not get QQQ prices.")
        (HERE / out).write_text("\n".join(lines))
        return "\n".join(lines)
    qret = data["QQQ"]["Close"].pct_change().fillna(0)
    results = {}
    try:
        r, _ = momentum(data)
        r = r[r.ne(0).idxmax():] if r.ne(0).any() else r
        bl, beat = _compare("1. STOCK MOMENTUM (top 10 of today's S&P 500, monthly)", r, qret,
                            f" - {sum(1 for t in data if t not in FUNDS)} stocks available")
        lines += bl + [""]
        results["momentum"] = beat
    except Exception as e:
        lines.append(f"1. STOCK MOMENTUM failed: {e}")
    try:
        r, _, have = dual(data)
        r = r[r.ne(0).idxmax():] if r.ne(0).any() else r
        bl, beat = _compare(f"2. DUAL MOMENTUM ({', '.join(have)} or cash, monthly)", r, qret)
        lines += bl + [""]
        results["dual"] = beat
    except Exception as e:
        lines.append(f"2. DUAL MOMENTUM failed: {e}")
    try:
        r, _, trades, inpct = rsi2(data["SPY"])
        yrs = (r.index[-1] - r.index[0]).days / 365.25
        bl, beat = _compare("3. SPY RSI-2 DIP", r, qret,
                            f" - {trades} trades ({trades / yrs:.0f} a year), in the market {inpct * 100:.0f}% of days")
        lines += bl + [""]
        results["rsi2"] = beat
    except Exception as e:
        lines.append(f"3. SPY RSI-2 DIP failed: {e}")
    both = [k for k, b in results.items() if b == 2]
    lines.append("BEAT QQQ IN BOTH HALVES after costs: " + (", ".join(both) if both else "none")
                 + ". A strategy is only worth considering if it also has a smaller worst drop or a clear reason, and "
                 "any change to an account is Erik's decision.")
    held = all(k == "momentum" for k in both)
    lines.append(f"Prediction {'held' if held else 'did not hold'} (on the both-halves part; read the 10-year lines too).")
    text = "\n".join(lines)
    (HERE / out).write_text(text)
    return text


if __name__ == "__main__":
    print(run())
