"""
Always-on mode: start it once and leave it running, day and night.

  * Market hours (9:30-16:00 New York, weekdays): paper trades live with the autopilot rules.
  * All other times: studies past 5-minute charts of many stocks it hasn't studied yet,
    trading them on paper bar by bar, so it learns from far more trades than live alone.
    Each stock-day is studied only once, so it never learns the same lesson twice.
    Every evening it adds the day that just finished.
  * Strategy lab: when a new strategy is added to the strategy book (strategies.py), it is
    first tested on the days already studied, so it builds a track record quickly.
  * Live trading and studying share one memory of lessons, so what it learns at night
    is used the next morning.
  * It writes REPORT.txt in this folder after every study batch and every trading day:
    how live trading is going, how studying is going, and what it has learned.
    To show Claude, drag REPORT.txt into the chat.

Your safety rules never change: stop at most max_stop_pct (main account 1% from 2027-01-01, Erik), daily loss limit 1%,
everything closed by 15:50, paper money unless you switch to a live broker yourself.
"""
from __future__ import annotations

import contextlib
import io
import json
import time
import traceback
from datetime import datetime, timedelta

import pandas as pd

import soloway_trader as st
import autopilot as apm
import strategies as sb
from autopilot import Autopilot, ET, get_intraday, get_intraday_many, get_daily_many
import dashboard
import watchdog
from sp500 import SP500

STUDY_UNIVERSE = [
    "SPY", "QQQ", "IWM", "DIA", "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "AMD", "TSLA",
    "GLD", "GDX", "SLV", "JPM", "BAC", "XOM", "CVX", "WMT", "COST", "NFLX", "CRM", "ORCL", "AVGO",
    "INTC", "MU", "UBER", "PLTR", "COIN", "DIS", "BA", "CAT", "UNH", "LLY", "KO", "PEP", "XLE",
    "XLF", "SMH", "GC=F",
]
# Erik: practice on all S&P 500 companies too, to learn the chart patterns faster
STUDY_UNIVERSE += [t for t in SP500 if t not in STUDY_UNIVERSE]
# extra markets it practice-trades live next to the stocks in config.json
# (GC=F = gold futures prices, traded on paper during US market hours only)
EXTRA_MARKETS = ["GC=F"]
# Erik asked to trade only gold this week: until this date, live paper trading opens new
# trades in these markets only (stocks are still studied on past charts, and any stock
# trade already open is still managed and closed as usual)
# (Erik lifted the gold-only week on 2026-12-22: live trading now covers S&P 500 stocks and gold)
LIVE_ONLY: dict = {}
LIVE_PICKS = 40
PRACTICE_PICKS = 150
PRACTICE_MAX_STOP = 0.75     # practice account's stop limit (main account: MAIN_STOP)
PRACTICE_ADD = ["ANT"]        # Erik 2026-12-23: also practice-trade Anthropic (practice account only)
PRACTICE_TARGET = 1.5        # practice account's quick target (main account: 1%)     # S&P 500 stocks the practice account watches during market hours
MAIN_STOP = 1.0              # Erik 2027-01-01 (decision card "Yes, use a 1% stop"): main account stop is exactly 1%
MAIN_TARGET = 2.0            # (same dollar risk per trade, so half the shares) with a 2% quick target (2x the risk).
                             # 10-year tuning test: 1% stop -0.04R a trade vs -0.08R at 0.5%. To undo: 0.5 and 1.0.
LIVE_MAX_POSITIONS = 10  # trades the main paper account may hold at once (Erik, 2026-12-22)          # S&P 500 stocks picked each morning for live trading
LESSONS = "lessons.json"
STUDIED = st.HERE / "studied.json"
LAB = st.HERE / "lab_studied.json"
LOG = st.HERE / "always_on_log.txt"
REPORT = st.HERE / "REPORT.txt"


def log(msg: str):
    line = f"[{datetime.now(ET):%Y-%m-%d %H:%M}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


# NYSE holidays and 1 pm early closes (from the NYSE calendar; add new years here)
HOLIDAYS = {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
            "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}
EARLY_CLOSE = {"2026-12-24": "13:00", "2027-11-26": "13:00"}


def close_time(now) -> str:
    return EARLY_CLOSE.get(now.strftime("%Y-%m-%d"), "16:00")


def market_open(now) -> bool:
    if now.strftime("%Y-%m-%d") in HOLIDAYS:
        return False
    return now.weekday() < 5 and "09:30" <= now.strftime("%H:%M") < close_time(now)


def _early_close_rules(icfg: dict, now) -> None:
    """On a 1 pm early-close day: no new trades after 12:30, everything closed by 12:50."""
    c = close_time(now)
    if c != "16:00":
        h, m = map(int, c.split(":"))
        icfg["no_entries_after"] = min(icfg["no_entries_after"], f"{h - 1:02d}:{m + 30:02d}")
        icfg["flatten_at"] = min(icfg["flatten_at"], f"{h - 1:02d}:{m + 50:02d}")


# ----------------------------------------------------------------------------- studying

def load_studied() -> dict:
    return json.loads(STUDIED.read_text()) if STUDIED.exists() else {}


def study_batch(cfg, demo: bool, batch_size: int = 4) -> int:
    """Replay not-yet-studied days for a few stocks. Returns how many stock-days it studied."""
    studied = load_studied()            # ticker -> last date studied
    universe = cfg.get("study_universe", STUDY_UNIVERSE)
    today = datetime.now(ET).date()
    # stocks never studied first, then stocks with the oldest studied date
    order = sorted(universe, key=lambda t: studied.get(t, "0000"))
    batch = [t for t in order if studied.get(t, "0000") < str(today - timedelta(days=1))][:batch_size]
    if not batch:
        return 0
    dashboard.write_status("studying", "Studying past charts: " + ", ".join(batch))
    ap = Autopilot(cfg, demo, sim=True, learn_file=LESSONS, sim_name="study")
    frames, start = {}, {}
    for t in batch:
        watchdog.beat(f"downloading {t}")
        df = get_intraday(t, cfg, demo, 59 if not demo else 70)
        if df is None or len(df) < 200:
            studied[t] = str(today)           # no data: don't keep retrying today
            continue
        frames[t] = st.add_indicators(df)
        d = st.get_data(t, cfg, demo) if not demo else None
        ap.daily_frames[t] = d if d is not None else apm.daily_from_intraday(df)
        # skip the first 6 sessions as warm-up the very first time
        sessions = sorted({ts.date() for ts in df.index})
        first = sessions[min(6, len(sessions) - 1)]
        start[t] = max(first, pd.Timestamp(studied[t]).date() + timedelta(days=1)) if t in studied else first
    if "SPY" not in ap.daily_frames:
        spy = st.get_data("SPY", cfg, demo)
        if spy is not None:
            ap.daily_frames["SPY"] = spy
    if not frames:
        STUDIED.write_text(json.dumps(studied, indent=1))
        return 0
    stamps = sorted({ts for t, df in frames.items() for ts in df.index
                     if ts.date() >= start[t] and ts.date() < today})
    n_days = {t: len({ts.date() for ts in frames[t].index if start[t] <= ts.date() < today}) for t in frames}
    before = len(ap.learner.state["trades"])
    _replay(ap, frames, stamps, start)
    lab = load_lab()
    for t in frames:
        if t not in studied:
            lab[t] = list(sb.NAMES)          # first study already used the whole strategy book
        studied[t] = str(today - timedelta(days=1))
    STUDIED.write_text(json.dumps(studied, indent=1))
    LAB.write_text(json.dumps(lab, indent=1))
    new = ap.learner.state["trades"][before:]
    pnl = sum(x["pnl"] for x in new)
    wins = sum(x["pnl"] > 0 for x in new)
    log(f"Studied {', '.join(f'{t} ({n_days[t]} days)' for t in frames)}: {len(new)} practice trades, "
        f"{wins} won, P&L {pnl:+,.2f}. Total trades learned from: {len(ap.learner.state['trades'])}")
    return sum(n_days.values())


def _replay(ap, frames, stamps, start, end=None):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        prev = None
        for ts in stamps:
            if prev and ts.date() != prev:
                ap.end_of_day(ts, None)
                ap.day = None
                watchdog.beat("studying past charts")
            cur = {t: df.loc[:ts].tail(300) for t, df in frames.items()
                   if ts in df.index and ts.date() >= start[t] and (end is None or ts.date() <= end[t])}
            ap.on_bar(ts, cur)
            prev = ts.date()
        if stamps:
            ap.end_of_day(stamps[-1], None)


HIST_STUDIED = st.HERE / "history_studied.json"
HIST_CHUNK_DAYS = 20


def history_batch(cfg, demo: bool, batch_size: int = 4) -> int:
    """Deep study: once the recent days are all studied, keep studying further back in time on the
    long Alpaca price history (back to 2016), 20 trading days per stock at a time. Returns stock-days."""
    if demo:
        return 0
    import history
    have = history.stored()
    if not have:
        return 0
    if not history.learning_allowed(cfg):
        # e.g. Massive's terms: no learning from it - use the spare time to replay every strategy
        # over the long history instead (results only, never fed to the learner)
        import tune                           # Erik 2026-12-30: tune the setups on the 10-year test
        tdone = tune.done()
        ttodo = [t for t in tune.todo(cfg, have) if t not in tdone]
        if ttodo and len(tdone) < tune.STOCKS:
            t = ttodo[0]
            dashboard.write_status("studying", f"Tuning the setups on the long history: {t}")
            log(f"Setup tuning (round {tune.ROUND}): replaying {t}...")
            ok = tune.study_stock(t, cfg, history.load, should_stop=lambda: market_open(datetime.now(ET)))
            if ok:
                log(f"Setup tuning: {t} done ({len(tune.done())} of {tune.STOCKS} stocks).")
            return 1 if ok else 0
        import winrate                        # Erik's 70% win-rate question first (2026-12-25)
        wdone = winrate.done()
        wtodo = [t for t in winrate.todo(cfg, have) if t not in wdone]
        if wtodo and len(wdone) < winrate.STOCKS:   # the busiest-stock list shifts daily; stop at STOCKS
            t = wtodo[0]
            dashboard.write_status("studying", f"Win-rate search over the long history: {t}")
            log(f"Win-rate search: replaying {t}...")
            ok = winrate.study_stock(t, cfg, history.load, should_stop=lambda: market_open(datetime.now(ET)))
            if ok:
                log(f"Win-rate search: {t} done ({len(winrate.done())} of {winrate.STOCKS} stocks).")
            return 1 if ok else 0
        import book_long
        todo = [t for t in history.wanted(cfg) if t in have and t not in book_long.done()]
        if not todo:
            return 0
        t = todo[0]
        dashboard.write_status("studying", f"Testing every strategy over the long history: {t}")
        log(f"10-year strategy test: replaying {t}...")
        ok = book_long.study_stock(t, cfg, history.load, should_stop=lambda: market_open(datetime.now(ET)))
        if ok:
            log(f"10-year strategy test: {t} done ({len(book_long.done())} stocks so far).")
        return 1 if ok else 0
    done = json.loads(HIST_STUDIED.read_text()) if HIST_STUDIED.exists() else {}
    # Yahoo study already covers about the last 59 days: start the deep study just before that
    edge = str((datetime.now(ET) - timedelta(days=60)).date())
    todo = [t for t in have if done.get(t, edge) > "2000-01-20"]
    if not todo:
        return 0
    todo.sort(key=lambda t: done.get(t, edge), reverse=True)       # least-studied-back first
    batch = todo[:batch_size]
    dashboard.write_status("studying", "Studying older charts (years back): " + ", ".join(batch))
    ap = Autopilot(cfg, demo, sim=True, learn_file=LESSONS, sim_name="study")
    frames, start, end = {}, {}, {}
    spy = history.load("SPY")
    if spy is not None:
        ap.daily_frames["SPY"] = apm.daily_from_intraday(spy)
    for t in batch:
        watchdog.beat(f"loading history {t}")
        full = history.load(t)
        upto = pd.Timestamp(done.get(t, edge)).date()
        if full is None:
            done[t] = "2000-01-01"
            continue
        days = sorted({d for d in full.index.date if d < upto})
        if len(days) < HIST_CHUNK_DAYS + 7:
            done[t] = "2000-01-01"
            continue
        chunk = days[-HIST_CHUNK_DAYS:]
        warm = days[-HIST_CHUNK_DAYS - 7]
        piece = full[(full.index.date >= warm) & (full.index.date <= chunk[-1])]
        frames[t] = st.add_indicators(piece)
        ap.daily_frames[t] = apm.daily_from_intraday(full[full.index.date <= chunk[-1]])
        start[t], end[t] = chunk[0], chunk[-1]
        done[t] = str(chunk[0])
    if not frames:
        HIST_STUDIED.write_text(json.dumps(done, indent=1))
        return 0
    stamps = sorted({ts for t, df in frames.items() for ts in df.index if start[t] <= ts.date() <= end[t]})
    before = len(ap.learner.state["trades"])
    _replay(ap, frames, stamps, start, end)
    new = ap.learner.state["trades"][before:]
    for x in new:
        x.setdefault("ctx", {})["src"] = "history"
    ap.learner.flush()
    HIST_STUDIED.write_text(json.dumps(done, indent=1))
    log(f"Studied older charts {', '.join(f'{t} ({start[t]} to {end[t]})' for t in frames)}: "
        f"{len(new)} practice trades, {sum(x['pnl'] > 0 for x in new)} won.")
    return len(frames) * HIST_CHUNK_DAYS


def load_lab() -> dict:
    return json.loads(LAB.read_text()) if LAB.exists() else {}


def lab_batch(cfg, demo: bool, batch_size: int = 4) -> int:
    """Strategy lab: when a new strategy is added to the strategy book, test it on the past
    days that were already studied, so it gets a track record quickly. Only the new strategies
    trade here, so the Soloway setups are never counted twice. Returns stock-days tested."""
    studied, lab = load_studied(), load_lab()
    universe = cfg.get("study_universe", STUDY_UNIVERSE)
    todo = {t: tuple(n for n in sb.NAMES if n not in lab.get(t, [])) for t in universe if t in studied}
    todo = {t: m for t, m in todo.items() if m}
    if not todo:
        return 0
    first_missing = next(iter(todo.values()))
    batch = [t for t, m in todo.items() if m == first_missing][:batch_size]
    names = set(first_missing)
    dashboard.write_status("studying", f"Strategy lab: testing {len(names)} new strategies on past charts of "
                           + ", ".join(batch))
    ap = Autopilot(cfg, demo, sim=True, learn_file=LESSONS, sim_name="lab", only_strategies=names)
    frames, start, end = {}, {}, {}
    for t in batch:
        watchdog.beat(f"downloading {t}")
        df = get_intraday(t, cfg, demo, 59 if not demo else 70)
        if df is None or len(df) < 200:
            lab[t] = sorted(set(lab.get(t, [])) | names)
            continue
        frames[t] = st.add_indicators(df)
        d = st.get_data(t, cfg, demo) if not demo else None
        ap.daily_frames[t] = d if d is not None else apm.daily_from_intraday(df)
        sessions = sorted({ts.date() for ts in df.index})
        start[t] = sessions[min(6, len(sessions) - 1)]
        end[t] = pd.Timestamp(studied[t]).date()
    if "SPY" not in ap.daily_frames:
        spy = st.get_data("SPY", cfg, demo)
        if spy is not None:
            ap.daily_frames["SPY"] = spy
    n_days = 0
    if frames:
        stamps = sorted({ts for t, df in frames.items() for ts in df.index if start[t] <= ts.date() <= end[t]})
        n_days = sum(len({ts.date() for ts in frames[t].index if start[t] <= ts.date() <= end[t]}) for t in frames)
        before = len(ap.learner.state["trades"])
        _replay(ap, frames, stamps, start, end)
        new = ap.learner.state["trades"][before:]
        log(f"Strategy lab: tested {', '.join(sorted(names))} on {', '.join(frames)}: {len(new)} practice trades, "
            f"{sum(x['pnl'] > 0 for x in new)} won, {sum(x['R'] for x in new):+.1f}R")
    for t in batch:
        lab[t] = sorted(set(lab.get(t, [])) | names)
    LAB.write_text(json.dumps(lab, indent=1))
    return max(n_days, 1)


# ----------------------------------------------------------------------------- report

def write_report(cfg, live: Autopilot | None):
    from learner import Learner
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        print(f"SOLOWAY TRADER REPORT - {datetime.now(ET):%A %B %d, %Y %H:%M} New York time")
        print("=" * 70)
        try:                                          # Erik 2026-12-27: QQQ vs main account competition
            import hold
            pr = None
            pt = st.HERE / "practice_today.json"
            if pt.exists():
                c = json.loads(pt.read_text())
                rows = c.get("closed", [])
                if rows:
                    pr = (f"Practice account {c.get('date')}: {len(rows)} trades, "
                          f"{sum(1 for r in rows if r.get('R', 0) > 0) / len(rows) * 100:.0f}% won, "
                          f"avg {sum(r.get('R', 0) for r in rows) / len(rows):+.2f}R")
            print(hold.scoreboard(pr))
            print(hold.line())
            try:
                import gold_night
                print(gold_night.line())
            except Exception as e:
                print(f"(gold overnight account unavailable: {e})")
            print()
        except Exception as e:
            print(f"(competition scoreboard unavailable: {e})")
        broker = live.broker if live else st.make_broker(cfg)
        if watchdog.sleeps:
            print("\nWARNING - times nothing ran:")
            for n in watchdog.sleeps[-5:]:
                print("  " + n)
        try:
            import history
            print(history.status(cfg))
        except Exception:
            pass
        print("\nLIVE PAPER TRADING (real prices, pretend money)")
        start = getattr(broker, "start_value", cfg["starting_cash"])
        # account value includes open trades (cash alone leaves out the money held in an open trade)
        try:
            prices = json.loads((st.HERE / "status.json").read_text()).get("prices", {})
        except Exception:
            prices = {}
        prices = {t: prices.get(t, p.entry) for t, p in broker.positions.items()}
        value = broker.equity(prices)
        print(f"  Account value: ${value:,.2f}  ({(value / start - 1) * 100:+.2f}% since start)"
              + (f", including open trades worth ${value - broker.cash:,.2f}" if broker.positions else ""))
        for t, p in broker.positions.items():
            sgn = 1 if p.side == "long" else -1
            print(f"    {t} open trade: now {prices[t]:.2f}, profit/loss so far {(prices[t] - p.entry) * p.shares * sgn:+,.2f}")
        closed = broker.closed
        if closed:
            df = pd.DataFrame(closed)
            df["day"] = df["exit_date"].str[:10]
            print(f"  Live trades: {len(df)}, won {int((df['pnl'] > 0).sum())}, total P&L {df['pnl'].sum():+,.2f}")
            print("  Last 5 trading days:")
            for day, g in list(df.groupby("day"))[-5:]:
                print(f"    {day}: {len(g)} trades, {int((g['pnl'] > 0).sum())} won, P&L {g['pnl'].sum():+,.2f}")
        else:
            print("  No live trades yet (it trades 9:45-15:30 on weekdays).")
        sh = getattr(live, "shadow", None) if live else None
        if sh is not None:
            pt = [x for x in sh.broker.closed if x["exit_date"].startswith(datetime.now(ET).strftime("%Y-%m-%d"))]
            print(f"  Practice account on live prices today (takes every setup, quarter size, to learn faster): "
                  f"{len(pt)} trades, {sum(x['pnl'] > 0 for x in pt)} won, {sum(x['R'] for x in pt):+.1f}R, "
                  f"{len(sh.broker.positions)} open")
        if broker.positions:
            print("  Open now:")
            for t, p in broker.positions.items():
                print(f"    {t}: {p.side} {p.shares} @ {p.entry:.2f}, stop {p.stop:.2f}, target {p.target:.2f} "
                      f"({p.setup}, since {p.entry_date[11:]})")
        try:
            recent = [l.rstrip() for l in open(LOG).readlines()[-12:]]
            print("  Latest activity:")
            for l in recent:
                print("    " + l[:160])
        except Exception:
            pass
        # setups it saw today but passed over, and why (so the evening review can see it)
        pf = st.HERE / "passed_over.json"
        try:
            if live is not None and live.day is not None:
                pf.write_text(json.dumps({"day": str(live.day), "passed": live.passed}, indent=1))
            po = json.loads(pf.read_text()) if pf.exists() else {}
            if po.get("passed"):
                print(f"  Setups seen but passed over on {po['day']} (count of 5-minute checks):")
                for t, d in po["passed"].items():
                    for why, n in sorted(d.items(), key=lambda kv: -kv[1]):
                        print(f"    {t}: {n:>3}x {why[:120]}")
        except Exception:
            pass
        try:
            import scorecard
            pt_file = st.HERE / "practice_today.json"
            print("\n" + scorecard.text(scorecard.build({"closed": broker.closed},
                                                      json.loads((st.HERE / LESSONS).read_text()),
                                                      practice_today=json.loads(pt_file.read_text()) if pt_file.exists() else None)))
        except Exception as e:
            print(f"\n(scorecard unavailable: {e})")
        studied = load_studied()
        print(f"\nSTUDYING PAST CHARTS: {len(studied)} stocks studied so far")
        learner = Learner(st.HERE / LESSONS, cfg)
        print()
        learner.report(st.HERE / cfg["charts_dir"])
        print("\nTo show Claude: drag this REPORT.txt file into the chat.")
    REPORT.write_text(out.getvalue())
    send_report(cfg, force=live is not None)


def send_report(cfg, force=False):
    """Send the report to GitHub so Claude can read it (only if a key was set up)."""
    try:
        import report_upload
        if report_upload.upload(cfg, force=force, min_minutes=15):
            log("Report sent to GitHub.")
    except Exception as e:
        log(f"Couldn't send the report to GitHub (will retry): {e}")


# ----------------------------------------------------------------------------- main loop

def chart_name(kind: str, t: str) -> str:
    return f"{kind}_{t.replace('=', '_').replace('^', '')}.png"


def render_charts(cfg, frames: dict, daily: dict, positions: dict | None = None, closed: list | None = None,
                  with_daily: bool = True):
    """Soloway-style charts for the live page: 5-minute and daily candles with support and
    resistance, trend lines, moving averages, Fibonacci, unfilled gaps, chart patterns
    (flags, double tops/bottoms, triangles, head and shoulders) and the open trade."""
    out = st.HERE / cfg["charts_dir"]
    out.mkdir(exist_ok=True)
    today = datetime.now(ET).strftime("%Y-%m-%d")
    for t, df in frames.items():
        try:
            mine = [c for c in (closed or []) if c["ticker"] == t and c["exit_date"].startswith(today)]
            name = "Gold (GC=F)" if t == "GC=F" else t
            st.chart(df, name, out / chart_name("live", t), trades=mine, show_bars=120,
                     title_extra=f"5-minute  {datetime.now(ET):%a %b %d %H:%M}", position=(positions or {}).get(t))
        except Exception as e:
            log(f"chart failed for {t}: {e}")
    if with_daily:
        for t, d in daily.items():
            if t not in frames or d is None or len(d) < 60:
                continue
            try:
                name = "Gold (GC=F)" if t == "GC=F" else t
                st.chart(st.add_indicators(d), name, out / chart_name("daily", t), show_bars=130,
                         title_extra="daily", position=(positions or {}).get(t))
            except Exception as e:
                log(f"daily chart failed for {t}: {e}")


def charts_now(cfg, demo: bool):
    """Draw the charts once outside market hours, so the live page always has them."""
    only = cfg.get("live_only", LIVE_ONLY)
    gold_only = only and datetime.now(ET).strftime("%Y-%m-%d") <= only.get("until", "")
    names = list(only["markets"]) if gold_only else cfg["watchlist"][:2] + EXTRA_MARKETS
    frames, daily = {}, {}
    for t in names:
        df = get_intraday(t, cfg, demo, 5)
        if df is not None and len(df) > 80:
            frames[t] = st.add_indicators(df).tail(300)
            daily[t] = st.get_data(t, cfg, demo)
    broker = st.make_broker(cfg)
    render_charts(cfg, frames, daily, broker.positions, broker.closed)


def morning_pick(cfg, demo: bool, n: int = LIVE_PICKS) -> list[str]:
    """Each morning, scan all S&P 500 companies and pick the n that move the most among the
    most heavily traded ones (day traders call these 'in play'). Watching all 500 live every
    5 minutes would be too slow on a Mac, so it trades the best n and studies all 500 at night."""
    cache = st.HERE / "picks.json"
    today = datetime.now(ET).strftime("%Y-%m-%d")
    try:
        c = json.loads(cache.read_text())
        if c.get("date") == today and c.get("picks"):
            return c["picks"]
    except Exception:
        pass
    if demo:
        return SP500[:n]
    rows = []
    try:
        import yfinance as yf
        for k in range(0, len(SP500), 100):
            watchdog.beat("morning scan of the S&P 500")
            chunk = SP500[k:k + 100]
            d = yf.download(chunk, period="1mo", interval="1d", auto_adjust=True, progress=False,
                            group_by="ticker", threads=True, timeout=30)
            for t in chunk:
                try:
                    x = d[t].dropna()
                    if len(x) < 15:
                        continue
                    dollar_vol = float((x["Close"] * x["Volume"]).tail(20).mean())
                    rng = float(((x["High"] - x["Low"]) / x["Close"]).tail(10).mean() * 100)
                    rows.append((t, dollar_vol, rng))
                except Exception:
                    continue
    except Exception as e:
        log(f"S&P 500 scan failed ({e}); using the usual watchlist")
        return []
    liquid = sorted(rows, key=lambda r: -r[1])[:250]                 # the most traded
    ranked = [t for t, _, _ in sorted(liquid, key=lambda r: -r[2])]   # the ones that move most first
    picks = ranked[:n]
    cache.write_text(json.dumps({"date": today, "picks": picks, "ranked": ranked,
                                 "liquid": [t for t, _, _ in liquid]}))
    log(f"Morning scan of the S&P 500: trading {', '.join(picks)}")
    return picks


def practice_pick(cfg, demo: bool, n: int = PRACTICE_PICKS) -> list[str]:
    """The wider list the practice account watches: the n most active S&P 500 stocks."""
    morning_pick(cfg, demo)
    try:
        c = json.loads((st.HERE / "picks.json").read_text())
        return (c.get("ranked") or c.get("picks") or [])[:n]
    except Exception:
        return SP500[:n] if demo else []


def live_day(cfg, demo: bool) -> Autopilot:
    """Trade live (paper) until the close, then return."""
    ap = Autopilot(cfg, demo, learn_file=LESSONS)
    # Erik (2026-12-22): hold at least 10 trades at once. Each trade is capped at 10% of the
    # account (was 25%) so 10 fit in the money available; stops and daily limits are unchanged.
    ap.icfg.update({"max_stop_pct": MAIN_STOP, "min_stop_floor": MAIN_STOP, "target_pct": MAIN_TARGET})
    ap.icfg["max_positions"] = max(LIVE_MAX_POSITIONS, ap.icfg["max_positions"])
    ap.icfg["max_position_pct"] = min(ap.icfg["max_position_pct"], 100 / ap.icfg["max_positions"])
    # Erik (2026-12-22): no "three losing trades and done" rule for the main account; the 1% daily
    # loss limit still closes everything and stops trading for the day
    ap.broker.disc.cfg = {**ap.broker.disc.cfg, "three_strikes_per_day": 999}
    ap.icfg["three_strikes_per_day"] = 999
    _early_close_rules(ap.icfg, datetime.now(ET))
    extra = [] if cfg.get("broker") == "alpaca" else cfg.get("extra_markets", EXTRA_MARKETS)   # Alpaca can't trade futures
    watch = cfg["watchlist"] + [t for t in extra if t not in cfg["watchlist"]]
    if cfg.get("live_sp500", True):
        watch += [t for t in morning_pick(cfg, demo) if t not in watch]
    watch += [t for t in ap.broker.positions if t not in watch]     # always manage open trades
    only = cfg.get("live_only", LIVE_ONLY)
    if only and datetime.now(ET).strftime("%Y-%m-%d") <= only.get("until", "") and cfg.get("broker") != "alpaca":
        ap.entry_tickers = set(only["markets"])
        watch = list(only["markets"]) + [t for t in ap.broker.positions if t not in only["markets"]]
        log(f"Trading only {', '.join(only['markets'])} until {only['until']} (your request).")
    for t in watch + ["SPY"]:
        df = st.get_data(t, cfg, demo)
        if df is not None:
            ap.daily_frames[t] = df
    # practice account on the same live prices: takes every valid setup (even retired ones) at
    # quarter size so it learns much faster. It is separate from the $25,000 paper account,
    # whose size rules and safety limits don't change.
    shadow = None
    if cfg.get("live_practice", True):
        pcfg = json.loads(json.dumps(cfg))
        pcfg["intraday"].update({"max_positions": 100, "daily_loss_limit_pct": 100.0, "max_daily_risk_pct": 100.0,
                                 "skip_midday_from": "99:99", "skip_midday_to": "00:00",
                                 # Erik 2026-12-23: practice tries a wider stop (up to 0.75%) with a 1.5% target
                                 # (still 2x the risk); the main account: MAIN_STOP / MAIN_TARGET
                                 "max_stop_pct": PRACTICE_MAX_STOP, "target_pct": PRACTICE_TARGET})
        pcfg["three_strikes_per_day"] = 999
        pcfg["bench_after_consecutive_failures"] = 999
        # the daily risk cap is checked by the broker's Discipline, which reads the TOP-LEVEL
        # max_daily_risk_pct (1.5%), not the intraday one above - without this the practice
        # account stopped taking trades once 1.5% of its money had been put at risk (mid-morning)
        pcfg["max_daily_risk_pct"] = 100.0
        shadow = Autopilot(pcfg, demo, sim=True, learn_file=LESSONS, sim_name="live_practice", practice_all=True)
        shadow.learner = ap.learner                   # one shared memory of lessons
        _early_close_rules(shadow.icfg, datetime.now(ET))
        try:                                          # keep today's earlier practice trades after a restart
            pt = json.loads((st.HERE / "practice_today.json").read_text())
            if pt.get("date") == datetime.now(ET).strftime("%Y-%m-%d"):
                shadow.earlier_today = pt.get("closed", [])
        except Exception:
            pass
        shadow.daily_frames = ap.daily_frames
        shadow.market_risk = ap.market_risk
        ap.shadow = shadow
        practice_extra = [t for t in practice_pick(cfg, demo) + PRACTICE_ADD if t not in watch]
        practice_extra = list(dict.fromkeys(practice_extra))
        # a newly listed stock (e.g. ANT) has too little daily history for the daily trend: it then
        # counts as "sideways" (both directions allowed); all the usual stop and size rules apply
        for t, d in get_daily_many(practice_extra, cfg, demo).items():
            ap.daily_frames[t] = d
    else:
        practice_extra = []
    m = cfg["intraday"]["bar_minutes"]
    log("Market open: live paper trading started" + (" (plus a practice account that takes every setup)" if shadow else "") + ".")
    last_report = time.time()
    last_daily = 0.0
    while market_open(datetime.now(ET)):
        watchdog.beat("live trading")
        now = datetime.now(ET)
        all_frames = {}
        for t, df in get_intraday_many(watch + practice_extra, cfg, demo, 5).items():
            if len(df) > 80:
                all_frames[t] = st.add_indicators(df).tail(300)
        frames = {t: f for t, f in all_frames.items() if t in watch}
        try:
            ap.on_bar(pd.Timestamp(now), frames)
        except Exception as e:
            log(f"error this cycle, will retry next bar: {e}")
        if shadow is not None:
            try:
                shadow.on_bar(pd.Timestamp(now), all_frames)
            except Exception as e:
                log(f"practice account error this cycle: {e}")
        ap.broker.save()
        prices = {t: round(float(df["Close"].iat[-1]), 2) for t, df in frames.items()}
        try:                                          # QQQ buy-and-hold pretend account (Erik 2026-12-27)
            import hold
            if "QQQ" in all_frames:
                eq = ap.broker.equity({t: float(f["Close"].iat[-1]) for t, f in all_frames.items()
                                       if t in ap.broker.positions})
                hold.on_price(float(all_frames["QQQ"]["Close"].iat[-1]), now, eq)
        except Exception as e:
            log(f"QQQ hold account: {e}")
        try:                                          # gold overnight pretend account (Erik 2026-12-31)
            import gold_night
            g = all_frames.get(gold_night.TICKER)
            if g is None:
                g = get_intraday_many([gold_night.TICKER], cfg, demo, 5).get(gold_night.TICKER)
            msg = gold_night.on_bars(g, now, close_time(now))
            if msg:
                log(msg)
        except Exception as e:
            log(f"gold overnight account: {e}")
        detail = f"Live paper trading {len(frames)} markets" + (f" - stopped for today: {ap.halted}" if ap.halted else "")
        dashboard.write_status("live", detail, prices)
        try:
            show = {t: f for t, f in frames.items() if t in ap.broker.positions or t in EXTRA_MARKETS
                    or t in cfg["watchlist"][:2]}
            render_charts(cfg, show, ap.daily_frames, ap.broker.positions, ap.broker.closed,
                          with_daily=time.time() - last_daily > 1800)
            if time.time() - last_daily > 1800:
                last_daily = time.time()
        except Exception as e:
            log(f"charts failed: {e}")
        if time.time() - last_report > 900:          # send Claude a live report every 15 minutes
            last_report = time.time()
            try:
                write_report(cfg, ap)
            except Exception as e:
                log(f"report failed: {e}")
        nxt = (now + timedelta(minutes=m - now.minute % m)).replace(second=20, microsecond=0)
        time.sleep(max(5, (nxt - datetime.now(ET)).total_seconds()))
    if ap.day is not None:
        ap.end_of_day(pd.Timestamp(datetime.now(ET)), None)
    if shadow is not None and shadow.day is not None:
        px = {t: (all_frames[t]["Close"].iat[-1] if t in all_frames else p.entry) for t, p in shadow.broker.positions.items()}
        shadow.flatten(pd.Timestamp(datetime.now(ET)), px, "end of day")
        shadow.end_of_day(pd.Timestamp(datetime.now(ET)), None)
    log("Market closed: live trading done for today.")
    return ap


def try_update(cfg) -> None:
    """Get the newest program files from GitHub; restart if anything changed."""
    import sys
    import subprocess
    from self_update import check_and_update
    import os
    if os.environ.get("SOLOWAY_NO_UPDATE"):
        return
    try:
        changed = check_and_update(cfg)
    except Exception as e:
        log(f"Update check failed (will try again later): {e}")
        return
    if not changed:
        return
    log("Updated to the newest version: " + ", ".join(changed))
    if "requirements.txt" in changed:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(st.HERE / "requirements.txt")])
    if any(c.endswith(".py") or c == "requirements.txt" for c in changed):
        log("Restarting to use the new version...")
        sys.exit(3)                                     # the "0 Always On" window restarts it


YARDSTICKS = [   # (module, report name, what it is) - in the order they run each evening
    ("health", "market_health.txt", "market-health score"),
    ("ideas", "ideas.txt", "noise-band and Trend Join idea tests"),
    ("benchmark", "random_benchmark.txt", "strategies versus random entries"),
    ("agreement", "agreement.txt", "strategy agreement"),
    ("ideas_long", "ideas_long.txt", "noise-band and Trend Join on the long price history"),
    ("tail", "bottoming_tail.txt", "bottoming-tail next-day test (20 years of daily bars)"),
    ("confirm", "confirm.txt", "two-close breakout test (Gareth Soloway video idea)"),
    ("range_filter", "range_filter.txt", "daily-range target filter (video idea)"),
    ("value_area", "value_area.txt", "outside-value day test (video idea, long price history)"),
    ("stocks_vs_qqq", "stocks_vs_qqq.txt", "each stock bought and held vs QQQ (10 years)"),
    ("trend200", "trend200.txt", "QQQ 200-day trend rule vs holding QQQ (short video idea)"),
    ("slow", "slow.txt", "slower strategies (momentum, dual momentum, SPY RSI-2) vs holding QQQ"),
    ("hold", "qqq_hold.txt", "QQQ buy-and-hold: yearly returns and worst drops"),
    ("gold_night", "gold_night.txt", "gold overnight: buy GLD near the close, sell at the open (10 years)"),
    ("noise_costs", "noise_costs.txt", "noise band at 0-0.03% costs vs buy-and-hold"),
    ("tune", "tune.txt", "setup tuning on the 10-year test (choose on 2017-2022, check on 2023-2026)"),
    ("winrate", "winrate.txt", "win-rate search: stops and targets for Erik's 70% goal"),
    ("book_long", "book_long.txt", "every strategy over the long price history (summary so far)"),
]


def random_yardstick(cfg):
    """Once each evening: the measuring-only tests (they change nothing in the trading)."""
    import importlib
    today = datetime.now(ET).strftime("%Y-%m-%d")
    for mod, report, what in YARDSTICKS:
        if market_open(datetime.now(ET)):
            return
        out = st.HERE / (mod + ".txt") if mod != "benchmark" else st.HERE / "benchmark.txt"
        if out.exists() and today in out.read_text()[:80]:
            continue
        try:
            log(f"Evening test: {what}...")
            watchdog.beat("evening tests")
            if mod == "ideas_long":
                import ideas, history
                if not history.stored():
                    out.write_text(f"LONG-HISTORY IDEA TESTS ({today}): no long price history yet "
                                   "(run '7 Connect Price History').")
                else:
                    ideas.run_long(cfg)
            else:
                m = importlib.import_module(mod)
                m.run(cfg) if mod not in ("health",) else m.run()
        except Exception as e:
            out.write_text(f"{what.upper()} ({today}) failed: {e}")
            log(f"Evening test failed ({what}): {e}")
        try:
            if cfg.get("github_token"):
                import report_upload
                report_upload._put(cfg, "reports/" + report, out.read_bytes(), f"Evening test from the Mac: {what}")
        except Exception:
            pass


def run(cfg, demo: bool = False, max_batches: int | None = None):
    ic = cfg["intraday"]
    apm.LOG_FILE = LOG
    watchdog.start(log, ET)
    import os
    import sys
    if sys.platform == "darwin":
        # keep the Mac from sleeping for as long as this program runs (on top of the launcher's own)
        try:
            import subprocess
            subprocess.Popen(["caffeinate", "-ims", "-w", str(os.getpid())])
        except Exception:
            pass
    url = dashboard.start(open_browser=not demo)
    if url:
        log(f"Live dashboard: {url}  (open it in your browser)")
    dashboard.write_status("starting", "Checking for updates")
    try_update(cfg)
    last_check = time.time()
    log("ALWAYS-ON started. Leave this window open; it keeps your Mac awake. Ctrl+C to stop.")
    if not market_open(datetime.now(ET)):
        try:
            charts_now(cfg, demo)
        except Exception as e:
            log(f"charts failed: {e}")
    cfg["main_override"] = {"max_stop_pct": MAIN_STOP, "target_pct": MAIN_TARGET}   # shown on the dashboard
    log(f"Safety: main account stop {MAIN_STOP}%, target {MAIN_TARGET}% | daily loss limit {ic['daily_loss_limit_pct']}% | "
        f"flat by {ic['flatten_at']} | " + ("Alpaca account" if cfg["broker"] == "alpaca" else "pretend money"))
    batches = 0
    while True:
        try:
            watchdog.beat("main loop")
            now = datetime.now(ET)
            if not market_open(now) and time.time() - last_check > 3600:
                try_update(cfg)
                last_check = time.time()
            if market_open(now) and not demo:
                ap = live_day(cfg, demo)
                write_report(cfg, ap)
                continue
            if not demo and not market_open(now) and not (now.weekday() < 5 and 17 <= now.hour < 19):
                try:                              # (17:00-19:00 is kept free for the evening tests)
                    import history
                    if history.keys(cfg):
                        dashboard.write_status("studying", "Downloading long price history (can take a while; "
                                               "trading is not affected)")
                    got = history.download_step(cfg, minutes=10, log=log)
                    if got:
                        log(f"Price history: saved {got} more stock-years. {history.status(cfg)}")
                except Exception as e:
                    log(f"Price history download failed: {e}")
            n = study_batch(cfg, demo) or lab_batch(cfg, demo)
            if not n and not demo and not market_open(now) and now.hour < 17:
                n = history_batch(cfg, demo)
            batches += 1
            if not demo and not market_open(now) and now.hour >= 17:
                random_yardstick(cfg)
                if not n:
                    n = history_batch(cfg, demo)
            if n:
                write_report(cfg, None)
            else:
                # everything studied: wait, then check again (new day's data arrives after the close)
                write_report(cfg, None)
                log("All available days studied. Waiting for new market data...")
                dashboard.write_status("waiting", "All past days studied - waiting for the market to open or new data")
                if max_batches:
                    break
                for _ in range(30):
                    watchdog.beat("waiting for new data")
                    if market_open(datetime.now(ET)):
                        break
                    time.sleep(60)
            if max_batches and batches >= max_batches:
                break
        except KeyboardInterrupt:
            log("Stopped by you.")
            break
        except Exception as e:
            log(f"Something went wrong, retrying in 5 minutes: {e}")
            with open(LOG, "a") as f:
                f.write(traceback.format_exc())
            time.sleep(300)
