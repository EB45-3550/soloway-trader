#!/usr/bin/env python3
"""
Soloway-style swing trading program (paper trading by default).

Rules modelled on Gareth Soloway's publicly described approach:
  * Keep charts simple: obvious support/resistance, clean trendlines,
    20/50 moving averages, Fibonacci 38.2/50/61.8, RSI as a secondary filter.
  * Stack probabilities: a level + a confirming candle (+ confluence = "A-setup").
  * Setups:
      1. Break-and-back  - price breaks a level/trendline, comes back to "kiss" it, rejects.
      2. Double bottom/top with a negation (engulfing) candle.
      3. Range-edge fade into the mean (range midpoint).
  * Daily bias filter: longs only when bias is up, or range-bound at support (shorts vice versa).
  * Risk first: stop beyond structure, size = account risk / stop distance.
      0.5% risk normally, 1% on A-setups, max 1.5% new risk per day.
  * Management: take 50% off at 1R and move stop to breakeven, trail under swing lows,
    time stop if the trade hasn't moved +0.5R within 10 bars.
  * Discipline: three strikes (losses) per day and you're done; a setup that fails
    three times in a row in a month is benched until next month; journal everything.

Commands:
  python soloway_trader.py backtest            # test the rules on past data, with charts
  python soloway_trader.py scan                # look for today's setups, with charts
  python soloway_trader.py scan --execute      # also place the trades in the paper account
  python soloway_trader.py manage              # update open paper positions (stops, partials, exits)
  python soloway_trader.py status              # show account, positions and journal stats
  add --demo to any command to use built-in sample data (no internet needed)

This is an educational tool, not financial advice. It never trades real money unless you
switch it to a live Alpaca account yourself in config.json.
"""
from __future__ import annotations

import argparse
import json
import math
import zlib
import os
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
from collections import Counter
SKIPS: Counter = Counter()      # why setups were passed on (shown after a simulation)
DEFAULT_CONFIG = {
    "watchlist": ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "AMD", "TSLA"],
    "starting_cash": 25000,
    "history_days": 400,
    "allow_shorts": True,
    "risk_per_trade_pct": 0.5,
    "risk_a_setup_pct": 1.0,
    "max_daily_risk_pct": 1.5,
    "max_positions": 5,
    "max_position_pct": 25.0,
    "three_strikes_per_day": 3,
    "bench_after_consecutive_failures": 3,
    "partial_at_R": 1.0,
    "partial_fraction": 0.5,
    "time_stop_bars": 10,
    "time_stop_min_R": 0.5,
    "skip_days_before_earnings": 1,
    "learn_min_trades": 8,
    "broker": "paper",
    "alpaca": {
        "key_id": "",
        "secret_key": "",
        "base_url": "https://paper-api.alpaca.markets"
    },
    "intraday": {
        "bar_minutes": 5,
        "max_stop_pct": 0.5,
        "min_stop_pct": 0.15,
        "target_pct": 1.0,
        "daily_loss_limit_pct": 1.0,
        "max_positions": 4,
        "risk_per_trade_pct": 0.5,
        "risk_a_setup_pct": 0.5,
        "max_position_pct": 25.0,
        "max_daily_risk_pct": 3.0,
        "time_stop_bars": 12,
        "time_stop_min_R": 0.5,
        "slippage_pct": 0.02,
        "start_after": "09:45",
        "skip_midday_from": "11:30",
        "skip_midday_to": "14:30",
        "no_entries_after": "15:30",
        "flatten_at": "15:50"
    },
    "update_url": "https://github.com/EB45-3550/soloway-trader/archive/refs/heads/main.zip",
    "data_dir": "data",
    "charts_dir": "charts",
    "state_file": "paper_account.json",
    "journal_file": "journal.csv"
}


# ----------------------------------------------------------------------------- config / data

def load_config() -> dict:
    path = HERE / "config.json"
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if path.exists():
        user = json.loads(path.read_text())
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    else:
        path.write_text(json.dumps(DEFAULT_CONFIG, indent=2))
    for key in ("data_dir", "charts_dir"):
        (HERE / cfg[key]).mkdir(exist_ok=True)
    return cfg


def demo_data(ticker: str, n: int = 400) -> pd.DataFrame:
    """Synthetic but realistic-looking daily bars (trends, ranges, pullbacks)."""
    rng = np.random.default_rng(zlib.crc32(ticker.encode()))
    regimes = rng.choice([-0.0015, 0.0, 0.0012, 0.002], size=n // 40 + 1)
    drift = np.repeat(regimes, 40)[:n]
    rets = drift + rng.normal(0, 0.017, n)
    close = 100 * np.exp(np.cumsum(rets)) * rng.uniform(0.5, 3)
    open_ = close * (1 + rng.normal(0, 0.006, n))
    open_[1:] = np.where(rng.random(n - 1) < 0.85, close[:-1] * (1 + rng.normal(0, 0.004, n - 1)), open_[1:])
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.008, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.008, n)))
    vol = rng.integers(2_000_000, 20_000_000, n)
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=n)
    return pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close, "Volume": vol}, index=idx)


def get_data(ticker: str, cfg: dict, demo: bool) -> pd.DataFrame | None:
    if demo:
        return demo_data(ticker, cfg["history_days"])
    csv = HERE / cfg["data_dir"] / f"{ticker}.csv"
    try:
        import yfinance as yf
        df = yf.download(ticker, period=f"{int(cfg['history_days'] * 1.5)}d", interval="1d",
                         auto_adjust=True, progress=False, timeout=30)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        if len(df):
            df.to_csv(csv)
            return df.tail(cfg["history_days"])
    except ImportError:
        print("  (yfinance not installed - run: pip install yfinance)")
    except Exception as e:  # network or symbol problem
        print(f"  could not download {ticker}: {e}")
    if csv.exists():
        print(f"  using saved data for {ticker}")
        return pd.read_csv(csv, index_col=0, parse_dates=True).tail(cfg["history_days"])
    return None


def days_to_earnings(ticker: str, demo: bool) -> int | None:
    if demo:
        return None
    try:
        import yfinance as yf
        cal = yf.Ticker(ticker).calendar
        d = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if d:
            d0 = d[0] if isinstance(d, (list, tuple)) else d
            return (pd.Timestamp(d0).date() - date.today()).days
    except Exception:
        pass
    return None


# ----------------------------------------------------------------------------- indicators

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["SMA20"] = df["Close"].rolling(20).mean()
    df["SMA50"] = df["Close"].rolling(50).mean()
    prev = df["Close"].shift()
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - prev).abs(), (df["Low"] - prev).abs()], axis=1).max(axis=1)
    df["ATR"] = tr.rolling(14).mean()
    delta = df["Close"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    df["RSI"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    return df


def pivots(df: pd.DataFrame, k: int = 5, upto: int | None = None):
    """Confirmed swing highs/lows (need k bars on each side) using bars [0, upto)."""
    end = len(df) if upto is None else upto
    hi, lo = df["High"].values, df["Low"].values
    highs, lows = [], []
    for i in range(k, end - k):
        if hi[i] == hi[i - k:i + k + 1].max():
            highs.append((i, hi[i]))
        if lo[i] == lo[i - k:i + k + 1].min():
            lows.append((i, lo[i]))
    return highs, lows


def horizontal_levels(highs, lows, atr: float, last_i: int, lookback: int = 150):
    """Cluster swing points into obvious levels; keep ones touched at least twice."""
    pts = sorted(p for i, p in highs + lows if i >= last_i - lookback)
    levels, cluster = [], []
    for p in pts:
        if cluster and p - np.mean(cluster) > 0.6 * atr:
            if len(cluster) >= 2:
                levels.append((float(np.mean(cluster)), len(cluster)))
            cluster = []
        cluster.append(p)
    if len(cluster) >= 2:
        levels.append((float(np.mean(cluster)), len(cluster)))
    return levels


def trendline(points, kind: str):
    """Line through the last two swing points (rising lows for support, falling highs for resistance)."""
    if len(points) < 2:
        return None
    (i1, p1), (i2, p2) = points[-2], points[-1]
    if i2 == i1:
        return None
    slope = (p2 - p1) / (i2 - i1)
    if kind == "support" and slope <= 0:
        return None
    if kind == "resistance" and slope >= 0:
        return None
    return {"i1": i1, "p1": p1, "i2": i2, "p2": p2, "slope": slope, "kind": kind}


def line_at(tl, i):
    return tl["p1"] + tl["slope"] * (i - tl["i1"])


def fib_levels(highs, lows, last_i, lookback=120):
    hs = [(i, p) for i, p in highs if i >= last_i - lookback]
    ls = [(i, p) for i, p in lows if i >= last_i - lookback]
    if not hs or not ls:
        return {}
    hi_i, hi = max(hs, key=lambda x: x[1])
    lo_i, lo = min(ls, key=lambda x: x[1])
    rng = hi - lo
    if rng <= 0:
        return {}
    if lo_i < hi_i:   # swing up -> retracements down from the high
        return {r: hi - r * rng for r in (0.382, 0.5, 0.618)}
    return {r: lo + r * rng for r in (0.382, 0.5, 0.618)}


def daily_bias(row) -> str:
    if pd.isna(row["SMA50"]):
        return "range"
    if row["Close"] > row["SMA50"] and row["SMA20"] > row["SMA50"]:
        return "up"
    if row["Close"] < row["SMA50"] and row["SMA20"] < row["SMA50"]:
        return "down"
    return "range"


# ----------------------------------------------------------------------------- setups

@dataclass
class Signal:
    ticker: str
    date: str
    setup: str
    side: str            # long / short
    entry: float
    stop: float
    target: float
    level: float
    a_setup: bool
    reasons: list = field(default_factory=list)

    @property
    def risk_per_share(self):
        return abs(self.entry - self.stop)


def bullish_engulf(df, i):
    o, c, po, pc = df["Open"].iat[i], df["Close"].iat[i], df["Open"].iat[i - 1], df["Close"].iat[i - 1]
    return pc < po and c > o and c >= po and o <= pc


def bearish_engulf(df, i):
    o, c, po, pc = df["Open"].iat[i], df["Close"].iat[i], df["Open"].iat[i - 1], df["Close"].iat[i - 1]
    return pc > po and c < o and c <= po and o >= pc


def confluence(price, atr, row, fibs, levels):
    hits = []
    for name in ("SMA20", "SMA50"):
        if not pd.isna(row[name]) and abs(price - row[name]) <= 0.5 * atr:
            hits.append(f"near {name}")
    for r, f in fibs.items():
        if abs(price - f) <= 0.5 * atr:
            hits.append(f"Fib {r*100:.1f}%")
    strong = [lv for lv, n in levels if abs(price - lv) <= 0.5 * atr and n >= 3]
    if strong:
        hits.append("3+ touch level")
    return hits


def find_signal(df: pd.DataFrame, i: int, ticker: str, cfg: dict) -> Signal | None:
    """Look for a Soloway-style setup that triggers on bar i (decided at the close of bar i)."""
    if i < 60:
        return None
    row = df.iloc[i]
    atr = row["ATR"]
    if pd.isna(atr) or atr <= 0:
        return None
    highs, lows = pivots(df, 5, upto=i + 1)
    levels = horizontal_levels(highs, lows, atr, i)
    fibs = fib_levels(highs, lows, i)
    bias = daily_bias(row)
    o, h, l, c = row["Open"], row["High"], row["Low"], row["Close"]
    date_s = str(df.index[i].date())
    cands = []

    # ---- Setup 1: break-and-back (retest of a broken level / trendline)
    res_tl = trendline(highs, "resistance")
    sup_tl = trendline(lows, "support")
    lines = [(lv, "horizontal") for lv, _ in levels]
    if res_tl and res_tl["i2"] < i - 3:
        lines.append((line_at(res_tl, i), "down-trendline"))
    if sup_tl and sup_tl["i2"] < i - 3:
        lines.append((line_at(sup_tl, i), "up-trendline"))
    recent = df.iloc[i - 10:i]
    for lv, kind in lines:
        # long: closed above the line in the last 10 bars after being below it, now retests and holds
        was_below = (df["Close"].iloc[i - 25:i - 10] < lv).any()
        broke_up = (recent["Close"] > lv + 0.2 * atr).any()
        kissed = l <= lv + 0.25 * atr and l >= lv - 0.5 * atr
        if was_below and broke_up and kissed and c > lv and c > o and bias in ("up", "range"):
            stop = min(l, lv) - 0.25 * atr
            prior_highs = [p for _, p in highs if p > c + 0.5 * atr]
            tgt = min(prior_highs) if prior_highs else c + 2 * (c - stop)
            cands.append(Signal(ticker, date_s, "break-and-back", "long", c, stop, max(tgt, c + (c - stop)),
                                lv, False, [f"retest of broken {kind} {lv:.2f}", f"bias {bias}"]))
        if cfg["allow_shorts"]:
            was_above = (df["Close"].iloc[i - 25:i - 10] > lv).any()
            broke_dn = (recent["Close"] < lv - 0.2 * atr).any()
            kissed = h >= lv - 0.25 * atr and h <= lv + 0.5 * atr
            if was_above and broke_dn and kissed and c < lv and c < o and bias in ("down", "range"):
                stop = max(h, lv) + 0.25 * atr
                prior_lows = [p for _, p in lows if p < c - 0.5 * atr]
                tgt = max(prior_lows) if prior_lows else c - 2 * (stop - c)
                cands.append(Signal(ticker, date_s, "break-and-back", "short", c, stop, min(tgt, c - (stop - c)),
                                    lv, False, [f"retest of broken {kind} {lv:.2f}", f"bias {bias}"]))

    # ---- Setup 2: double bottom / top with negation candle
    past_lows = [(j, p) for j, p in lows if 10 <= i - j <= 60]
    for j, p in past_lows[-3:]:
        if abs(l - p) <= atr / 3 and c > p and bullish_engulf(df, i) and bias in ("up", "range"):
            stop = min(l, p) - 0.1 * atr
            mid_high = df["High"].iloc[j:i].max()
            tgt = (mid_high + p) / 2 if (mid_high + p) / 2 > c + (c - stop) else mid_high
            cands.append(Signal(ticker, date_s, "double-bottom", "long", c, stop, max(tgt, c + (c - stop)),
                                p, False, [f"retest of low {p:.2f} from {df.index[j].date()}", "bullish engulfing"]))
            break
    if cfg["allow_shorts"]:
        past_highs = [(j, p) for j, p in highs if 10 <= i - j <= 60]
        for j, p in past_highs[-3:]:
            if abs(h - p) <= atr / 3 and c < p and bearish_engulf(df, i) and bias in ("down", "range"):
                stop = max(h, p) + 0.1 * atr
                mid_low = df["Low"].iloc[j:i].min()
                cands.append(Signal(ticker, date_s, "double-top", "short", c, stop,
                                    min(mid_low, c - (stop - c)), p, False,
                                    [f"retest of high {p:.2f}", "bearish engulfing"]))
                break

    # ---- Setup 3: range-edge fade into the mean
    if bias == "range":
        win = df.iloc[i - 40:i]
        top, bot = win["High"].max(), win["Low"].min()
        width = top - bot
        touches_top = (win["High"] >= top - 0.1 * width).sum()
        touches_bot = (win["Low"] <= bot + 0.1 * width).sum()
        if width > 3 * atr and touches_top >= 3 and touches_bot >= 3:
            wick_dn = min(o, c) - l
            wick_up = h - max(o, c)
            span = h - l if h > l else 1e-9
            if l <= bot + 0.1 * width and c > bot and wick_dn / span > 0.5:
                stop = min(l, bot) - 0.25 * atr
                cands.append(Signal(ticker, date_s, "range-fade", "long", c, stop, (top + bot) / 2, bot, False,
                                    [f"range {bot:.2f}-{top:.2f}", "wick rejection at range low"]))
            if cfg["allow_shorts"] and h >= top - 0.1 * width and c < top and wick_up / span > 0.5:
                stop = max(h, top) + 0.25 * atr
                cands.append(Signal(ticker, date_s, "range-fade", "short", c, stop, (top + bot) / 2, top, False,
                                    [f"range {bot:.2f}-{top:.2f}", "wick rejection at range high"]))

    # ---- filters and A-setup grading
    good = []
    gaps = None
    for s in cands:
        rps = s.risk_per_share
        # Soloway: an unfilled gap is the first profit target
        if gaps is None:
            from news_outlook import unfilled_gaps
            gaps = unfilled_gaps(df.iloc[:i + 1], lookback=80)
        sg = 1 if s.side == "long" else -1
        fills = [g["fill"] for g in gaps if sg * (g["fill"] - s.entry) >= 1.5 * rps and sg * (s.target - g["fill"]) > 0]
        if fills:
            s.target = min(fills) if sg > 0 else max(fills)
            s.reasons.append(f"gap-fill target {s.target:.2f}")
        if rps <= 0 or rps > 3 * atr:
            SKIPS["pattern found, but stop would be too far from the level"] += 1
            continue
        reward = abs(s.target - s.entry) / rps
        min_payoff = 1.0 if s.setup == "range-fade" else 1.5
        if reward < min_payoff:
            SKIPS["pattern found, but not enough room to the next level"] += 1
            continue
        if s.side == "long" and row["RSI"] > 70:
            SKIPS["pattern found, but move already stretched (RSI over 70)"] += 1
            continue
        if s.side == "short" and row["RSI"] < 30:
            continue
        hits = confluence(s.level, atr, row, fibs, levels)
        s.a_setup = len(hits) >= 1
        s.reasons += hits + [f"reward {reward:.1f}R", f"RSI {row['RSI']:.0f}"]
        good.append(s)
    if not cands:
        SKIPS["no Soloway pattern on the chart"] += 1
    if not good:
        return None
    good.sort(key=lambda s: (s.a_setup, abs(s.target - s.entry) / s.risk_per_share), reverse=True)
    return good[0]


# ----------------------------------------------------------------------------- positions / risk

@dataclass
class Position:
    ticker: str
    setup: str
    side: str
    entry_date: str
    entry: float
    stop: float
    initial_stop: float
    target: float
    shares: int
    bars_held: int = 0
    partial_done: bool = False
    realized: float = 0.0
    a_setup: bool = False
    last_bar: str = ""
    mfe_R: float = 0.0
    mae_R: float = 0.0
    ctx: dict = field(default_factory=dict)

    @property
    def R(self):
        return abs(self.entry - self.initial_stop)

    def sign(self):
        return 1 if self.side == "long" else -1


class Discipline:
    """Three strikes per day; bench a setup after N consecutive failures in the same month."""

    def __init__(self, cfg, state=None):
        self.cfg = cfg
        s = state or {}
        self.strikes = s.get("strikes", {})          # date -> losses
        self.streak = s.get("streak", {})            # setup -> [month, consecutive losses]
        self.risk_today = s.get("risk_today", {})    # date -> risk % used

    def can_trade(self, day, setup, risk_pct):
        day = day[:10]
        if self.strikes.get(day, 0) >= self.cfg["three_strikes_per_day"]:
            return False, "three strikes today - done trading"
        month = day[:7]
        m, n = self.streak.get(setup, [month, 0])
        if m == month and n >= self.cfg["bench_after_consecutive_failures"]:
            return False, f"{setup} benched for {month} after {n} straight losses"
        if self.risk_today.get(day, 0) + risk_pct > self.cfg["max_daily_risk_pct"] + 1e-9:
            return False, "daily risk cap reached"
        return True, ""

    def record_entry(self, day, risk_pct):
        day = day[:10]
        self.risk_today[day] = self.risk_today.get(day, 0) + risk_pct

    def record_exit(self, day, setup, pnl):
        day = day[:10]
        month = day[:7]
        m, n = self.streak.get(setup, [month, 0])
        if m != month:
            n = 0
        if pnl < 0:
            self.strikes[day] = self.strikes.get(day, 0) + 1
            self.streak[setup] = [month, n + 1]
        else:
            self.streak[setup] = [month, 0]

    def to_dict(self):
        return {"strikes": self.strikes, "streak": self.streak, "risk_today": self.risk_today}


def qty_step(ticker: str) -> float:
    """Smallest amount it can trade: whole shares for stocks, 0.01 ounce for gold futures
    (one ounce of gold costs thousands, so whole units would be too coarse)."""
    return 0.01 if "=" in str(ticker) else 1


def round_qty(q: float, ticker: str):
    step = qty_step(ticker)
    if step >= 1:
        return int(math.floor(q))
    return round(math.floor(q / step + 1e-9) * step, 2) if q > 0 else 0


def size_position(sig: Signal, equity: float, cash: float, cfg) -> tuple[float, float]:
    risk_pct = cfg["risk_a_setup_pct"] if sig.a_setup else cfg["risk_per_trade_pct"]
    shares = equity * risk_pct / 100 / sig.risk_per_share
    max_by_value = equity * cfg["max_position_pct"] / 100 / sig.entry
    shares = max(0, min(shares, max_by_value, cash / sig.entry if sig.side == "long" else shares))
    return round_qty(shares, sig.ticker), risk_pct


def manage_bar(pos: Position, bar, df, i, cfg):
    """Apply one bar of management. Returns list of (shares, price, reason) exits."""
    exits = []
    sgn = pos.sign()
    o, h, l, c = bar["Open"], bar["High"], bar["Low"], bar["Close"]
    pos.bars_held += 1
    if pos.R:
        pos.mfe_R = max(pos.mfe_R, ((h - pos.entry) if sgn > 0 else (pos.entry - l)) / pos.R)
        pos.mae_R = max(pos.mae_R, ((pos.entry - l) if sgn > 0 else (h - pos.entry)) / pos.R)
    # stop hit (gap through stop fills at the open)
    hit = (l <= pos.stop) if sgn > 0 else (h >= pos.stop)
    if hit:
        px = min(o, pos.stop) if sgn > 0 else max(o, pos.stop)
        exits.append((pos.shares, px, "stop" if not pos.partial_done else "trail/breakeven stop"))
        return exits
    # partial at 1R, stop to breakeven
    one_r = pos.entry + sgn * cfg["partial_at_R"] * pos.R
    if not pos.partial_done and ((h >= one_r) if sgn > 0 else (l <= one_r)):
        n = max(qty_step(pos.ticker), round_qty(pos.shares * cfg["partial_fraction"], pos.ticker))
        if n < pos.shares - 1e-9:
            exits.append((n, one_r, "partial at 1R"))
        else:
            exits.append((n, one_r, "1R target"))
        pos.partial_done = True
        pos.stop = pos.entry
    # full target on the runner
    tgt_hit = (h >= pos.target) if sgn > 0 else (l <= pos.target)
    remaining = pos.shares - sum(e[0] for e in exits)
    if tgt_hit and remaining > 0 and pos.partial_done:
        # strong close beyond target -> hold the runner and trail; otherwise take it
        if not ((c > pos.target) if sgn > 0 else (c < pos.target)):
            exits.append((remaining, pos.target, "target"))
            return exits
    # trail under swing structure once +1R locked
    if pos.partial_done:
        _, lows = pivots(df, 2, upto=i + 1)
        highs, _ = pivots(df, 2, upto=i + 1)
        if sgn > 0 and lows:
            pos.stop = max(pos.stop, lows[-1][1] - 0.05 * bar["ATR"])
        elif sgn < 0 and highs:
            pos.stop = min(pos.stop, highs[-1][1] + 0.05 * bar["ATR"])
    # time stop: not +0.5R within N bars
    best = (df["High"].iloc[i - pos.bars_held + 1:i + 1].max() - pos.entry) if sgn > 0 else \
           (pos.entry - df["Low"].iloc[i - pos.bars_held + 1:i + 1].min())
    if not pos.partial_done and pos.bars_held >= cfg["time_stop_bars"] and best < cfg["time_stop_min_R"] * pos.R:
        if remaining > 0:
            exits.append((remaining, c, "time stop"))
    return exits


# ----------------------------------------------------------------------------- charts

def draw_candles(ax, df):
    x = np.arange(len(df))
    up = df["Close"] >= df["Open"]
    colors = np.where(up, "#1a9850", "#d73027")
    ax.vlines(x, df["Low"], df["High"], color=colors, linewidth=0.8)
    body_lo = np.minimum(df["Open"], df["Close"])
    body_h = (df["Close"] - df["Open"]).abs().replace(0, 1e-6)
    for xi, lo, bh, col in zip(x, body_lo, body_h, colors):
        ax.add_patch(Rectangle((xi - 0.35, lo), 0.7, bh, color=col, linewidth=0))
    return x


def chart(df: pd.DataFrame, ticker: str, out: Path, trades=None, signal: Signal | None = None,
          show_bars: int = 160, title_extra: str = "", patterns: bool = True, position=None,
          gaps: bool = True):
    d = df.tail(show_bars)
    off = len(df) - len(d)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(14, 8), sharex=True,
                                  gridspec_kw={"height_ratios": [4, 1]})
    x = draw_candles(ax, d)
    ax.plot(x, d["SMA20"], color="#2b83ba", lw=1.2, label="20 MA")
    ax.plot(x, d["SMA50"], color="#fdae61", lw=1.2, label="50 MA")
    if len(df) >= 200:
        ax.plot(x, df["Close"].rolling(200).mean().tail(len(d)), color="#7b3294", lw=1.4, label="200 MA")
    if gaps:
        # Soloway: unfilled gaps act like magnets and ceilings; shade them until filled
        try:
            from news_outlook import unfilled_gaps
            for g in unfilled_gaps(df, lookback=len(d)):
                gi = df.index.get_loc(g["date"]) - off
                lo, hi = sorted((g["fill"], g["edge"]))
                ax.add_patch(Rectangle((gi - 0.5, lo), len(d) - gi + 10, hi - lo, color="#fee08b", alpha=0.35, lw=0))
                ax.text(len(d) + 1, g["fill"], f"gap fill {g['fill']:.2f}", fontsize=7, color="#b8860b", va="center")
        except Exception:
            pass
    if patterns:
        try:
            import patterns as pt
            pt.draw(ax, d, off, pt.find_patterns(df, lookback=len(d)))
        except Exception:
            pass
    if position is not None:
        ax.axhline(position.entry, color="#08519c", lw=1.2, ls="-.", alpha=0.8)
        ax.axhline(position.stop, color="#d73027", lw=2)
        ax.axhline(position.target, color="#1a9850", lw=2)
        ax.text(len(d) + 1, position.entry, f"{'BUY' if position.side == 'long' else 'SHORT'} {position.entry:.2f}",
                color="#08519c", fontsize=8, va="center", fontweight="bold")
        ax.text(len(d) + 1, position.stop, f"stop {position.stop:.2f}", color="#d73027", fontsize=8, va="center")
        ax.text(len(d) + 1, position.target, f"target {position.target:.2f}", color="#1a9850", fontsize=8, va="center")
    last = len(df) - 1
    atr = df["ATR"].iat[-1]
    highs, lows = pivots(df, 5)
    for lv, n in horizontal_levels(highs, lows, atr, last):
        if d["Low"].min() * 0.97 <= lv <= d["High"].max() * 1.03:
            ax.axhline(lv, color="#636363", lw=0.8 + 0.3 * min(n, 4), ls="--", alpha=0.6)
            ax.text(x[-1] + 1, lv, f"{lv:.2f} ({n}x)", fontsize=7, va="center", color="#636363")
    for tl, col in ((trendline(lows, "support"), "#1a9850"), (trendline(highs, "resistance"), "#d73027")):
        if tl and tl["i1"] >= off:
            xs = np.array([tl["i1"], last]) - off
            ax.plot(xs, [tl["p1"], line_at(tl, last)], color=col, lw=1.4, alpha=0.8)
    for r, f in fib_levels(highs, lows, last).items():
        ax.axhline(f, color="#984ea3", lw=0.7, ls=":", alpha=0.7)
        ax.text(x[0], f, f"Fib {r*100:.1f}%", fontsize=7, color="#984ea3", va="bottom")
    intraday = is_intraday(d)
    keys = {bar_key(ts, intraday): k for k, ts in enumerate(d.index)}
    for t in trades or []:
        if t["entry_date"] in keys:
            xi = keys[t["entry_date"]]
            m = "^" if t["side"] == "long" else "v"
            ax.scatter(xi, t["entry"], marker=m, s=90, color="#08519c", zorder=5)
        if t.get("exit_date") in keys:
            xi = keys[t["exit_date"]]
            ax.scatter(xi, t["exit"], marker="x", s=70, color="#e6550d" if t["pnl"] < 0 else "#31a354", zorder=5)
    if signal:
        xi = x[-1]
        ax.scatter(xi, signal.entry, marker="^" if signal.side == "long" else "v", s=160, color="#08519c", zorder=6)
        ax.hlines(signal.stop, xi - 8, xi + 4, color="#d73027", lw=2)
        ax.hlines(signal.target, xi - 8, xi + 4, color="#1a9850", lw=2)
        ax.text(xi + 5, signal.stop, f"stop {signal.stop:.2f}", color="#d73027", fontsize=8, va="center")
        ax.text(xi + 5, signal.target, f"target {signal.target:.2f}", color="#1a9850", fontsize=8, va="center")
    ax.set_title(f"{ticker}  {title_extra}", loc="left", fontsize=12)
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=0.2)
    ax.set_xlim(-1, len(d) + 12)
    ax2.plot(x, d["RSI"], color="#525252", lw=1)
    ax2.axhline(70, color="#d73027", lw=0.7, ls="--")
    ax2.axhline(30, color="#1a9850", lw=0.7, ls="--")
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("RSI")
    ax2.grid(alpha=0.2)
    step = max(1, len(d) // 10)
    ax2.set_xticks(x[::step])
    ax2.set_xticklabels([ts.strftime("%a %H:%M" if intraday else "%b %d") for ts in d.index[::step]], fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


def is_intraday(df) -> bool:
    return len(df) > 1 and (df.index[1] - df.index[0]) < pd.Timedelta(hours=12)


def bar_key(ts, intraday: bool) -> str:
    return ts.strftime("%Y-%m-%d %H:%M") if intraday else str(ts.date())


def outlook_chart(df: pd.DataFrame, o: dict, out: Path, horizon: int = 5):
    """Daily candles + next-week range cone, key levels, unfilled gap targets, bull/bear cases."""
    d = df.tail(120)
    fig, ax = plt.subplots(figsize=(14, 7))
    x = draw_candles(ax, d)
    ax.plot(x, d["SMA20"], color="#2b83ba", lw=1.1, label="20 MA")
    ax.plot(x, d["SMA50"], color="#fdae61", lw=1.1, label="50 MA")
    x0, p = x[-1], o["price"]
    fx = np.arange(0, horizon + 1)
    for (lo, hi), a, lab in ((o["range95"], 0.12, "wide range (~95%)"), (o["range68"], 0.25, "likely range (~68%)")):
        frac = np.sqrt(fx / horizon)
        ax.fill_between(x0 + fx, p - (p - lo) * frac, p + (hi - p) * frac, color="#6a51a3", alpha=a, label=lab)
    ax.axhline(o["support"], color="#1a9850", lw=1.5, ls="--")
    ax.axhline(o["resistance"], color="#d73027", lw=1.5, ls="--")
    ax.text(x[0], o["support"], f" support {o['support']:.2f}", color="#1a9850", va="top", fontsize=9)
    ax.text(x[0], o["resistance"], f" resistance {o['resistance']:.2f}", color="#d73027", va="bottom", fontsize=9)
    for g in o["gaps"][-3:]:
        ax.axhline(g["fill"], color="#e6550d", lw=0.9, ls=":")
        ax.text(x0 + horizon + 0.5, g["fill"], f"gap fill {g['fill']:.2f}", color="#e6550d", fontsize=8, va="center")
    txt = (f"Lean: {o['lean']}   News: {o['news']['label']}\n"
           f"Bull: {o['bull_case']}\nBear: {o['bear_case']}")
    if o["warnings"]:
        txt += "\n! " + "\n! ".join(o["warnings"][:3])
    ax.text(0.01, 0.02, txt, transform=ax.transAxes, fontsize=9, va="bottom",
            bbox=dict(boxstyle="round", fc="white", ec="#bdbdbd", alpha=0.9))
    ax.set_xlim(-1, len(d) + horizon + 10)
    step = max(1, len(d) // 10)
    ax.set_xticks(x[::step])
    ax.set_xticklabels([ts.strftime("%b %d") for ts in d.index[::step]], fontsize=8)
    ax.set_title(f"{o['ticker']} outlook - next {horizon} trading days", loc="left", fontsize=12)
    ax.legend(loc="upper center", fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


def equity_chart(curve: pd.Series, trades: list, out: Path, title: str = "Paper account equity (backtest)"):
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(14, 5), gridspec_kw={"width_ratios": [2, 1]})
    ax.plot(curve.index, curve.values, color="#2b83ba", lw=1.6)
    ax.fill_between(curve.index, curve.values, curve.values.min(), color="#2b83ba", alpha=0.1)
    ax.set_title(title, loc="left")
    ax.grid(alpha=0.2)
    df = pd.DataFrame(trades)
    if len(df):
        by = df.groupby("setup")["R"].agg(["mean", "count"])
        ax2.barh(by.index, by["mean"], color=["#1a9850" if v > 0 else "#d73027" for v in by["mean"]])
        for k, (m, n) in enumerate(zip(by["mean"], by["count"])):
            ax2.text(m, k, f"  {m:+.2f}R  ({n} trades)", va="center", fontsize=9)
        ax2.axvline(0, color="#636363", lw=0.8)
    ax2.set_title("Average R per setup", loc="left")
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


# ----------------------------------------------------------------------------- journal

def journal_append(cfg, rows: list[dict]):
    if not rows:
        return
    path = HERE / cfg["journal_file"]
    df = pd.DataFrame(rows)
    df.to_csv(path, mode="a", header=not path.exists(), index=False)


def stats(trades: list[dict]) -> dict:
    if not trades:
        return {"trades": 0}
    df = pd.DataFrame(trades)
    wins = df[df["pnl"] > 0]
    losses = df[df["pnl"] <= 0]
    win_rate = len(wins) / len(df)
    avg_w = wins["R"].mean() if len(wins) else 0
    avg_l = -losses["R"].mean() if len(losses) else 0
    return {
        "trades": len(df),
        "win_rate": f"{win_rate:.0%}",
        "avg_win_R": round(avg_w, 2),
        "avg_loss_R": round(avg_l, 2),
        "expectancy_R": round(win_rate * avg_w - (1 - win_rate) * avg_l, 2),
        "total_pnl": round(df["pnl"].sum(), 2),
    }


# ----------------------------------------------------------------------------- backtest

def backtest(cfg, demo: bool):
    print("Backtesting Soloway rules on:", ", ".join(cfg["watchlist"]))
    data = {}
    for t in cfg["watchlist"]:
        df = get_data(t, cfg, demo)
        if df is not None and len(df) > 80:
            data[t] = add_indicators(df)
    if not data:
        print("No data. Install yfinance (pip install yfinance) or run with --demo.")
        return
    dates = sorted(set().union(*[set(df.index) for df in data.values()]))
    cash = equity = float(cfg["starting_cash"])
    disc = Discipline(cfg)
    open_pos: dict[str, Position] = {}
    trades, curve = [], {}

    def close(pos, shares, px, day, reason):
        nonlocal cash
        pnl = (px - pos.entry) * shares * pos.sign()
        cash += (px * shares) if pos.side == "long" else (pos.entry * shares + pnl)
        pos.realized += pnl
        pos.shares -= shares
        return pnl

    for day in dates:
        dstr = str(day.date())
        # manage open positions
        for t in list(open_pos):
            df = data[t]
            if day not in df.index:
                continue
            i = df.index.get_loc(day)
            pos = open_pos[t]
            last_reason, last_px = "", 0.0
            for shares, px, reason in manage_bar(pos, df.iloc[i], df, i, cfg):
                close(pos, shares, px, dstr, reason)
                last_reason, last_px = reason, px
            if pos.shares <= 1e-9:
                full_shares = trade_shares[t]
                R = pos.realized / (pos.R * full_shares) if pos.R and full_shares else 0
                trades.append({"ticker": t, "setup": pos.setup, "side": pos.side, "entry_date": pos.entry_date,
                               "entry": round(pos.entry, 2), "exit_date": dstr,
                               "exit": round(last_px, 2),
                               "shares": full_shares, "pnl": round(pos.realized, 2), "R": round(R, 2),
                               "exit_reason": last_reason, "a_setup": pos.a_setup})
                disc.record_exit(dstr, pos.setup, pos.realized)
                del open_pos[t]
        # mark to market
        mtm = cash
        for t, pos in open_pos.items():
            df = data[t]
            px = df["Close"].asof(day)
            mtm += px * pos.shares if pos.side == "long" else (pos.entry * pos.shares + (pos.entry - px) * pos.shares)
        equity = mtm
        curve[day] = equity
        # new signals at the close
        if len(open_pos) >= cfg["max_positions"]:
            continue
        for t, df in data.items():
            if t in open_pos or day not in df.index or len(open_pos) >= cfg["max_positions"]:
                continue
            i = df.index.get_loc(day)
            if i >= len(df) - 1:
                continue
            sig = find_signal(df, i, t, cfg)
            if not sig:
                continue
            shares, risk_pct = size_position(sig, equity, cash, cfg)
            ok, why = disc.can_trade(dstr, sig.setup, risk_pct)
            if not ok or shares <= 0:
                continue
            # fill at next bar's open; skip if it gapped past the stop
            nxt = df.iloc[i + 1]
            fill = nxt["Open"]
            if (sig.side == "long" and fill <= sig.stop) or (sig.side == "short" and fill >= sig.stop):
                continue
            cash -= fill * shares
            open_pos[t] = Position(t, sig.setup, sig.side, str(df.index[i + 1].date()), fill, sig.stop, sig.stop,
                                   sig.target, shares, a_setup=sig.a_setup)
            trade_shares[t] = shares
            disc.record_entry(dstr, risk_pct)

    st = stats(trades)
    charts = HERE / cfg["charts_dir"]
    curve_s = pd.Series(curve)
    equity_chart(curve_s, trades, charts / "backtest_equity.png")
    for t, df in data.items():
        tt = [x for x in trades if x["ticker"] == t]
        chart(df, t, charts / f"backtest_{t}.png", trades=tt, show_bars=250,
              title_extra=f"backtest - {len(tt)} trades, P&L {sum(x['pnl'] for x in tt):+,.0f}")
    pd.DataFrame(trades).to_csv(HERE / "backtest_trades.csv", index=False)
    print(f"\nStart ${cfg['starting_cash']:,.0f}  ->  End ${curve_s.iloc[-1]:,.0f}")
    for k, v in st.items():
        print(f"  {k:>13}: {v}")
    if trades:
        print("\nBy setup:")
        print(pd.DataFrame(trades).groupby("setup")["R"].agg(["count", "mean", "sum"]).round(2).to_string())
    print(f"\nCharts saved in {charts}/  |  trade list in backtest_trades.csv")


trade_shares: dict[str, int] = {}


# ----------------------------------------------------------------------------- paper / live account

class PaperBroker:
    def __init__(self, cfg):
        self.cfg = cfg
        self.path = HERE / cfg["state_file"]
        if self.path.exists():
            s = json.loads(self.path.read_text())
        else:
            s = {"cash": cfg["starting_cash"], "positions": {}, "discipline": {}, "closed": []}
        self.cash = s["cash"]
        self.positions = {k: Position(**v) for k, v in s["positions"].items()}
        self.full_shares = s.get("full_shares", {})
        self.disc = Discipline(cfg, s.get("discipline"))
        self.closed = s.get("closed", [])
        self.on_close = None
        self.deposits = s.get("deposits", [])
        if cfg.get("broker", "paper") == "paper" and cfg["state_file"] == "paper_account.json":
            self._top_ups()

    # pretend money added to the paper account (a deposit, not profit). Each one is applied once.
    TOP_UPS = [("2026-12-22 top-up to $100,000 (Erik)", 100000.0)]

    def _top_ups(self):
        done = {d["id"] for d in self.deposits}
        for tid, target in self.TOP_UPS:
            if tid in done:
                continue
            at_cost = self.cash + sum(p.entry * p.shares for p in self.positions.values())
            amount = round(target - at_cost, 2)
            if amount <= 0:
                continue
            self.cash += amount
            self.deposits.append({"id": tid, "date": datetime.now().strftime("%Y-%m-%d %H:%M"), "amount": amount})
            self.save()

    @property
    def start_value(self) -> float:
        """Starting money plus deposits, so results show only what trading made or lost."""
        return float(self.cfg["starting_cash"]) + sum(d["amount"] for d in self.deposits)

    def save(self):
        self.path.write_text(json.dumps({
            "cash": self.cash, "positions": {k: asdict(v) for k, v in self.positions.items()},
            "full_shares": self.full_shares, "discipline": self.disc.to_dict(), "closed": self.closed,
            "deposits": self.deposits,
        }, indent=2))

    def equity(self, prices: dict):
        eq = self.cash
        for t, p in self.positions.items():
            px = prices.get(t, p.entry)
            eq += px * p.shares if p.side == "long" else (p.entry * p.shares + (p.entry - px) * p.shares)
        return eq

    def buy(self, sig: Signal, shares: int, ctx: dict | None = None):
        self.cash -= sig.entry * shares
        self.positions[sig.ticker] = Position(sig.ticker, sig.setup, sig.side, sig.date, sig.entry, sig.stop,
                                              sig.stop, sig.target, shares, a_setup=sig.a_setup, ctx=ctx or {})
        self.full_shares[sig.ticker] = shares

    def sell(self, t, shares, px, day, reason):
        pos = self.positions[t]
        # exit costs too (slippage was only charged on the way in before 2026-12-23)
        slip = float(self.cfg.get("intraday", {}).get("slippage_pct", 0.02)) / 100
        px = px * (1 - slip * pos.sign())
        pnl = (px - pos.entry) * shares * pos.sign()
        self.cash += (px * shares) if pos.side == "long" else (pos.entry * shares + pnl)
        pos.realized += pnl
        pos.shares = round(pos.shares - shares, 6)
        if pos.shares <= 1e-9:
            full = self.full_shares.get(t, shares)
            rec = {"ticker": t, "setup": pos.setup, "side": pos.side, "entry_date": pos.entry_date,
                   "entry": round(pos.entry, 2), "exit_date": day, "exit": round(px, 2), "shares": full,
                   "pnl": round(pos.realized, 2), "R": round(pos.realized / (pos.R * full), 2) if pos.R else 0,
                   "exit_reason": reason, "a_setup": pos.a_setup, "bars_held": pos.bars_held,
                   "mfe_R": round(pos.mfe_R, 2), "mae_R": round(pos.mae_R, 2), "ctx": pos.ctx,
                   "exit_cost": True}
            if self.on_close:
                self.on_close(rec)
            self.closed.append(rec)
            row = {k: v for k, v in rec.items() if k != "ctx"}
            row["why_lost"] = "; ".join(rec.get("why_lost", []))
            journal_append(self.cfg, [row])
            self.disc.record_exit(day, pos.setup, pos.realized)
            del self.positions[t]
        return pnl


class AlpacaBroker(PaperBroker):
    """Sends bracket orders to Alpaca (paper account by default) and mirrors them locally."""

    def __init__(self, cfg):
        super().__init__(cfg)
        a = cfg["alpaca"]
        if not a["key_id"] or not a["secret_key"]:
            sys.exit("Add your Alpaca key_id and secret_key to config.json first.")
        self.base = a["base_url"].rstrip("/")
        self.h = {"APCA-API-KEY-ID": a["key_id"], "APCA-API-SECRET-KEY": a["secret_key"]}
        if "paper" not in self.base:
            print("!! WARNING: config points at a LIVE Alpaca account - real money. !!")
            if input("Type YES to continue: ").strip() != "YES":
                sys.exit("Stopped.")

    def _req(self, method, path, **kw):
        import requests
        r = requests.request(method, f"{self.base}{path}", headers=self.h, timeout=20, **kw)
        if r.status_code >= 300 and r.status_code != 404:
            print(f"  Alpaca {method} {path} -> {r.status_code} {r.text[:200]}")
        return r

    def _cancel_orders(self, sym):
        r = self._req("GET", "/v2/orders", params={"status": "open", "symbols": sym, "nested": "true"})
        if r.ok:
            for o in r.json():
                self._req("DELETE", f"/v2/orders/{o['id']}")

    def sync(self, prices, day):
        """If the broker's own stop/target already closed a position, record it here too."""
        r = self._req("GET", "/v2/positions")
        if not r.ok:
            return
        held = {p["symbol"] for p in r.json()}
        for t in list(self.positions):
            if t not in held:
                pos = self.positions[t]
                px = prices.get(t, pos.stop)
                print(f"  {t}: closed at the broker (its stop or target filled)")
                super().sell(t, pos.shares, px, day, "closed at broker (stop/target)")

    def update_stop(self, t):
        pos = self.positions[t]
        self._cancel_orders(t)
        self._req("POST", "/v2/orders", json={"symbol": t, "qty": pos.shares, "type": "stop",
                  "side": "sell" if pos.side == "long" else "buy", "time_in_force": "day",
                  "stop_price": round(pos.stop, 2)})

    def sell(self, t, shares, px, day, reason):
        pos = self.positions[t]
        self._cancel_orders(t)
        self._req("POST", "/v2/orders", json={"symbol": t, "qty": shares, "type": "market",
                  "side": "sell" if pos.side == "long" else "buy", "time_in_force": "day"})
        pnl = super().sell(t, shares, px, day, reason)
        if t in self.positions:              # still holding the runner -> put its stop back at the broker
            self.update_stop(t)
        return pnl

    def buy(self, sig: Signal, shares: int, ctx: dict | None = None):
        import requests
        order = {"symbol": sig.ticker, "qty": shares, "side": "buy" if sig.side == "long" else "sell",
                 "type": "market", "time_in_force": "day", "order_class": "bracket",
                 "take_profit": {"limit_price": round(sig.target, 2)},
                 "stop_loss": {"stop_price": round(sig.stop, 2)}}
        r = requests.post(f"{self.base}/v2/orders", json=order, headers=self.h, timeout=20)
        if r.status_code >= 300:
            print(f"  Alpaca rejected {sig.ticker}: {r.text}")
            return
        print(f"  Alpaca order sent: {r.json().get('id')}")
        super().buy(sig, shares, ctx)


def make_broker(cfg):
    return AlpacaBroker(cfg) if cfg["broker"] == "alpaca" else PaperBroker(cfg)


# ----------------------------------------------------------------------------- commands

def scan(cfg, demo: bool, execute: bool):
    broker = make_broker(cfg)
    today = str(date.today())
    charts = HERE / cfg["charts_dir"]
    prices, found = {}, []
    for t in cfg["watchlist"]:
        df = get_data(t, cfg, demo)
        if df is None or len(df) < 80:
            continue
        df = add_indicators(df)
        prices[t] = df["Close"].iat[-1]
        sig = find_signal(df, len(df) - 1, t, cfg)
        bias = daily_bias(df.iloc[-1])
        chart(df, t, charts / f"scan_{t}.png", signal=sig,
              title_extra=f"bias {bias}" + (f" | {sig.setup} {sig.side}" if sig else " | no setup"))
        if sig:
            dte = days_to_earnings(t, demo)
            if dte is not None and 0 <= dte <= cfg["skip_days_before_earnings"]:
                print(f"  {t}: {sig.setup} skipped - earnings in {dte} day(s)")
                continue
            found.append(sig)
    import news_outlook as no
    market = no.market_backdrop(get_data, add_indicators, cfg, demo)
    print("\nMarket backdrop: " + " | ".join(market["notes"]) + f"  -> risk {market['risk']}")
    equity = broker.equity(prices)
    print(f"\nAccount equity ${equity:,.2f}  cash ${broker.cash:,.2f}  open positions {len(broker.positions)}")
    if not found:
        print("No A/B setups today. Sitting on your hands is a position too.")
    for s in found:
        shares, risk_pct = size_position(s, equity, broker.cash, cfg)
        df = add_indicators(get_data(s.ticker, cfg, demo))
        o = outlook_for(s.ticker, df, cfg, demo, market)
        mult, why = no.size_multiplier(o, s.side)
        if mult < 1:
            shares = int(shares * mult)
            s.reasons.append(f"size x{mult:g} ({why})")
        s.reasons.append(f"news {o['news']['label']}")
        tag = "A-SETUP" if s.a_setup else "B-setup"
        print(f"\n{s.ticker}  {tag}  {s.setup} {s.side.upper()}")
        print(f"  entry ~{s.entry:.2f}  stop {s.stop:.2f}  target {s.target:.2f}  "
              f"risk/share {s.risk_per_share:.2f}  -> {shares} shares ({risk_pct}% risk)")
        print("  why: " + "; ".join(s.reasons))
        print(f"  chart: {charts / f'scan_{s.ticker}.png'}")
        if not execute:
            continue
        if s.ticker in broker.positions:
            print("  already in this stock - skipped")
            continue
        if len(broker.positions) >= cfg["max_positions"]:
            print("  max positions reached - skipped")
            continue
        ok, why = broker.disc.can_trade(today, s.setup, risk_pct)
        if not ok or shares <= 0:
            print(f"  not taken: {why or 'size is zero'}")
            continue
        broker.buy(s, shares)
        broker.disc.record_entry(today, risk_pct)
        print(f"  PLACED in {'Alpaca' if cfg['broker'] == 'alpaca' else 'paper'} account")
    broker.save()
    if found and not execute:
        print("\nRun again with --execute to place these in your paper account.")


def manage(cfg, demo: bool):
    broker = make_broker(cfg)
    if not broker.positions:
        print("No open positions.")
        return
    today = str(date.today())
    for t in list(broker.positions):
        df = get_data(t, cfg, demo)
        if df is None:
            continue
        df = add_indicators(df)
        pos = broker.positions[t]
        start = pos.last_bar or pos.entry_date
        new_bars = [k for k in range(len(df)) if str(df.index[k].date()) > start]
        closed = False
        for i in new_bars:          # catch up on every bar since we last looked
            day = str(df.index[i].date())
            for shares, px, reason in manage_bar(pos, df.iloc[i], df, i, cfg):
                pnl = broker.sell(t, shares, px, day, reason)
                print(f"{t}: {day} {reason} - {shares} shares @ {px:.2f}  P&L {pnl:+,.2f}")
            if t not in broker.positions:
                closed = True
                break
            pos.last_bar = day
        if not closed:
            print(f"{t}: holding {pos.shares} @ {pos.entry:.2f}, stop now {pos.stop:.2f}, target {pos.target:.2f}")
        chart(df, t, HERE / cfg["charts_dir"] / f"position_{t}.png",
              title_extra=f"open position - stop {pos.stop:.2f}")
    broker.save()
    if cfg["broker"] == "alpaca":
        print("Note: Alpaca bracket orders manage the broker-side stop/target; "
              "trailing changes here are tracked locally - update the stop in Alpaca if you want it there.")


def outlook_for(t, df, cfg, demo, market):
    import news_outlook as no
    highs, lows = pivots(df, 5)
    levels = horizontal_levels(highs, lows, df["ATR"].iat[-1], len(df) - 1)
    news = no.summarize_news(no.fetch_news(t, demo))
    return no.build_outlook(t, df, news, market, levels, days_to_earnings(t, demo), daily_bias(df.iloc[-1]))


def outlook(cfg, demo: bool):
    import news_outlook as no
    market = no.market_backdrop(get_data, add_indicators, cfg, demo)
    print("MARKET BACKDROP: " + " | ".join(market["notes"]) + f"  -> risk {market['risk']}")
    macro = no.summarize_news(no.fetch_macro_news(demo))
    print(f"WORLD NEWS tone: {macro['label']} ({macro['tone']:+.2f})  topics: {', '.join(macro['tags']) or 'none'}")
    for it in sorted(macro["items"], key=lambda x: abs(x["score"]), reverse=True)[:8]:
        print(f"    [{it['score']:+d}] {it['title'][:110]}")
    for t in cfg["watchlist"]:
        df = get_data(t, cfg, demo)
        if df is None or len(df) < 80:
            continue
        df = add_indicators(df)
        o = outlook_for(t, df, cfg, demo, market)
        no.print_outlook(o)
        outlook_chart(df, o, HERE / cfg["charts_dir"] / f"outlook_{t}.png")
    print(f"\nOutlook charts saved in {HERE / cfg['charts_dir']}/ (outlook_TICKER.png)")
    print("Reminder: these are ranges and if-then scenarios, not guarantees.")


def status(cfg):
    broker = make_broker(cfg)
    print(f"Cash ${broker.cash:,.2f}")
    for t, p in broker.positions.items():
        print(f"  {t} {p.side} {p.shares} @ {p.entry:.2f} stop {p.stop:.2f} target {p.target:.2f} ({p.setup})")
    st = stats(broker.closed)
    print("Journal:", st)
    if broker.closed:
        print(pd.DataFrame(broker.closed).groupby("setup")["R"].agg(["count", "mean"]).round(2).to_string())


def main():
    ap = argparse.ArgumentParser(description="Soloway-style trading program (paper trading by default)")
    ap.add_argument("command", choices=["update", "always-on", "autopilot", "simulate", "lessons", "outlook", "backtest", "scan", "manage", "status"])
    ap.add_argument("--days", type=int, default=10, help="simulate: how many recent trading days to replay")
    ap.add_argument("--once", action="store_true", help="autopilot: run a single cycle and exit")
    ap.add_argument("--sim", action="store_true", help="lessons: show what the simulation learned")
    ap.add_argument("--demo", action="store_true", help="use built-in sample data, no internet needed")
    ap.add_argument("--execute", action="store_true", help="place scan signals in the account")
    ap.add_argument("--tickers", help="comma-separated list to override the watchlist")
    args = ap.parse_args()
    cfg = load_config()
    if args.tickers:
        cfg["watchlist"] = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    {"backtest": lambda: backtest(cfg, args.demo),
     "scan": lambda: scan(cfg, args.demo, args.execute),
     "manage": lambda: manage(cfg, args.demo),
     "status": lambda: status(cfg),
     "outlook": lambda: outlook(cfg, args.demo),
     "always-on": lambda: __import__("always_on").run(cfg, args.demo),
     "update": lambda: print("Updated: " + (", ".join(__import__("self_update").check_and_update(cfg)) or "already up to date")),
     "lessons": lambda: __import__("learner").Learner(HERE / ("sim_lessons.json" if args.sim else "lessons.json"),
                                                      cfg).report(HERE / cfg["charts_dir"]),
     "autopilot": lambda: __import__("autopilot").run_live(cfg, args.demo, args.once),
     "simulate": lambda: __import__("autopilot").simulate(cfg, args.demo, args.days)}[args.command]()


if __name__ == "__main__":
    main()
