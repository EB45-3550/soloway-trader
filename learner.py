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
ON TRIAL. It earns normal size (PROVEN) only after enough practice trades with a positive
average result, and is RETIRED (skipped, apart from rare quarter-size tests) if it keeps losing.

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
        ("side", "direction")) if ctx.get(key)]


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
        msg = ""
        if reasons:
            msg = "why it lost: " + "; ".join(REASONS.get(r, "ordinary loss, the setup just didn't work") for r in reasons)
        self._update_rules()
        self._update_strategies()
        self._update_stop()
        self.save()
        return msg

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
            others = [t["R"] for t in trades if bucket not in buckets(t.get("ctx", {}))]
            rest = sum(others) / len(others) if others else overall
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
    def _book_cfg(self):
        b = self.cfg.get("strategy_book", {})
        return (b.get("trial_size", 0.25), b.get("trial_trades", 30), b.get("retire_after", 40))

    def _update_strategies(self):
        trial_size, trial_n, retire_n = self._book_cfg()
        by = {}
        for t in self.state["trades"]:
            s = t.get("ctx", {}).get("setup")
            if s and s not in CORE_SETUPS:
                by.setdefault(s, []).append(t)
        old = self.state.get("strategies", {})
        new = {}
        total = len(self.state["trades"])
        for name, ts in by.items():
            n = len(ts)
            avg = sum(t["R"] for t in ts) / n
            win = sum(t["pnl"] > 0 for t in ts) / n
            recent = ts[-retire_n:]
            ravg = sum(t["R"] for t in recent) / len(recent)
            prev = old.get(name, {}).get("status", "on trial")
            if n < trial_n:
                status = "on trial"
            elif n >= retire_n and ravg < -0.1:
                status = "retired"
            elif avg > 0.05 and ravg > 0:
                status = "proven"
            elif prev == "proven" and avg > 0 and ravg > -0.05:
                status = "proven"                    # don't flip back and forth on noise
            else:
                status = "on trial"
            new[name] = {"status": status, "trades": n, "win_rate": round(win, 3), "avg_R": round(avg, 3)}
            if status != prev:
                self.state["log"].append(f"{total} trades in: strategy '{name}' is now {status} "
                                         f"({n} trades, avg {avg:+.2f}R)")
        self.state["strategies"] = new

    def strategy_mult(self, setup: str) -> tuple[float, str]:
        if not setup or setup in CORE_SETUPS:
            return 1.0, ""
        trial_size = self._book_cfg()[0]
        status = self.state.get("strategies", {}).get(setup, {}).get("status", "on trial")
        if status == "proven":
            return 1.0, ""
        if status == "retired":
            import random
            if random.random() < 0.1:
                return trial_size, f"test trade at quarter size for retired strategy '{setup}'"
            return 0.0, f"strategy '{setup}' is retired (it kept losing)"
        return trial_size, f"strategy '{setup}' is on trial: quarter size"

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
        smult, swhy = self.strategy_mult(ctx.get("setup"))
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
        if core:
            avg = sum(t["R"] for t in core) / len(core)
            win = sum(t["pnl"] > 0 for t in core) / len(core)
            print(f"  {'Soloway setups':<30} {'core':<9} {len(core):>5} trades  won {win:.0%}  avg {avg:+.2f}R")
        stats = self.state.get("strategies", {})
        for s in book:
            r = stats.get(s.name)
            if r:
                print(f"  {s.name:<30} {r['status']:<9} {r['trades']:>5} trades  won {r['win_rate']:.0%}  "
                      f"avg {r['avg_R']:+.2f}R")
            else:
                print(f"  {s.name:<30} {'on trial':<9}     0 trades  (not tested yet)")
            print(f"      from {s.source}: {s.idea}")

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
