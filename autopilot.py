"""
Autopilot: trades by itself during market hours with quick in-and-out trades.

Every 5 minutes from 9:45 to 15:30 New York time it:
  1. Manages open trades: the stop is always on, half comes off at +1R with the stop moved
     to breakeven, then the stop trails under swing lows. Trades that go nowhere within an
     hour are closed (time stop).
  2. Looks for Soloway setups on the 5-minute chart (break-and-back, double bottom with
     negation candle, range fade), plus the strategies in the strategy book (strategies.py),
     only in the direction of the daily trend. New book strategies trade at quarter size
     until their practice record earns them normal size.
  3. Before entering, it checks the news and the market backdrop. It skips stocks with
     earnings in the window and halves size on high-impact or contrary news.

Protection (all in config.json -> "intraday"):
  * Every trade has a stop loss no wider than max_stop_pct (default 0.5% of the share price).
    If the chart needs a wider stop, the trade is skipped instead of widened.
  * Quick profit target: target_pct (default 1%) or 2x the risk, whichever is smaller.
  * Daily loss limit: if the account is down daily_loss_limit_pct (default 1%) on the day,
    it stops trading until tomorrow. It also stops after three losing trades in a day.
  * Everything is closed by 15:50, so nothing is held overnight and no overnight gap can
    jump past a stop.

Commands:
  python soloway_trader.py simulate --days 10   replay the last 10 trading days, with charts
  python soloway_trader.py autopilot            run live (paper account by default)
"""
from __future__ import annotations

import json

import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import soloway_trader as st
import news_outlook as no
import strategies as sb
from learner import Learner

ET = ZoneInfo("America/New_York")
LOG_FILE = None          # set by always-on mode so the live dashboard can show activity


# ----------------------------------------------------------------------------- intraday data

def demo_intraday(ticker: str, days: int, minutes: int = 5) -> pd.DataFrame:
    import zlib
    rng = np.random.default_rng(zlib.crc32(("i" + ticker).encode()))
    per_day = int(390 / minutes)
    sessions = pd.bdate_range(end=pd.Timestamp.now(tz=ET).normalize().tz_localize(None), periods=days)
    rows, idx, price = [], [], 100 * rng.uniform(0.5, 3)
    for d in sessions:
        price *= np.exp(rng.normal(0, 0.012))                       # overnight gap
        drift = rng.choice([-0.0003, 0, 0.0003])
        for k in range(per_day):
            o = price
            c = o * np.exp(drift + rng.normal(0, 0.0018))
            h = max(o, c) * (1 + abs(rng.normal(0, 0.0008)))
            l = min(o, c) * (1 - abs(rng.normal(0, 0.0008)))
            rows.append((o, h, l, c, int(rng.integers(5e4, 5e5))))
            idx.append(pd.Timestamp(d.date()).tz_localize(ET) + pd.Timedelta(hours=9, minutes=30 + k * minutes))
            price = c
    return pd.DataFrame(rows, columns=["Open", "High", "Low", "Close", "Volume"], index=pd.DatetimeIndex(idx))


def get_intraday(ticker: str, cfg: dict, demo: bool, days: int) -> pd.DataFrame | None:
    m = cfg["intraday"]["bar_minutes"]
    if demo:
        return demo_intraday(ticker, days, m)
    try:
        import yfinance as yf
        df = yf.download(ticker, period=f"{min(days, 59)}d", interval=f"{m}m", auto_adjust=True,
                         progress=False, prepost=False, timeout=30)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        df.index = df.index.tz_convert(ET)
        now = pd.Timestamp.now(tz=ET)
        df = df[df.index + pd.Timedelta(minutes=m) <= now]          # drop the bar still forming
        if "=" in ticker:
            # gold futures trade almost around the clock: keep only the US market hours,
            # so it is traded with exactly the same daily rhythm and rules as the stocks
            hm = df.index.strftime("%H:%M")
            regular = (hm >= "09:30") & (hm < "16:00") & (df.index.dayofweek < 5)
            # remember the overnight range (Asian + London sessions, 18:00 to 09:30 New York)
            # for each day, so the overnight-range breakout strategy can use it
            session = pd.Series((df.index + pd.Timedelta(hours=6)).date, index=df.index)
            night = df[~regular & (hm >= "18:00") | ~regular & (hm < "09:30")]
            rng = night.groupby(session[night.index]).agg(ON_High=("High", "max"), ON_Low=("Low", "min"),
                                                          ON_Bars=("High", "size"))
            df = df[regular].copy()
            sess = pd.Series(df.index.date, index=df.index)
            for col in ("ON_High", "ON_Low", "ON_Bars"):
                df[col] = sess.map(rng[col]).astype(float)
        return df if len(df) else None
    except Exception as e:
        print(f"  could not get {m}-minute data for {ticker}: {e}")
        return None


def get_intraday_many(tickers: list[str], cfg: dict, demo: bool, days: int) -> dict:
    """5-minute bars for many stocks in a few big downloads (much faster than one by one).
    Futures such as gold (GC=F) still go through get_intraday for their overnight range."""
    out = {}
    plain = [t for t in tickers if "=" not in t]
    for t in tickers:
        if "=" in t or demo:
            df = get_intraday(t, cfg, demo, days)
            if df is not None:
                out[t] = df
    if demo or not plain:
        return out
    m = cfg["intraday"]["bar_minutes"]
    now = pd.Timestamp.now(tz=ET)
    try:
        import yfinance as yf
    except Exception:
        return out
    for k in range(0, len(plain), 50):
        chunk = plain[k:k + 50]
        try:
            d = yf.download(chunk, period=f"{min(days, 59)}d", interval=f"{m}m", auto_adjust=True,
                            progress=False, prepost=False, group_by="ticker", threads=True, timeout=30)
        except Exception as e:
            print(f"  could not get {m}-minute data for {len(chunk)} stocks: {e}")
            continue
        for t in chunk:
            try:
                x = d[t] if isinstance(d.columns, pd.MultiIndex) else d
                x = x[["Open", "High", "Low", "Close", "Volume"]].dropna()
                if x.index.tz is None:
                    x.index = x.index.tz_localize("UTC")
                x.index = x.index.tz_convert(ET)
                x = x[x.index + pd.Timedelta(minutes=m) <= now]
                if len(x):
                    out[t] = x
            except Exception:
                continue
    return out


def get_daily_many(tickers: list[str], cfg: dict, demo: bool) -> dict:
    """Daily bars for many stocks at once (for the daily trend)."""
    if demo:
        return {}
    out = {}
    try:
        import yfinance as yf
        for k in range(0, len(tickers), 100):
            chunk = tickers[k:k + 100]
            d = yf.download(chunk, period="1y", interval="1d", auto_adjust=True, progress=False,
                            group_by="ticker", threads=True, timeout=30)
            for t in chunk:
                try:
                    x = d[t][["Open", "High", "Low", "Close", "Volume"]].dropna()
                    if len(x) > 60:
                        x.index = x.index.tz_localize(None) if x.index.tz is not None else x.index
                        out[t] = x
                except Exception:
                    continue
    except Exception as e:
        print(f"  could not get daily data: {e}")
    return out


def daily_from_intraday(df: pd.DataFrame) -> pd.DataFrame:
    d = df.resample("1D").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    d.index = d.index.tz_localize(None)
    return d


def fluctuation(df: pd.DataFrame, side: str) -> dict:
    """Describe how the price has been moving, so the learner can find which kinds of
    movement lead to winning or losing trades."""
    out = {}
    try:
        r = df.iloc[-1]
        price, atr = float(r["Close"]), float(r["ATR"])
        sgn = 1 if side == "long" else -1
        # how jumpy the stock is right now (5-minute range as % of price)
        vp = atr / price * 100
        out["swing"] = "calm" if vp < 0.12 else "normal" if vp < 0.3 else "wild"
        # the last 30 minutes: moving with the trade, against it, or flat
        if len(df) > 7:
            m = (price - float(df["Close"].iat[-7])) / atr * sgn if atr else 0
            out["last30"] = "with the trade" if m > 1.5 else "against the trade" if m < -1.5 else "flat"
        # volume on the signal bar compared with the last 20 bars
        v20 = float(df["Volume"].iloc[-21:-1].mean() or 0)
        if v20 > 0:
            vr = float(r["Volume"]) / v20
            out["volume"] = "heavy" if vr > 1.8 else "light" if vr < 0.6 else "normal"
        # today's opening gap versus yesterday's close, in the trade's direction
        day = df.index[-1].date()
        today = df[df.index.date == day]
        before = df[df.index.date < day]
        if len(today) and len(before):
            g = (float(today["Open"].iat[0]) / float(before["Close"].iat[-1]) - 1) * 100 * sgn
            out["gap"] = "gap with the trade" if g > 0.4 else "gap against the trade" if g < -0.4 else "no gap"
        # how far today has already moved from its open, in the trade's direction
        if len(today):
            d = (price / float(today["Open"].iat[0]) - 1) * 100 * sgn
            out["day_move"] = "day already moved our way" if d > 1 else "day moved against us" if d < -1 else "day flat"
        out["weekday"] = df.index[-1].strftime("%A")
    except Exception:
        pass
    return out


def hhmm(ts) -> str:
    return ts.strftime("%H:%M")


# ----------------------------------------------------------------------------- engine

class Autopilot:
    def __init__(self, cfg: dict, demo: bool, sim: bool = False, learn_file: str | None = None,
                 sim_name: str = "sim", only_strategies: set | None = None, practice_all: bool = False):
        self.cfg, self.demo, self.sim = cfg, demo, sim
        # practice_all: a practice account on live prices that takes every valid setup, even ones
        # the learner would skip or has retired, at quarter size, so it learns from many more trades
        self.practice_all = practice_all
        # None = Soloway setups plus the whole strategy book; a set = only those book strategies
        # (used to test a newly added strategy on days that were already studied)
        self.only_strategies = only_strategies
        self.entry_tickers: set | None = None     # if set, new trades only in these markets
        self.icfg = {**cfg, **cfg["intraday"]}
        self.charts = st.HERE / cfg["charts_dir"]
        if sim:
            simcfg = dict(cfg, state_file=f"{sim_name}_account.json", journal_file=f"{sim_name}_journal.csv")
            for f in (simcfg["state_file"], simcfg["journal_file"]):
                (st.HERE / f).unlink(missing_ok=True)
            self.broker = st.PaperBroker(simcfg)
        else:
            self.broker = st.make_broker(cfg)
        self.day = None
        self.day_start_equity = None
        self.blocked: dict[str, str] = {}
        self.mult: dict[str, float] = {}
        self.daily_bias: dict[str, str] = {}
        self.halted = ""
        self.curve: dict = {}
        self.daily_frames: dict = {}
        self.news_label: dict[str, str] = {}
        self.market_risk = "normal"
        self.learner = Learner(st.HERE / (learn_file or ("sim_lessons.json" if sim else "lessons.json")), cfg)
        # simulations keep adding to what earlier simulations learned (delete sim_lessons.json to start fresh)
        self.broker.on_close = self._closed
        self._now = None
        self.passed: dict = {}                    # today's passed-over setups, per market (live only)

    def _skip(self, t, why):
        st.SKIPS[why] += 1
        if not self.sim:
            d = self.passed.setdefault(t, {})
            d[why] = d.get(why, 0) + 1

    def _closed(self, rec):
        msg = self.learner.record(rec)
        if not self.sim:
            self.learner.flush()                 # live trades: learn and save right away
        rec["why_lost"] = self.learner.state["trades"][-1].get("why_lost", [])
        if self.practice_all and self._now is not None:
            self._save_practice_today(rec)
        if msg and self._now is not None:
            self.log(self._now, f"{rec['ticker']}: {msg}")

    def _save_practice_today(self, rec=None):
        """Keep today's practice trades in a small file right away, so the daily scorecard
        counts them all (the big lessons file only saves every 20 practice trades)."""
        day = f"{self._now:%Y-%m-%d}"
        rows = [{"day": day, "R": x.get("R", 0), "pnl": x.get("pnl", 0), "ticker": x.get("ticker"),
                 "setup": x.get("setup"), "exit_date": x.get("exit_date"),
                 "stop_pct": (x.get("ctx") or {}).get("stop_pct")}
                for x in self.broker.closed + ([rec] if rec is not None and rec not in self.broker.closed else [])
                if str(x.get("exit_date", "")).startswith(day)]
        # trades closed earlier today before a restart (the practice account starts fresh on restart)
        rows = [r for r in getattr(self, "earlier_today", []) if r.get("day") == day] + rows
        try:
            (st.HERE / "practice_today.json").write_text(json.dumps({"date": day, "closed": rows}, default=str))
        except Exception:
            pass

    def log(self, ts, msg):
        line = f"[{ts:%Y-%m-%d %H:%M}] {'PRACTICE ' if self.sim else ''}{msg}"
        print(line)
        if LOG_FILE:
            try:
                with open(LOG_FILE, "a") as f:
                    f.write(line + "\n")
            except Exception:
                pass

    # ----- start of each day: trend, news, market backdrop
    def prepare_day(self, ts, frames):
        self.day = ts.date()
        self.passed = {}
        self.halted = ""
        self.blocked, self.mult, self.daily_bias = {}, {}, {}
        prices = {t: df["Close"].iat[-1] for t, df in frames.items()}
        self.day_start_equity = self.broker.equity(prices)
        if not self.sim:
            self.log(ts, f"--- New trading day. Account ${self.day_start_equity:,.2f} ---")
        live_news = not self.sim or self.demo
        market = {"spy": "unknown", "risk": "normal", "notes": [], "vix": None}
        if live_news:
            try:
                market = no.market_backdrop(st.get_data, st.add_indicators, self.cfg, self.demo)
            except Exception:
                pass
        elif "SPY" in self.daily_frames:
            spy = self.daily_frames["SPY"]
            spy = st.add_indicators(spy[spy.index < pd.Timestamp(self.day)])
            if len(spy) > 50:
                market["spy"] = {"up": "uptrend", "down": "downtrend"}.get(st.daily_bias(spy.iloc[-1]), "mixed")
                market["risk"] = "high" if market["spy"] == "downtrend" else "normal"
        self.market_risk = market["risk"]
        if market["notes"]:
            self.log(ts, "Market: " + " | ".join(market["notes"]) + f" -> risk {market['risk']}")
        for t in frames:
            daily = self.daily_frames.get(t)
            if daily is None:
                continue
            daily = st.add_indicators(daily[daily.index < pd.Timestamp(self.day)])
            if len(daily) < 30:
                self.daily_bias[t] = "range"
                continue
            self.daily_bias[t] = st.daily_bias(daily.iloc[-1])
            mult = 0.5 if market["risk"] == "high" else 1.0
            if live_news:
                try:
                    o = st.outlook_for(t, daily, self.cfg, self.demo, market)
                    m2, why = no.size_multiplier(o, "long")
                    self.news_label[t] = "high-impact" if o["news"]["high_impact"] else o["news"]["label"]
                    if m2 == 0:
                        self.blocked[t] = why
                    mult *= m2 if m2 else 1
                    if why:
                        self.log(ts, f"{t}: news check -> {why}")
                except Exception as e:
                    self.log(ts, f"{t}: news check failed ({e}); trading at half size")
                    mult *= 0.5
            self.mult[t] = mult
        if self.blocked:
            self.log(ts, "Not trading today: " + ", ".join(f"{t} ({w})" for t, w in self.blocked.items()))

    def today_pnl(self, prices):
        return self.broker.equity(prices) - (self.day_start_equity or self.broker.equity(prices))

    # ----- one 5-minute cycle
    def on_bar(self, now, frames: dict[str, pd.DataFrame]):
        if not frames:
            return
        self._now = now
        if self.day != now.date():
            if self.day is not None:
                self.end_of_day(now)
            self.prepare_day(now, frames)
        prices = {t: df["Close"].iat[-1] for t, df in frames.items()}
        if hasattr(self.broker, "sync"):
            self.broker.sync(prices, now.strftime("%Y-%m-%d %H:%M"))
        self.manage(frames)
        clock = hhmm(now)
        if clock >= self.icfg["flatten_at"]:
            self.flatten(now, prices, "end of day - no overnight risk")
            return
        self.curve[now] = self.broker.equity(prices)
        if self.halted:
            return
        pnl = self.today_pnl(prices)
        limit = self.day_start_equity * self.icfg["daily_loss_limit_pct"] / 100
        if pnl <= -limit:
            self.halted = f"daily loss limit hit ({pnl:,.2f})"
            self.log(now, f"STOP: {self.halted}. Closing everything, no more trades today.")
            self.flatten(now, prices, "daily loss limit")
            return
        if clock < self.icfg["start_after"] or clock >= self.icfg["no_entries_after"]:
            return
        if self.icfg.get("skip_midday_from", "99") <= clock < self.icfg.get("skip_midday_to", "00"):
            return                                   # Verified Investing: midday chop, skip new entries
        self.look_for_entries(now, frames, prices)
        self.broker.save()

    def manage(self, frames):
        for t in list(self.broker.positions):
            df = frames.get(t)
            if df is None:
                continue
            pos = self.broker.positions[t]
            for i in range(len(df)):
                key = df.index[i].strftime("%Y-%m-%d %H:%M")
                if key <= pos.last_bar:
                    continue
                self._now = df.index[i]
                old_stop = pos.stop
                for shares, px, reason in st.manage_bar(pos, df.iloc[i], df, i, self.icfg):
                    pnl = self.broker.sell(t, shares, px, key, reason)
                    self.log(df.index[i], f"{t}: {reason} - sold {shares} @ {px:.2f}  P&L {pnl:+,.2f}")
                if t not in self.broker.positions:
                    break
                if pos.stop != old_stop and hasattr(self.broker, "update_stop"):
                    self.broker.update_stop(t)
                pos.last_bar = key

    def look_for_entries(self, now, frames, prices):
        ic = self.icfg
        if len(self.broker.positions) >= ic["max_positions"]:
            return
        equity = self.broker.equity(prices)
        for t, df in frames.items():
            if t in self.broker.positions or t in self.blocked or len(self.broker.positions) >= ic["max_positions"]:
                continue
            if self.entry_tickers is not None and t not in self.entry_tickers:
                continue
            if df.index[-1].date() != now.date():
                continue
            i = len(df) - 1
            cands = []
            if self.only_strategies is None:
                sig = st.find_signal(df, i, t, ic)
                if sig:
                    cands.append(sig)
            # the strategy book: ideas from many other traders, each with its own track record
            cands += sb.find_signals(df, i, t, ic, only=self.only_strategies)
            for sig in cands:
                res = self._try_entry(now, t, df, sig, equity)
                if res == "halt":
                    return
                if res == "entered":
                    break

    def _try_entry(self, now, t, df, sig, equity) -> str:
        ic = self.icfg
        bias = self.daily_bias.get(t, "range")
        if (sig.side == "long" and bias == "down") or (sig.side == "short" and bias == "up"):
            self._skip(t, "setup found, but it went against the daily trend")
            return "skip"
        # --- hard stop-loss cap: never wider than max_stop_pct of the price
        sgn = 1 if sig.side == "long" else -1
        slip = sig.entry * ic["slippage_pct"] / 100
        sig.entry += sgn * slip
        stop_pct = abs(sig.entry - sig.stop) / sig.entry * 100
        if stop_pct > ic["max_stop_pct"]:
            self._skip(t, f"setup found, but it needed a stop wider than your {ic['max_stop_pct']}% cap")
            return "skip"                               # chart needs a wider stop -> pass, don't widen
        min_stop = max(self.learner.min_stop_pct(ic["min_stop_pct"]), ic.get("min_stop_floor", 0))
        if stop_pct < min_stop:
            sig.stop = sig.entry * (1 - sgn * min_stop / 100)
        R = abs(sig.entry - sig.stop)
        quick = min(sig.entry * ic["target_pct"] / 100, 2 * R)
        sig.target = sig.entry + sgn * quick
        if quick < 2 * R * 0.999:
            self._skip(t, "setup found, but couldn't aim for 2x the risk")
            return "skip"                               # Verified Investing: minimum 2:1 reward-to-risk
        # Soloway: an unfilled gap above acts as overhead resistance - don't buy right under it
        blockers = [g["fill"] for g in no.unfilled_gaps(df, lookback=200)
                    if 0 < sgn * (g["fill"] - sig.entry) < sgn * (sig.target - sig.entry)]
        if blockers:
            self._skip(t, "setup found, but an unfilled gap sat in the way (ceiling)")
            return "skip"
        row = df.iloc[-1]
        ctx = {"ticker": t, "setup": sig.setup, "side": sig.side, "a_setup": sig.a_setup,
               "time": hhmm(df.index[-1]), "bias": bias, "rsi": round(float(row["RSI"]), 1),
               "market": self.market_risk, "news": self.news_label.get(t, "none"),
               "stop_pct": round(abs(sig.entry - sig.stop) / sig.entry * 100, 3),
               "dist_atr": round(abs(sig.entry - sig.level) / row["ATR"], 2) if row["ATR"] else 0,
               **fluctuation(df, sig.side)}
        if self.practice_all:
            ctx["acct"] = "practice"                 # practice account on live prices
        elif not self.sim:
            ctx["acct"] = "main"
        try:
            import patterns as pt
            pats = pt.active_patterns(df)
            if pats:
                ctx["pattern"] = ", ".join(pats)       # chart patterns on screen at entry
        except Exception:
            pass
        lmult, lwhy = self.learner.adjust(ctx)
        if lmult == 0 and self.practice_all:
            lmult, lwhy = 0.25, ""                  # practice account: try it anyway, to keep learning
        if lmult == 0:
            self._skip(t, f"setup found, but skipped: {lwhy}" if lwhy else "setup found, but it learned to skip this situation")
            return "skip"
        # the practice account isn't limited by cash: every setup gets traded and scored
        cash = float("inf") if self.practice_all else self.broker.cash
        shares, risk_pct = st.size_position(sig, equity, cash, ic)
        shares = st.round_qty(shares * self.mult.get(t, 1.0) * lmult, t)
        if shares <= 0 and self.practice_all:
            shares = st.qty_step(t)                  # at least the smallest amount, so it still counts
        if shares <= 0:
            self._skip(t, "setup found, but position size came out to zero shares")
            return "skip"
        actual_risk = shares * R / equity * 100
        ok, why = self.broker.disc.can_trade(str(now.date()), sig.setup, actual_risk)
        if not ok:
            self._skip(t, f"setup found, but the daily discipline rules said no ({why})")
            if "three strikes" in why:
                self.halted = why
                self.log(now, f"STOP: {why}")
                return "halt"
            return "skip"
        sig.date = now.strftime("%Y-%m-%d %H:%M")
        self.broker.buy(sig, shares, ctx)
        if lwhy:
            self.log(now, f"{t}: {lwhy}")
        if t not in self.broker.positions:
            return "skip"
        self.broker.positions[t].last_bar = df.index[-1].strftime("%Y-%m-%d %H:%M")
        self.broker.disc.record_entry(str(now.date()), actual_risk)
        self.log(now, f"{t}: {'BUY' if sig.side == 'long' else 'SELL SHORT'} {shares} @ {sig.entry:.2f} ({sig.setup}{', A-setup' if sig.a_setup else ''})  "
                      f"stop {sig.stop:.2f} (-{abs(sig.entry - sig.stop) / sig.entry * 100:.2f}%)  "
                      f"target {sig.target:.2f} (+{quick / sig.entry * 100:.2f}%)  "
                      f"max loss ${shares * R:,.2f} = {actual_risk:.2f}% of account")
        return "entered"

    def flatten(self, now, prices, reason):
        for t in list(self.broker.positions):
            pos = self.broker.positions[t]
            n = pos.shares
            pnl = self.broker.sell(t, n, prices[t], now.strftime("%Y-%m-%d %H:%M"), reason)
            self.log(now, f"{t}: {reason} - closed {n} @ {prices[t]:.2f}  P&L {pnl:+,.2f}")
        self.broker.save()

    def end_of_day(self, now, frames=None):
        if getattr(self.learner, "_pending", 0):
            self.learner.flush()
        day = str(self.day)
        todays = [x for x in self.broker.closed if x["exit_date"].startswith(day)]
        pnl = sum(x["pnl"] for x in todays)
        if todays or not self.sim:
            self.log(now, f"=== Day {day} done: {len(todays)} trades, P&L {pnl:+,.2f}, "
                          f"account ${self.broker.cash:,.2f} ===")
        if frames:
            for t in {x["ticker"] for x in todays}:
                df = frames[t]
                d = df[df.index.date == self.day]
                if len(d):
                    full = df.loc[:d.index[-1]].tail(len(d) + 40)
                    st.chart(full, t, self.charts / f"day_{day}_{t}.png",
                             trades=[x for x in todays if x["ticker"] == t], show_bars=len(full),
                             title_extra=f"{day} 5-min - P&L {sum(x['pnl'] for x in todays if x['ticker'] == t):+,.2f}")
        self.broker.save()


# ----------------------------------------------------------------------------- simulate

def simulate(cfg, demo: bool, days: int):
    print(f"Replaying the last {days} trading days bar by bar with the autopilot rules "
          f"(stop <= {cfg['intraday']['max_stop_pct']}%, target {cfg['intraday']['target_pct']}%, "
          f"daily loss limit {cfg['intraday']['daily_loss_limit_pct']}%).")
    if not demo:
        print("News can't be replayed for past days, so the simulation uses charts and trend only.")
    ap = Autopilot(cfg, demo, sim=True)
    warm = 6
    frames = {}
    for t in cfg["watchlist"]:
        df = get_intraday(t, cfg, demo, days + warm + (60 if demo else 0))
        if df is None or len(df) < 200:
            continue
        frames[t] = st.add_indicators(df)
        ap.daily_frames[t] = daily_from_intraday(df) if demo else ((lambda d: d if d is not None else daily_from_intraday(df))(st.get_data(t, cfg, False)))
    if not demo and "SPY" not in ap.daily_frames:
        spy = st.get_data("SPY", cfg, False)
        if spy is not None:
            ap.daily_frames["SPY"] = spy
    if not frames:
        print("No intraday data. Install yfinance (pip install yfinance) or add --demo.")
        return
    sessions = sorted({ts.date() for df in frames.values() for ts in df.index})[-days:]
    stamps = sorted({ts for df in frames.values() for ts in df.index if ts.date() in sessions})
    prev_day = None
    for ts in stamps:
        if prev_day and ts.date() != prev_day:
            ap.end_of_day(ts, frames)
            ap.day = None
        cur = {}
        for t, df in frames.items():
            if ts in df.index:
                cur[t] = df.loc[:ts].tail(300)
        ap.day = ap.day if ap.day == ts.date() else ap.day
        ap.on_bar(ts, cur)
        prev_day = ts.date()
    ap.end_of_day(stamps[-1], frames)

    trades = ap.broker.closed
    s = st.stats(trades)
    if st.SKIPS:
        print("\nWhy it passed on setups (count of 5-minute checks):")
        for why, n in st.SKIPS.most_common():
            print(f"  {n:>6}  {why}")
    for t in frames:
        print(f"  {t}: daily trend during the test ended as '{ap.daily_bias.get(t, '?')}'")
    start = cfg["starting_cash"]
    print(f"\nStart ${start:,.0f} -> End ${ap.broker.cash:,.2f}  ({(ap.broker.cash / start - 1) * 100:+.2f}%)")
    for k, v in s.items():
        print(f"  {k:>13}: {v}")
    if trades:
        tdf = pd.DataFrame(trades)
        worst = tdf["pnl"].min()
        print(f"  worst trade: {worst:+,.2f} ({worst / start * 100:+.2f}% of account)")
        days_pnl = tdf.groupby(tdf["exit_date"].str[:10])["pnl"].sum()
        print(f"  worst day:   {days_pnl.min():+,.2f} ({days_pnl.min() / start * 100:+.2f}% of account)")
        print("\nBy exit reason:\n" + tdf.groupby("exit_reason")["pnl"].agg(["count", "sum"]).round(2).to_string())
    curve = pd.Series(ap.curve).sort_index()
    if len(curve):
        curve.index = curve.index.tz_localize(None)
        st.equity_chart(curve, trades, ap.charts / "simulation_equity.png",
                        title=f"Autopilot simulation - last {days} trading days (5-min bars)")
    print(f"\nCharts: {ap.charts}/simulation_equity.png and day_DATE_TICKER.png for each day traded")
    print("Trade list: sim_journal.csv")
    print("\n" + "-" * 60)
    ap.learner.report(ap.charts)


# ----------------------------------------------------------------------------- live loop

def run_live(cfg, demo: bool, once: bool):
    ic = cfg["intraday"]
    print("AUTOPILOT starting - " + ("Alpaca account" if cfg["broker"] == "alpaca" else "paper account (pretend money)"))
    print(f"  stop loss <= {ic['max_stop_pct']}% per trade | quick target {ic['target_pct']}% | "
          f"stops for the day at -{ic['daily_loss_limit_pct']}% | flat by {ic['flatten_at']} ET")
    print("  Leave this window open. Press Ctrl+C to stop (open paper trades stay saved).")
    ap = Autopilot(cfg, demo)
    for t in cfg["watchlist"] + ["SPY"]:
        df = st.get_data(t, cfg, demo)
        if df is not None:
            ap.daily_frames[t] = df
    m = ic["bar_minutes"]
    done_day = None
    while True:
        now = datetime.now(ET)
        open_ = now.weekday() < 5 and "09:30" <= now.strftime("%H:%M") < "16:00"
        if open_ or once:
            frames = {}
            for t in cfg["watchlist"]:
                df = get_intraday(t, cfg, demo, 5)
                if df is not None and len(df) > 80:
                    frames[t] = st.add_indicators(df).tail(300)
            ts = pd.Timestamp(now) if not demo else max(df.index[-1] for df in frames.values())
            try:
                ap.on_bar(ts, frames)
            except Exception as e:
                ap.log(ts, f"error this cycle, will retry next bar: {e}")
            ap.broker.save()
        elif ap.day is not None and done_day != ap.day and now.strftime("%H:%M") >= "16:00":
            ap.end_of_day(pd.Timestamp(now), None)
            done_day = ap.day
        if once:
            break
        nxt = (now + timedelta(minutes=m - now.minute % m)).replace(second=20, microsecond=0)
        time.sleep(max(5, (nxt - datetime.now(ET)).total_seconds()))
