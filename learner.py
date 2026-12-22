"""
Learning from mistakes.

After every losing trade the program works out WHY it lost, from what it saved at entry
(setup, time of day, trend, RSI, news, market) and from how the trade moved (how far it went
in our favour before failing, how fast the stop was hit). It writes the reason into the journal.

It also keeps a scorecard for each kind of situation, for example "double-bottom setups",
"trades in the first 30 minutes" or "RSI above 65". Once a situation has enough trades
(min_trades, default 8) and keeps losing, it:
  * halves the size of new trades in that situation, then
  * stops taking those trades altogether if it keeps losing (12+ trades).
If the stop keeps getting hit by normal noise within a bar or two, it nudges the minimum stop
distance up, but never past the max_stop_pct cap you set.

It also keeps a track record for every strategy in the strategy book (strategies.py): ideas
from many other traders. A new strategy trades at a quarter of the normal size while it is
ON TRIAL and then INCUBATING. It earns normal size (PROVEN) only after it makes money on most
stocks, in both older and newer periods, AND on new days it had never seen. It is RETIRED if it
keeps losing, and goes to the GRAVEYARD (never traded again) if it loses badly for long.

Learning can only make the program MORE careful. It never raises risk, never widens the
stop beyond your cap, and never turns off the daily loss limit.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

REASONS = {
    "instant_stop": "stopped out within 2 bars: entry too early or stop inside normal noise",
    "gave_back": "was up at least half the risk, then reversed to the stop: should have locked gains sooner",
    "no_follow_through": "went nowhere and was closed by the time stop: setup had no momentum",
    "chased": "bought after the move was already stretched (RSI above 65)",
    "against_trend": "traded against the daily trend",
    "against_market": "the overall market was in a downtrend / high-risk mode",
    "news_headwind": "news was negative or high-impact when it entered",
    "opening_chop": "entered in the first 30 minutes, when moves are erratic",
    "late_day": "entered late in the day with little time to work",
    "b_setup": "lower-quality B-setup (no extra confluence)",
    "far_from_level": "entry was far from the level, so the stop had to sit far away",
}


def time_bucket(hhmm: str) -> str:
    if hhmm < "10:15":
        return "open (to 10:15)"
    if hhmm < "12:00":
        return "morning"
    if hhmm < "14:00":
        return "midday"
    return "afternoon"


def rsi_bucket(r: float) -> str:
    return "RSI<40" if r < 40 else "RSI 40-65" if r <= 65 else "RSI>65"


def buckets(ctx: dict) -> list[str]:
    """The situations a trade belongs to; each gets its own scorecard."""
    return [
        f"setup: {ctx.get('setup')}",
        f"time: {time_bucket(ctx.get('time', '12:00'))}",
        f"quality: {'A' if ctx.get('a_setup') else 'B'}",
        f"daily trend: {ctx.get('bias')}",
        f"momentum: {rsi_bucket(ctx.get('rsi', 50))}",
        f"market: {ctx.get('market', 'normal')}",
        f"news: {ctx.get('news', 'none')}",
        f"stock: {ctx.get('ticker')}",
    ] + [f"{label}: {ctx[key]}" for key, label in (
        ("swing", "price swings"), ("last30", "last 30 min"), ("volume", "volume"),
        ("gap", "opening gap"), ("day_move", "day so far"), ("weekday", "day of week"),
        ("side", "direction"), ("pattern", "chart pattern")) if ctx.get(key)]


CORE_SETUPS = {"break-and-back", "double-bottom", "double-top", "range-fade"}


class Learner:
    def __init__(self, path: Path, cfg: dict):
        self.path = path
        self.cfg = cfg
        self.min_trades = cfg.get("learn_min_trades", 8)
        sim = path.with_name("sim_lessons.json")
        if path.exists():
            self.state = json.loads(path.read_text())
        elif path.name == "lessons.json" and sim.exists():
            # start live trading with everything the simulations taught it
            self.state = json.loads(sim.read_text())
            self.state.setdefault("log", []).append("started from what the simulations learned")
        else:
            self.state = {"trades": [], "rules": {}, "min_stop_pct": None, "log": []}

    def save(self):
        self.path.write_text(json.dumps(self.state, indent=2, default=str))

    # ----- why did this trade lose?
    def diagnose(self, rec: dict) -> list[str]:
        ctx = rec.get("ctx", {})
        why = []
        if rec.get("exit_reason") == "stop" and rec.get("bars_held", 99) <= 2:
            why.append("instant_stop")
        if rec.get("exit_reason") == "stop" and rec.get("mfe_R", 0) >= 0.5:
            why.append("gave_back")
        if rec.get("exit_reason") == "time stop":
            why.append("no_follow_through")
        if ctx.get("side") == "long" and ctx.get("rsi", 50) > 65:
            why.append("chased")
        if (ctx.get("side") == "long" and ctx.get("bias") == "down") or \
           (ctx.get("side") == "short" and ctx.get("bias") == "up"):
            why.append("against_trend")
        if ctx.get("market") in ("high", "elevated"):
            why.append("against_market")
        if ctx.get("news") in ("negative", "high-impact"):
            why.append("news_headwind")
        t = ctx.get("time", "12:00")
        if t < "10:15":
            why.append("opening_chop")
        elif t >= "15:00":
            why.append("late_day")
        if not ctx.get("a_setup"):
            why.append("b_setup")
        if ctx.get("dist_atr", 0) > 1.0:
            why.append("far_from_level")
        return why or ["normal_loss"]

    # ----- learn from a closed trade
    def record(self, rec: dict) -> str:
        reasons = self.diagnose(rec) if rec["pnl"] < 0 else []
        rec = {**rec, "why_lost": reasons}
        self.state["trades"].append(rec)
        keep = self.cfg.get("learn_keep_trades", 30000)
        if len(self.state["trades"]) > keep:            # remember the newest trades only,
            tr = self.state["trades"]                    # but never drop live trades before study ones
            extra = len(tr) - keep
            drop = set()
            for k, x in enumerate(tr):
                if len(drop) >= extra:
                    break
                if x.get("ctx", {}).get("acct") not in ("main", "practice"):
                    drop.add(k)
            k = 0
            while len(drop) < extra:
                drop.add(k); k += 1
            self.state["trades"] = [x for k, x in enumerate(tr) if k not in drop]
        msg = ""
        if reasons:
            msg = "why it lost: " + "; ".join(REASONS.get(r, "ordinary loss, the setup just didn't work") for r in reasons)
        # with many thousands of trades, re-working every rule after every single trade is slow,
        # so once it has lots of history it updates its rules every 20 trades
        self._pending = getattr(self, "_pending", 0) + 1
        if len(self.state["trades"]) < 3000 or self._pending >= 20 or not self.cfg.get("_fast_learn", True):
            self.flush()
        return msg

    def flush(self):
        """Update rules, strategy statuses and the stop, then save."""
        if not self.state["trades"]:
            return
        self._pending = 0
        self._update_rules()
        self._update_strategies()
        self._update_stop()
        self.save()

    def scorecard(self) -> pd.DataFrame:
        rows = []
        for t in self.state["trades"]:
            for b in buckets(t.get("ctx", {})):
                rows.append({"bucket": b, "R": t["R"], "win": t["pnl"] > 0})
        if not rows:
            return pd.DataFrame(columns=["trades", "win_rate", "avg_R"])
        df = pd.DataFrame(rows)
        g = df.groupby("bucket").agg(trades=("R", "size"), win_rate=("win", "mean"), avg_R=("R", "mean"))
        return g.sort_values("avg_R")

    def _update_rules(self):
        """Only punish a situation if it does clearly WORSE than the program's normal results,
        has enough trades to be trusted, and isn't just 'most trades' (like 'market: normal')."""
        sc = self.scorecard()
        trades = self.state["trades"]
        total = len(trades)
        if total == 0:
            return
        overall = sum(t["R"] for t in trades) / total
        rules = {}
        for bucket, r in sc.iterrows():
            n = r["trades"]
            if n > 0.6 * total:                      # describes most trades: not a 'situation'
                continue
            if n < max(self.min_trades, 0.03 * total):   # too few to trust
                continue
            # average of all other trades, without looping over them again
            rest = (overall * total - r["avg_R"] * n) / (total - n) if total > n else overall
            gap = rest - r["avg_R"]                  # how much worse than everything else
            if n >= self.min_trades * 2.5 and gap >= 0.5 and r["avg_R"] <= -0.4:
                rules[bucket] = "skip"
            elif n >= self.min_trades * 2 and gap >= 0.3 and r["avg_R"] < -0.15:
                rules[bucket] = "half size"
        for b, act in rules.items():
            if self.state["rules"].get(b) != act:
                self.state["log"].append(f"{total} trades in: new rule '{act}' for {b}")
        for b in set(self.state["rules"]) - set(rules):
            self.state["log"].append(f"{total} trades in: rule lifted for {b} (results recovered)")
        self.state["rules"] = rules

    # ----- strategy book: trial -> proven, or retired
    def _update_strategies(self):
        """The strategy pipeline, like a small trading desk:
          on trial    fewer than 30 practice trades; quarter size
          incubating  passed the backtest AND the robustness check (works on most stocks it was
                      tried on, and in both the older and newer half of its trades); now it must
                      also make money on days it had never seen when it was added; quarter size
          proven      did all of that; normal size (never more)
          retired     its recent trades lose; skipped, with rare quarter-size tests
          graveyard   lost badly over many trades; never traded again (the evening review may
                      only bring it back as a new, changed version)"""
        b = self.cfg.get("strategy_book", {})
        trial_n, retire_n = b.get("trial_trades", 30), b.get("retire_after", 40)
        incubate_n = b.get("incubation_trades", 15)
        grave_n = b.get("graveyard_after", 80)
        from datetime import date
        today = str(date.today())
        by = {}
        for t in self.state["trades"]:
            s = t.get("ctx", {}).get("setup")
            if s:          # Soloway's own setups too (Erik, 2026-12-22: they must prove themselves)
                by.setdefault(s, []).append(t)
        old = self.state.get("strategies", {})
        grave = self.state.setdefault("graveyard", {})
        new = {}
        total = len(self.state["trades"])
        for name, ts in by.items():
            n = len(ts)
            avg = sum(t["R"] for t in ts) / n
            win = sum(t["pnl"] > 0 for t in ts) / n
            recent = ts[-retire_n:]
            ravg = sum(t["R"] for t in recent) / len(recent)
            prev = old.get(name, {}).get("status", "on trial")
            added = old.get(name, {}).get("added", today)
            # robustness: does it work on most stocks, and in both halves of time?
            per_stock = {}
            for t in ts:
                per_stock.setdefault(t.get("ticker") or t.get("ctx", {}).get("ticker"), []).append(t["R"])
            tested = {k: sum(v) / len(v) for k, v in per_stock.items() if len(v) >= 3}
            stock_share = sum(v > 0 for v in tested.values()) / len(tested) if tested else 0
            by_time = sorted(ts, key=lambda t: t.get("entry_date", ""))
            h1, h2 = by_time[:n // 2], by_time[n // 2:]
            halves_ok = bool(h1) and bool(h2) and sum(t["R"] for t in h1) > 0 and sum(t["R"] for t in h2) > 0
            robust = len(tested) >= 5 and stock_share >= 0.6 and halves_ok
            # incubation: trades on days after it was added (new data it was never judged on)
            fwd = [t for t in ts if t.get("entry_date", "")[:10] >= added]
            favg = sum(t["R"] for t in fwd) / len(fwd) if fwd else 0
            if name in grave:
                status = "graveyard"
            elif n >= grave_n and avg < -0.15 and ravg < -0.1:
                status = "graveyard"
                grave[name] = {"date": today, "trades": n, "avg_R": round(avg, 3)}
            elif n < trial_n:
                status = "on trial"
            elif n >= retire_n and ravg < -0.1:
                status = "retired"
            elif prev == "retired" and ravg <= 0:
                status = "retired"                   # only come back once its recent trades make money
            elif avg > 0.05 and ravg > 0 and robust:
                if len(fwd) >= incubate_n and favg > 0:
                    status = "proven"
                elif prev == "proven" and favg > -0.05:
                    status = "proven"                # don't flip back and forth on noise
                else:
                    status = "incubating"
            elif prev == "proven" and avg > 0 and ravg > -0.05:
                status = "proven"
            elif prev == "incubating" and avg > 0 and stock_share >= 0.5:
                status = "incubating"                # small wobble: keep incubating, still quarter size
            else:
                status = "on trial"
            new[name] = {"status": status, "trades": n, "win_rate": round(win, 3), "avg_R": round(avg, 3),
                         "added": added, "new_day_trades": len(fwd), "new_day_avg_R": round(favg, 3),
                         "stocks_tested": len(tested), "stocks_working": round(stock_share, 2)}
            if status != prev:
                why = {"incubating": " - passed the backtest on many stocks; now proving itself on new days",
                       "graveyard": " - lost too much over too many trades; never traded again",
                       "proven": " - also made money on new days"}.get(status, "")
                self.state["log"].append(f"{total} trades in: strategy '{name}' is now {status} "
                                         f"({n} trades, avg {avg:+.2f}R){why}")
        self.state["strategies"] = new
        # which stocks each book strategy works on: stop using a strategy on a stock where it
        # keeps losing (it keeps trading where it wins, so patterns stay on the stocks that suit them)
        pair = {}
        for name, ts in by.items():
            per = {}
            for t in ts:
                per.setdefault(t.get("ticker") or t.get("ctx", {}).get("ticker"), []).append(t["R"])
            for tk, rs in per.items():
                if len(rs) >= 10 and sum(rs) / len(rs) < -0.25:
                    pair[f"{name} | {tk}"] = round(sum(rs) / len(rs), 2)
        oldp = self.state.get("skip_pairs", {})
        for k in set(pair) - set(oldp):
            self.state["log"].append(f"{total} trades in: stopped using {k.replace(' | ', ' on ')} (avg {pair[k]:+.2f}R)")
        self.state["skip_pairs"] = pair

    def strategy_mult(self, setup: str, ticker: str | None = None) -> tuple[float, str]:
        if not setup:
            return 1.0, ""
        if ticker and f"{setup} | {ticker}" in self.state.get("skip_pairs", {}):
            return 0.0, f"strategy '{setup}' keeps losing on {ticker}"
        trial_size = min(0.25, self.cfg.get("strategy_book", {}).get("trial_size", 0.25))
        if setup in self.state.get("graveyard", {}):
            return 0.0, f"strategy '{setup}' is in the graveyard"
        status = self.state.get("strategies", {}).get(setup, {}).get("status", "on trial")
        if status == "proven":
            return 1.0, ""
        if status == "retired":
            import random
            if random.random() < 0.1:
                return trial_size, f"test trade at quarter size for retired strategy '{setup}'"
            return 0.0, f"strategy '{setup}' is retired (it kept losing)"
        return trial_size, f"strategy '{setup}' is {status}: quarter size"

    def _update_stop(self):
        losses = [t for t in self.state["trades"] if t["pnl"] < 0][-20:]
        if len(losses) < 10:
            return
        quick = sum("instant_stop" in t.get("why_lost", []) for t in losses) / len(losses)
        ic = self.cfg["intraday"]
        cur = self.state["min_stop_pct"] or ic["min_stop_pct"]
        if quick > 0.4 and cur < ic["max_stop_pct"]:
            new = round(min(ic["max_stop_pct"], cur + 0.05), 2)
            self.state["min_stop_pct"] = new
            self.state["log"].append(f"{len(self.state['trades'])} trades in: {quick:.0%} of recent losses were "
                                     f"instant stop-outs -> minimum stop raised to {new}% (cap {ic['max_stop_pct']}%)")

    # ----- used before every entry
    def adjust(self, ctx: dict) -> tuple[float, str]:
        smult, swhy = self.strategy_mult(ctx.get("setup"), ctx.get("ticker"))
        if smult == 0:
            return 0.0, swhy
        mult, why = 1.0, []
        for b in buckets(ctx):
            act = self.state["rules"].get(b)
            if act == "skip":
                # keep testing 1 in 5 skipped setups at quarter size, so a rule can be lifted
                # if things change (otherwise it could never find out it was wrong)
                import random
                if random.random() < 0.2:
                    return 0.25 * smult, f"test trade at quarter size despite rule for {b}"
                return 0.0, f"learned to skip {b}"
            if act == "half size":
                mult *= 0.5
                why.append(b)
        mult = max(mult, 0.25) * smult
        msg = ("learned: half size for " + ", ".join(why)) if why else ""
        if swhy:
            msg = (msg + "; " if msg else "") + swhy
        return mult, msg

    def min_stop_pct(self, default: float) -> float:
        return self.state.get("min_stop_pct") or default

    # ----- report
    def report(self, charts_dir: Path):
        trades = self.state["trades"]
        print(f"LEARNING REPORT - {len(trades)} trades studied")
        if not trades:
            print("  Nothing yet. Run the autopilot (or simulate) first.")
            return
        losses = [t for t in trades if t["pnl"] < 0]
        counts = pd.Series([r for t in losses for r in t.get("why_lost", [])]).value_counts()
        print(f"\nWhy the {len(losses)} losing trades lost (a trade can have several reasons):")
        for r, n in counts.items():
            print(f"  {n:>3}x  {REASONS.get(r, 'ordinary loss - setup just did not work')}")
        sc = self.scorecard()
        print("\nScorecard by situation (worst first):")
        print(sc.head(12).round(2).to_string())
        print("\nRules it has learned:")
        for b, a in self.state["rules"].items():
            print(f"  {a:>9}: {b}")
        if not self.state["rules"]:
            print(f"  none yet (needs {self.min_trades}+ trades in a situation that does clearly worse than the rest)")
        if self.state.get("min_stop_pct"):
            print(f"  minimum stop distance now {self.state['min_stop_pct']}%")
        self.book_report()
        if self.state["log"]:
            print("\nHistory of changes:")
            for line in self.state["log"][-10:]:
                print("  " + line)
        self.chart(counts, sc, charts_dir / "lessons.png")
        print(f"\nChart: {charts_dir / 'lessons.png'}")

    def book_report(self):
        try:
            import strategies
            book = strategies.BOOK
        except Exception:
            book = []
        core = [t for t in self.state["trades"] if t.get("ctx", {}).get("setup") in CORE_SETUPS]
        print("\nStrategy book (ideas from other traders, tested on practice charts):")
        stats = self.state.get("strategies", {})
        for name in sorted(CORE_SETUPS):
            r = stats.get(name)
            if r:
                print(f"  {'Soloway ' + name:<30} {r['status']:<10} {r['trades']:>5} trades  won {r['win_rate']:.0%}  "
                      f"avg {r['avg_R']:+.2f}R  | new days: {r.get('new_day_trades', 0)} trades {r.get('new_day_avg_R', 0):+.2f}R")
        for s in book:
            r = stats.get(s.name)
            if r:
                print(f"  {s.name:<30} {r['status']:<10} {r['trades']:>5} trades  won {r['win_rate']:.0%}  "
                      f"avg {r['avg_R']:+.2f}R  | works on {r.get('stocks_working', 0):.0%} of "
                      f"{r.get('stocks_tested', 0)} stocks | new days: {r.get('new_day_trades', 0)} trades "
                      f"{r.get('new_day_avg_R', 0):+.2f}R")
            else:
                print(f"  {s.name:<30} {'on trial':<9}     0 trades  (not tested yet)")
            print(f"      from {s.source}: {s.idea}")
        if self.state.get("graveyard"):
            print("  Graveyard (never traded again): " + ", ".join(self.state["graveyard"]))

    def chart(self, counts, sc, out):
        import matplotlib.pyplot as plt
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(15, 6))
        if len(counts):
            import textwrap
            labels = [textwrap.fill(REASONS.get(r, "ordinary loss"), 45) for r in counts.index][::-1]
            a1.barh(labels, counts.values[::-1], color="#d73027")
        a1.set_title("Why trades lost", loc="left")
        a1.tick_params(axis="y", labelsize=8)
        s = sc[sc["trades"] >= 3]
        if len(s):
            colors = []
            for b in s.index:
                act = self.state["rules"].get(b)
                colors.append("#525252" if act == "skip" else "#fdae61" if act == "half size"
                              else "#1a9850" if s.loc[b, "avg_R"] > 0 else "#d73027")
            a2.barh(s.index, s["avg_R"], color=colors)
            a2.axvline(0, color="#636363", lw=0.8)
        a2.set_title("Average R by situation (grey = now skipped, orange = half size)", loc="left")
        a2.tick_params(axis="y", labelsize=8)
        fig.tight_layout()
        fig.savefig(out, dpi=110)
        plt.close(fig)
