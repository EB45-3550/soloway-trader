"""
Strategy book: well-known trading strategies from many traders and authors, beyond Soloway.

The program studies each one by trading it on paper, on past charts and live, and keeps a
track record for each. A new strategy starts ON TRIAL at a quarter of the normal size. Only
after enough practice trades with a positive result does it earn normal size. A strategy
that keeps losing is RETIRED (skipped), with an occasional quarter-size test so it can come
back if markets change.

Every strategy goes through exactly the same safety checks as the Soloway setups:
  * stop no wider than max_stop_pct (0.5%); if the chart needs a wider stop the trade is skipped
  * aim for at least 2x the risk, quick 1% target
  * only with the daily trend, nothing under an unfilled gap, no midday chop
  * daily loss limit 1%, three strikes, everything closed by 15:50
A strategy can never raise the risk of a trade above the normal size.

Each strategy here works on 5-minute bars and decides at the close of the newest bar.
To add one: write a function (df, i, ticker, cfg) -> Signal | None and add it to BOOK.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from soloway_trader import Signal


@dataclass
class Strategy:
    name: str
    source: str
    idea: str
    detect: Callable


# ----------------------------------------------------------------------------- helpers

def _today(df: pd.DataFrame, i: int) -> pd.DataFrame:
    day = df.index[i].date()
    upto = df.iloc[:i + 1]
    return upto[upto.index.date == day]


def _vwap(today: pd.DataFrame) -> pd.Series:
    tp = (today["High"] + today["Low"] + today["Close"]) / 3
    vol = today["Volume"].replace(0, np.nan).fillna(1)
    return (tp * vol).cumsum() / vol.cumsum()


def _ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


def _rsi(close: pd.Series, n: int) -> pd.Series:
    d = close.diff()
    g = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    lo = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + g / lo.replace(0, np.nan))


def _adx(df: pd.DataFrame, n: int = 14) -> pd.Series:
    up = df["High"].diff()
    dn = -df["Low"].diff()
    plus = np.where((up > dn) & (up > 0), up, 0.0)
    minus = np.where((dn > up) & (dn > 0), dn, 0.0)
    prev = df["Close"].shift()
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - prev).abs(), (df["Low"] - prev).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pd.Series(plus, index=df.index).ewm(alpha=1 / n, adjust=False).mean() / atr
    mdi = 100 * pd.Series(minus, index=df.index).ewm(alpha=1 / n, adjust=False).mean() / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def _vol_ratio(df: pd.DataFrame, i: int) -> float:
    v20 = float(df["Volume"].iloc[max(0, i - 20):i].mean() or 0)
    return float(df["Volume"].iat[i]) / v20 if v20 > 0 else 1.0


def _sig(ticker, df, i, name, side, stop, level, reasons) -> Signal | None:
    c = float(df["Close"].iat[i])
    risk = abs(c - stop)
    if risk <= 0 or (side == "long" and stop >= c) or (side == "short" and stop <= c):
        return None
    sgn = 1 if side == "long" else -1
    return Signal(ticker, str(df.index[i].date()), name, side, c, float(stop), c + sgn * 2 * risk,
                  float(level), False, reasons)


def _bull(df, i):
    return df["Close"].iat[i] > df["Open"].iat[i]


def _bear(df, i):
    return df["Close"].iat[i] < df["Open"].iat[i]


# ----------------------------------------------------------------------------- the strategies

def opening_range_breakout(df, i, ticker, cfg):
    """First 5-minute close outside the first 30 minutes' range, on good volume."""
    today = _today(df, i)
    if len(today) < 7 or len(today) > 24:          # from 10:00 until about 11:30
        return None
    orng = today.iloc[:6]
    hi, lo = float(orng["High"].max()), float(orng["Low"].min())
    atr = float(df["ATR"].iat[i])
    c, pc = float(df["Close"].iat[i]), float(df["Close"].iat[i - 1])
    after = today.iloc[6:-1]
    if _vol_ratio(df, i) < 1.2:
        return None
    if c > hi and pc <= hi and not (after["Close"] > hi).any() and _bull(df, i):
        stop = max(hi - 0.25 * atr, float(df["Low"].iat[i]) - 0.05 * atr)
        return _sig(ticker, df, i, "opening-range breakout", "long", stop, hi,
                    [f"broke the 30-minute opening range high {hi:.2f}"])
    if cfg.get("allow_shorts") and c < lo and pc >= lo and not (after["Close"] < lo).any() and _bear(df, i):
        stop = min(lo + 0.25 * atr, float(df["High"].iat[i]) + 0.05 * atr)
        return _sig(ticker, df, i, "opening-range breakout", "short", stop, lo,
                    [f"broke the 30-minute opening range low {lo:.2f}"])
    return None


def vwap_reclaim(df, i, ticker, cfg):
    """Price spent a while on one side of VWAP, then closes back across it with volume."""
    today = _today(df, i)
    if len(today) < 10:
        return None
    vw = _vwap(today)
    c, v = float(today["Close"].iat[-1]), float(vw.iat[-1])
    prior = today["Close"].iloc[-7:-1] - vw.iloc[-7:-1]
    if _vol_ratio(df, i) < 1.0:
        return None
    if (prior < 0).all() and c > v and _bull(df, i):
        return _sig(ticker, df, i, "VWAP reclaim", "long", float(df["Low"].iat[i]) - 0.05 * float(df["ATR"].iat[i]), v,
                    [f"closed back above VWAP {v:.2f} after 30 minutes below it"])
    if cfg.get("allow_shorts") and (prior > 0).all() and c < v and _bear(df, i):
        return _sig(ticker, df, i, "VWAP reclaim", "short", float(df["High"].iat[i]) + 0.05 * float(df["ATR"].iat[i]), v,
                    [f"closed back below VWAP {v:.2f} after 30 minutes above it"])
    return None


def holy_grail_pullback(df, i, ticker, cfg):
    """Strong trend (ADX over 30), first pullback to the 20 EMA, then a bar that turns back."""
    if i < 60:
        return None
    w = df.iloc[i - 59:i + 1]
    adx = _adx(w).iat[-1]
    ema = _ema(w["Close"], 20)
    if pd.isna(adx) or adx < 30:
        return None
    e, atr = float(ema.iat[-1]), float(df["ATR"].iat[i])
    lo, hi, c = float(df["Low"].iat[i]), float(df["High"].iat[i]), float(df["Close"].iat[i])
    up = ema.iat[-1] > ema.iat[-10]
    if up and lo <= e + 0.15 * atr and c > e and _bull(df, i) and (w["Close"].iloc[-12:-2] > ema.iloc[-12:-2]).all():
        return _sig(ticker, df, i, "trend pullback (Holy Grail)", "long", min(lo, e) - 0.1 * atr, e,
                    [f"ADX {adx:.0f}", f"pullback held the 20 EMA {e:.2f}"])
    if cfg.get("allow_shorts") and not up and hi >= e - 0.15 * atr and c < e and _bear(df, i) \
            and (w["Close"].iloc[-12:-2] < ema.iloc[-12:-2]).all():
        return _sig(ticker, df, i, "trend pullback (Holy Grail)", "short", max(hi, e) + 0.1 * atr, e,
                    [f"ADX {adx:.0f}", f"rally rejected at the 20 EMA {e:.2f}"])
    return None


def rsi2_reversion(df, i, ticker, cfg):
    """Short-term oversold dip (2-period RSI under 5) inside a longer uptrend, and the mirror."""
    if i < 200:
        return None
    w = df["Close"].iloc[i - 199:i + 1]
    sma200 = float(w.mean())
    r2 = _rsi(df["Close"].iloc[i - 30:i + 1], 2).iat[-1]
    c, atr = float(df["Close"].iat[i]), float(df["ATR"].iat[i])
    if pd.isna(r2):
        return None
    if c > sma200 and r2 < 5:
        return _sig(ticker, df, i, "RSI-2 dip buy", "long", float(df["Low"].iat[i]) - 0.1 * atr, sma200,
                    [f"2-period RSI {r2:.0f}", "above the 200-bar average"])
    if cfg.get("allow_shorts") and c < sma200 and r2 > 95:
        return _sig(ticker, df, i, "RSI-2 dip buy", "short", float(df["High"].iat[i]) + 0.1 * atr, sma200,
                    [f"2-period RSI {r2:.0f}", "below the 200-bar average"])
    return None


def bollinger_squeeze(df, i, ticker, cfg):
    """Bollinger Bands squeeze to their narrowest in 60 bars, then a close outside the band."""
    if i < 90:
        return None
    c = df["Close"].iloc[i - 89:i + 1]
    mid = c.rolling(20).mean()
    sd = c.rolling(20).std()
    bw = (4 * sd / mid).dropna()
    if len(bw) < 60:
        return None
    squeezed = bw.iloc[-6:-1].min() <= bw.iloc[-60:].min() * 1.05
    up, dn, m = float(mid.iat[-1] + 2 * sd.iat[-1]), float(mid.iat[-1] - 2 * sd.iat[-1]), float(mid.iat[-1])
    px, atr = float(c.iat[-1]), float(df["ATR"].iat[i])
    if not squeezed or _vol_ratio(df, i) < 1.3:
        return None
    if px > up and _bull(df, i):
        return _sig(ticker, df, i, "Bollinger squeeze breakout", "long",
                    max(m, float(df["Low"].iat[i]) - 0.05 * atr), up, ["bands squeezed tight", "closed above the upper band"])
    if cfg.get("allow_shorts") and px < dn and _bear(df, i):
        return _sig(ticker, df, i, "Bollinger squeeze breakout", "short",
                    min(m, float(df["High"].iat[i]) + 0.05 * atr), dn, ["bands squeezed tight", "closed below the lower band"])
    return None


def donchian_breakout(df, i, ticker, cfg):
    """Turtle-style: close at a new 40-bar high (or low) on heavy volume."""
    if i < 45:
        return None
    hi = float(df["High"].iloc[i - 40:i].max())
    lo = float(df["Low"].iloc[i - 40:i].min())
    c, atr = float(df["Close"].iat[i]), float(df["ATR"].iat[i])
    if _vol_ratio(df, i) < 1.5:
        return None
    if c > hi and _bull(df, i):
        return _sig(ticker, df, i, "channel breakout (Turtle)", "long", float(df["Low"].iat[i]) - 0.05 * atr, hi,
                    [f"new 40-bar high above {hi:.2f}", "heavy volume"])
    if cfg.get("allow_shorts") and c < lo and _bear(df, i):
        return _sig(ticker, df, i, "channel breakout (Turtle)", "short", float(df["High"].iat[i]) + 0.05 * atr, lo,
                    [f"new 40-bar low below {lo:.2f}", "heavy volume"])
    return None


def gap_fade(df, i, ticker, cfg):
    """A morning gap that can't extend: once price falls back through the opening range,
    trade toward filling the gap (yesterday's close)."""
    today = _today(df, i)
    if len(today) < 7 or len(today) > 24:
        return None
    before = df.iloc[:i + 1]
    before = before[before.index.date < df.index[i].date()]
    if not len(before):
        return None
    prev_close = float(before["Close"].iat[-1])
    op = float(today["Open"].iat[0])
    gap = (op / prev_close - 1) * 100
    orng = today.iloc[:6]
    c, atr = float(df["Close"].iat[i]), float(df["ATR"].iat[i])
    if 0.5 <= gap <= 2.5 and cfg.get("allow_shorts") and c < float(orng["Low"].min()) and _bear(df, i):
        return _sig(ticker, df, i, "gap fade", "short", float(df["High"].iat[i]) + 0.05 * atr, prev_close,
                    [f"gapped up {gap:.1f}%", "fell back below the opening range"])
    if -2.5 <= gap <= -0.5 and c > float(orng["High"].max()) and _bull(df, i):
        return _sig(ticker, df, i, "gap fade", "long", float(df["Low"].iat[i]) - 0.05 * atr, prev_close,
                    [f"gapped down {abs(gap):.1f}%", "climbed back above the opening range"])
    return None


def inside_bar_breakout(df, i, ticker, cfg):
    """Price-action classic: a bar inside the bar before it, then a close beyond the bigger bar."""
    if i < 25:
        return None
    mh, ml = float(df["High"].iat[i - 2]), float(df["Low"].iat[i - 2])
    ih, il = float(df["High"].iat[i - 1]), float(df["Low"].iat[i - 1])
    if not (ih <= mh and il >= ml):
        return None
    c, atr = float(df["Close"].iat[i]), float(df["ATR"].iat[i])
    sma20 = float(df["SMA20"].iat[i]) if not pd.isna(df["SMA20"].iat[i]) else c
    if c > mh and c > sma20 and _bull(df, i):
        return _sig(ticker, df, i, "inside-bar breakout", "long", il - 0.05 * atr, mh, ["inside bar", "broke the mother bar high"])
    if cfg.get("allow_shorts") and c < ml and c < sma20 and _bear(df, i):
        return _sig(ticker, df, i, "inside-bar breakout", "short", ih + 0.05 * atr, ml, ["inside bar", "broke the mother bar low"])
    return None


def macd_trend_cross(df, i, ticker, cfg):
    """MACD line crosses its signal line on the trend side of zero, with price above/below the 50 average."""
    if i < 60:
        return None
    c = df["Close"].iloc[i - 59:i + 1]
    macd = _ema(c, 12) - _ema(c, 26)
    sig = _ema(macd, 9)
    px, atr = float(c.iat[-1]), float(df["ATR"].iat[i])
    sma50 = float(df["SMA50"].iat[i]) if not pd.isna(df["SMA50"].iat[i]) else px
    crossed_up = macd.iat[-2] <= sig.iat[-2] and macd.iat[-1] > sig.iat[-1]
    crossed_dn = macd.iat[-2] >= sig.iat[-2] and macd.iat[-1] < sig.iat[-1]
    low3 = float(df["Low"].iloc[i - 2:i + 1].min())
    high3 = float(df["High"].iloc[i - 2:i + 1].max())
    if crossed_up and macd.iat[-1] > 0 and px > sma50:
        return _sig(ticker, df, i, "MACD trend cross", "long", low3 - 0.05 * atr, sma50, ["MACD crossed up above zero"])
    if cfg.get("allow_shorts") and crossed_dn and macd.iat[-1] < 0 and px < sma50:
        return _sig(ticker, df, i, "MACD trend cross", "short", high3 + 0.05 * atr, sma50, ["MACD crossed down below zero"])
    return None


# ----------------------------------------------------------------------------- TradingView community favourites

def _supertrend(df: pd.DataFrame, n: int = 10, mult: float = 3.0):
    hl2 = (df["High"] + df["Low"]) / 2
    prev = df["Close"].shift()
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - prev).abs(), (df["Low"] - prev).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / n, adjust=False).mean()
    up_b, dn_b = (hl2 - mult * atr).values, (hl2 + mult * atr).values
    c = df["Close"].values
    up, dn = up_b.copy(), dn_b.copy()
    trend = np.ones(len(df))
    for k in range(1, len(df)):
        up[k] = max(up_b[k], up[k - 1]) if c[k - 1] > up[k - 1] else up_b[k]
        dn[k] = min(dn_b[k], dn[k - 1]) if c[k - 1] < dn[k - 1] else dn_b[k]
        trend[k] = 1 if (trend[k - 1] == -1 and c[k] > dn[k - 1]) else -1 if (trend[k - 1] == 1 and c[k] < up[k - 1]) else trend[k - 1]
    return trend, up, dn


def supertrend_flip(df, i, ticker, cfg):
    """SuperTrend (KivancOzbilgic): the ATR trailing line flips from red to green (or back)."""
    if i < 80:
        return None
    w = df.iloc[i - 79:i + 1]
    trend, up, dn = _supertrend(w)
    atr = float(df["ATR"].iat[i])
    if trend[-1] == 1 and trend[-2] == -1:
        return _sig(ticker, df, i, "SuperTrend flip", "long", max(up[-1], float(df["Low"].iat[i]) - 0.05 * atr), up[-1],
                    ["SuperTrend turned green"])
    if cfg.get("allow_shorts") and trend[-1] == -1 and trend[-2] == 1:
        return _sig(ticker, df, i, "SuperTrend flip", "short", min(dn[-1], float(df["High"].iat[i]) + 0.05 * atr), dn[-1],
                    ["SuperTrend turned red"])
    return None


def squeeze_momentum(df, i, ticker, cfg):
    """Squeeze Momentum (LazyBear, after John Carter's TTM Squeeze): Bollinger Bands inside the
    Keltner Channel = squeeze; trade the first bar the squeeze releases, in the momentum direction."""
    if i < 60:
        return None
    w = df.iloc[i - 59:i + 1]
    c = w["Close"]
    basis, dev = c.rolling(20).mean(), 2 * c.rolling(20).std()
    prev = c.shift()
    tr = pd.concat([w["High"] - w["Low"], (w["High"] - prev).abs(), (w["Low"] - prev).abs()], axis=1).max(axis=1)
    rng = tr.rolling(20).mean()
    sqz_on = (basis - dev > basis - 1.5 * rng) & (basis + dev < basis + 1.5 * rng)
    if not (bool(sqz_on.iat[-2]) and not bool(sqz_on.iat[-1])):
        return None
    mid = ((w["High"].rolling(20).max() + w["Low"].rolling(20).min()) / 2 + basis) / 2
    x = (c - mid).iloc[-20:].values
    if np.isnan(x).any():
        return None
    t = np.arange(20)
    slope, icpt = np.polyfit(t, x, 1)
    mom = icpt + slope * 19
    atr = float(df["ATR"].iat[i])
    if mom > 0 and slope > 0 and _bull(df, i):
        return _sig(ticker, df, i, "Squeeze Momentum (LazyBear)", "long", float(df["Low"].iat[i]) - 0.05 * atr,
                    float(basis.iat[-1]), ["squeeze released", "momentum up"])
    if cfg.get("allow_shorts") and mom < 0 and slope < 0 and _bear(df, i):
        return _sig(ticker, df, i, "Squeeze Momentum (LazyBear)", "short", float(df["High"].iat[i]) + 0.05 * atr,
                    float(basis.iat[-1]), ["squeeze released", "momentum down"])
    return None


def wavetrend_cross(df, i, ticker, cfg):
    """WaveTrend Oscillator (LazyBear): buy when it crosses up out of the oversold zone (below -53),
    sell when it crosses down out of the overbought zone (above 53)."""
    if i < 80:
        return None
    w = df.iloc[i - 79:i + 1]
    ap = (w["High"] + w["Low"] + w["Close"]) / 3
    esa = _ema(ap, 10)
    d = _ema((ap - esa).abs(), 10)
    ci = (ap - esa) / (0.015 * d.replace(0, np.nan))
    wt1 = _ema(ci, 21)
    wt2 = wt1.rolling(4).mean()
    a1, a2, b1, b2 = wt1.iat[-2], wt2.iat[-2], wt1.iat[-1], wt2.iat[-1]
    if any(pd.isna(v) for v in (a1, a2, b1, b2)):
        return None
    atr = float(df["ATR"].iat[i])
    if a1 <= a2 and b1 > b2 and b1 < -53:
        return _sig(ticker, df, i, "WaveTrend (LazyBear)", "long", float(df["Low"].iloc[i - 2:i + 1].min()) - 0.05 * atr,
                    float(df["Close"].iat[i]), [f"WaveTrend crossed up at {b1:.0f} (oversold)"])
    if cfg.get("allow_shorts") and a1 >= a2 and b1 < b2 and b1 > 53:
        return _sig(ticker, df, i, "WaveTrend (LazyBear)", "short", float(df["High"].iloc[i - 2:i + 1].max()) + 0.05 * atr,
                    float(df["Close"].iat[i]), [f"WaveTrend crossed down at {b1:.0f} (overbought)"])
    return None


def vix_fix_bottom(df, i, ticker, cfg):
    """Williams VIX Fix (ChrisMoody's CM_Williams_Vix_Fix, after Larry Williams): a fear spike
    marks a likely low; buy the first up-bar after the spike fades. Long only."""
    if i < 80:
        return None
    w = df.iloc[i - 79:i + 1]
    hc = w["Close"].rolling(22).max()
    wvf = (hc - w["Low"]) / hc * 100
    upper = wvf.rolling(20).mean() + 2 * wvf.rolling(20).std()
    range_high = wvf.rolling(50).max() * 0.85
    spike = (wvf >= upper) | (wvf >= range_high)
    if not (spike.iloc[-4:-1].any() and not bool(spike.iat[-1]) and _bull(df, i)):
        return None
    atr = float(df["ATR"].iat[i])
    low = float(df["Low"].iloc[i - 3:i + 1].min())
    return _sig(ticker, df, i, "Williams VIX Fix bottom", "long", low - 0.05 * atr, low,
                ["fear spike just faded", "up-bar"])


def bollinger_rsi(df, i, ticker, cfg):
    """Bollinger + RSI Double Strategy (ChartArt): buy when price crosses back above the lower band
    while RSI is under 30; sell short when it crosses back below the upper band with RSI over 70."""
    if i < 30:
        return None
    c = df["Close"].iloc[i - 29:i + 1]
    mid, sd = c.rolling(20).mean(), c.rolling(20).std()
    lo, hi = mid - 2 * sd, mid + 2 * sd
    rsi = _rsi(df["Close"].iloc[max(0, i - 60):i + 1], 14)
    r_prev = rsi.iat[-2]
    atr = float(df["ATR"].iat[i])
    if c.iat[-2] < lo.iat[-2] and c.iat[-1] > lo.iat[-1] and r_prev < 30:
        return _sig(ticker, df, i, "Bollinger + RSI (ChartArt)", "long", float(df["Low"].iloc[i - 1:i + 1].min()) - 0.05 * atr,
                    float(lo.iat[-1]), ["back above the lower band", f"RSI was {r_prev:.0f}"])
    if cfg.get("allow_shorts") and c.iat[-2] > hi.iat[-2] and c.iat[-1] < hi.iat[-1] and r_prev > 70:
        return _sig(ticker, df, i, "Bollinger + RSI (ChartArt)", "short", float(df["High"].iloc[i - 1:i + 1].max()) + 0.05 * atr,
                    float(hi.iat[-1]), ["back below the upper band", f"RSI was {r_prev:.0f}"])
    return None


# ----------------------------------------------------------------------------- gold

def overnight_range_breakout(df, i, ticker, cfg):
    """Gold traders' Asian/London range breakout, moved to the New York open: mark the
    overnight range (18:00 to 09:30), then trade the first 5-minute close beyond it before
    11:30, if the range is neither tiny nor huge. One trade per day. Needs the overnight
    range, which is only collected for futures such as gold (GC=F)."""
    if "ON_High" not in df.columns or i < 30:
        return None
    hi, lo, nb = df["ON_High"].iat[i], df["ON_Low"].iat[i], df["ON_Bars"].iat[i]
    if pd.isna(hi) or pd.isna(lo) or nb < 100:          # need most of the night's bars
        return None
    today = _today(df, i)
    if len(today) > 24:
        return None
    atr = float(df["ATR"].iat[i])
    width = hi - lo
    if not (2 * atr <= width <= 12 * atr):
        return None
    c = float(df["Close"].iat[i])
    earlier = today.iloc[:-1]
    if c > hi + 0.05 * atr and not (earlier["Close"] > hi).any() and not (earlier["Close"] < lo).any() and _bull(df, i):
        return _sig(ticker, df, i, "overnight range breakout (gold)", "long",
                    max(hi - 0.25 * atr, float(df["Low"].iat[i]) - 0.05 * atr), hi,
                    [f"broke the overnight high {hi:.2f}"])
    if cfg.get("allow_shorts") and c < lo - 0.05 * atr and not (earlier["Close"] < lo).any() \
            and not (earlier["Close"] > hi).any() and _bear(df, i):
        return _sig(ticker, df, i, "overnight range breakout (gold)", "short",
                    min(lo + 0.25 * atr, float(df["High"].iat[i]) + 0.05 * atr), lo,
                    [f"broke the overnight low {lo:.2f}"])
    return None


def overnight_false_break(df, i, ticker, cfg):
    """The mirror image of the overnight range breakout: gold often pokes just past its
    overnight (Asian/London) high or low after the New York open, takes out the stops sitting
    there, then snaps back inside the range. Trade the first 5-minute close back inside the
    range after such a poke (within the last hour), with the stop just past the poke's extreme.
    Before 11:30 only, first poke on each side only, one trade per day. Gold only."""
    if "ON_High" not in df.columns or i < 30:
        return None
    hi, lo, nb = df["ON_High"].iat[i], df["ON_Low"].iat[i], df["ON_Bars"].iat[i]
    if pd.isna(hi) or pd.isna(lo) or nb < 100:          # need most of the night's bars
        return None
    today = _today(df, i)
    if len(today) < 3 or len(today) > 24:
        return None
    atr = float(df["ATR"].iat[i])
    if not atr or not (2 * atr <= hi - lo <= 12 * atr):
        return None
    c, pc = float(df["Close"].iat[i]), float(df["Close"].iat[i - 1])
    earlier = today.iloc[:-1]
    recent = earlier.tail(12)
    # failed break of the overnight HIGH -> sell back into the range
    poked = recent["High"] > hi + 0.05 * atr
    if poked.any() and c < hi <= pc + 0.5 * atr and _bear(df, i) and c > lo:
        first = poked.idxmax()
        before = earlier[earlier.index < first]
        since = earlier[earlier.index >= first]
        done = ((since["Close"] < hi) & (since["Close"] < since["Open"])).any()   # already signalled
        if not done and not (before["High"] > hi + 0.05 * atr).any() and not (earlier["Close"] < lo).any() \
                and cfg.get("allow_shorts"):
            ext = float(today["High"][today.index >= first].max())
            return _sig(ticker, df, i, "overnight false break (gold)", "short", ext + 0.05 * atr, hi,
                        [f"poked above the overnight high {hi:.2f} and closed back inside"])
    # failed break of the overnight LOW -> buy back into the range
    poked = recent["Low"] < lo - 0.05 * atr
    if poked.any() and c > lo >= pc - 0.5 * atr and _bull(df, i) and c < hi:
        first = poked.idxmax()
        before = earlier[earlier.index < first]
        since = earlier[earlier.index >= first]
        done = ((since["Close"] > lo) & (since["Close"] > since["Open"])).any()   # already signalled
        if not done and not (before["Low"] < lo - 0.05 * atr).any() and not (earlier["Close"] > hi).any():
            ext = float(today["Low"][today.index >= first].min())
            return _sig(ticker, df, i, "overnight false break (gold)", "long", ext - 0.05 * atr, lo,
                        [f"poked below the overnight low {lo:.2f} and closed back inside"])
    return None


# ----------------------------------------------------------------------------- chart patterns (Soloway-style)

_PAT_CACHE: dict = {}


def _patterns_before(df, i, ticker):
    """Patterns completed up to the bar before i (so bar i can be the breakout bar)."""
    key = (ticker, df.index[i])
    if key not in _PAT_CACHE:
        if len(_PAT_CACHE) > 2000:
            _PAT_CACHE.clear()
        import patterns as pt
        w = df.iloc[max(0, i - 160):i]
        base = i - len(w)
        pats = []
        for p in pt.find_patterns(w, lookback=40):
            lines = [(a + base, pa, b + base, pb, k) for a, pa, b, pb, k in p["lines"]]
            pats.append({**p, "lines": lines, "end": p["end"] + base})
        _PAT_CACHE[key] = pats
    return _PAT_CACHE[key]


def _line_at(line, x):
    i1, p1, i2, p2, _ = line
    return p1 if i2 == i1 else p1 + (p2 - p1) * (x - i1) / (i2 - i1)


def _pattern_break(df, i, ticker, cfg, wanted: set, label: str):
    if i < 60:
        return None
    c, pc = float(df["Close"].iat[i]), float(df["Close"].iat[i - 1])
    atr = float(df["ATR"].iat[i])
    low3, high3 = float(df["Low"].iloc[i - 2:i + 1].min()), float(df["High"].iloc[i - 2:i + 1].max())
    for p in _patterns_before(df, i, ticker):
        if p["name"] not in wanted or i - 1 - p["end"] > 8:
            continue
        lines = p["lines"]
        if p["name"] == "bull flag":
            lv = _line_at(lines[1], i)
            if c > lv >= pc - 0.1 * atr and _bull(df, i):
                return _sig(ticker, df, i, label, "long", low3 - 0.05 * atr, lv, ["broke out of a bull flag"])
        elif p["name"] == "bear flag" and cfg.get("allow_shorts"):
            lv = _line_at(lines[2], i)
            if c < lv <= pc + 0.1 * atr and _bear(df, i):
                return _sig(ticker, df, i, label, "short", high3 + 0.05 * atr, lv, ["broke down out of a bear flag"])
        elif p["name"] == "double bottom":
            neck = lines[1][1]
            if c > neck >= pc and _bull(df, i):
                return _sig(ticker, df, i, label, "long", low3 - 0.05 * atr, neck, [f"broke the double-bottom neckline {neck:.2f}"])
        elif p["name"] == "double top" and cfg.get("allow_shorts"):
            neck = lines[1][1]
            if c < neck <= pc and _bear(df, i):
                return _sig(ticker, df, i, label, "short", high3 + 0.05 * atr, neck, [f"broke the double-top neckline {neck:.2f}"])
        elif p["name"] == "ascending triangle":
            top = lines[0][1]
            if c > top >= pc and _bull(df, i):
                return _sig(ticker, df, i, label, "long", low3 - 0.05 * atr, top, [f"broke the triangle top {top:.2f}"])
        elif p["name"] == "descending triangle" and cfg.get("allow_shorts"):
            bot = lines[0][1]
            if c < bot <= pc and _bear(df, i):
                return _sig(ticker, df, i, label, "short", high3 + 0.05 * atr, bot, [f"broke the triangle bottom {bot:.2f}"])
        elif p["name"] == "head and shoulders" and cfg.get("allow_shorts"):
            neck = _line_at(lines[2], i)
            if c < neck <= pc + 0.1 * atr and _bear(df, i):
                return _sig(ticker, df, i, label, "short", high3 + 0.05 * atr, neck, ["broke the head-and-shoulders neckline"])
    return None


def flag_break(df, i, ticker, cfg):
    return _pattern_break(df, i, ticker, cfg, {"bull flag", "bear flag"}, "flag breakout")


def double_break(df, i, ticker, cfg):
    return _pattern_break(df, i, ticker, cfg, {"double top", "double bottom"}, "double top/bottom break")


def triangle_break(df, i, ticker, cfg):
    return _pattern_break(df, i, ticker, cfg, {"ascending triangle", "descending triangle"}, "triangle breakout")


def hs_break(df, i, ticker, cfg):
    return _pattern_break(df, i, ticker, cfg, {"head and shoulders"}, "head and shoulders break")


BOOK: list[Strategy] = [
    Strategy("opening-range breakout", "Toby Crabel, 'Day Trading with Short Term Price Patterns'",
             "trade the first break of the first 30 minutes' high or low", opening_range_breakout),
    Strategy("VWAP reclaim", "institutional / professional day-trader practice",
             "price crossing back over the volume-weighted average price shows who is in control", vwap_reclaim),
    Strategy("trend pullback (Holy Grail)", "Linda Bradford Raschke, 'Street Smarts'",
             "in a strong trend, buy the first pullback to the 20 EMA", holy_grail_pullback),
    Strategy("RSI-2 dip buy", "Larry Connors, 'Short Term Trading Strategies That Work'",
             "short sharp dips inside an uptrend tend to bounce", rsi2_reversion),
    Strategy("Bollinger squeeze breakout", "John Bollinger, 'Bollinger on Bollinger Bands'",
             "quiet periods are followed by big moves; trade the break out of the squeeze", bollinger_squeeze),
    Strategy("channel breakout (Turtle)", "Richard Dennis and the Turtle Traders (Donchian channels)",
             "new highs on heavy volume tend to keep going", donchian_breakout),
    Strategy("gap fade", "classic gap-fill trading (e.g. Linda Raschke, Mark Fisher)",
             "a gap that cannot extend in the first half hour often fills back", gap_fade),
    Strategy("inside-bar breakout", "price-action trading (Al Brooks, Nial Fuller)",
             "a pause bar inside the bar before it, then a break in the trend direction", inside_bar_breakout),
    Strategy("MACD trend cross", "Gerald Appel, MACD",
             "momentum turning back in the direction of the trend", macd_trend_cross),
    # popular community scripts on TradingView
    Strategy("SuperTrend flip", "TradingView: SuperTrend by KivancOzbilgic",
             "an ATR trailing line; trade when it flips from red to green or back", supertrend_flip),
    Strategy("Squeeze Momentum (LazyBear)", "TradingView: Squeeze Momentum Indicator by LazyBear (John Carter's TTM Squeeze)",
             "trade the first bar a volatility squeeze releases, in the momentum direction", squeeze_momentum),
    Strategy("WaveTrend (LazyBear)", "TradingView: WaveTrend Oscillator by LazyBear",
             "buy the cross up out of oversold, sell the cross down out of overbought", wavetrend_cross),
    Strategy("Williams VIX Fix bottom", "TradingView: CM_Williams_Vix_Fix by ChrisMoody (Larry Williams)",
             "a fear spike marks a likely low; buy when it fades", vix_fix_bottom),
    Strategy("Bollinger + RSI (ChartArt)", "TradingView: Bollinger + RSI Double Strategy by ChartArt",
             "buy back inside the lower band when RSI is oversold, and the mirror for shorts", bollinger_rsi),
    # chart patterns, as Gareth Soloway draws them
    Strategy("flag breakout", "classic chart pattern (Gareth Soloway, Thomas Bulkowski's Encyclopedia of Chart Patterns)",
             "after a sharp move and a tight pause, trade the break out of the flag", flag_break),
    Strategy("double top/bottom break", "classic chart pattern (Bulkowski)",
             "trade the break of the neckline after a double top or double bottom", double_break),
    Strategy("triangle breakout", "classic chart pattern (Bulkowski)",
             "flat top with higher lows breaks up; flat bottom with lower highs breaks down", triangle_break),
    Strategy("head and shoulders break", "classic chart pattern (Bulkowski)",
             "sell when price breaks the neckline of a head and shoulders", hs_break),
    # gold
    Strategy("overnight range breakout (gold)", "gold traders' Asian/London range breakout (MQL5 community, TradingView 'Gold Asia Session Breakout')",
             "mark gold's overnight range, trade the first clean break of it after the New York open", overnight_range_breakout),
    Strategy("overnight false break (gold)", "TradingView: 'XAUUSD Fake Breakout Reversal Strategy' by SunAlgo and 'Session Liquidity Reversion Strategy (Asia Range False Breakout)'",
             "when gold pokes past its overnight high or low and then closes back inside, trade back into the range", overnight_false_break),
]

NAMES = [s.name for s in BOOK]


def find_signals(df: pd.DataFrame, i: int, ticker: str, cfg: dict, only: set | None = None) -> list[Signal]:
    """All strategy-book signals on bar i."""
    out = []
    for s in BOOK:
        if only is not None and s.name not in only:
            continue
        try:
            sig = s.detect(df, i, ticker, cfg)
        except Exception:
            sig = None
        if sig is not None:
            out.append(sig)
    return out
