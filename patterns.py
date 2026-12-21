"""
Chart patterns, found and drawn the way Gareth Soloway marks them up in his videos:
bull and bear flags, double tops and bottoms, ascending and descending triangles,
and head and shoulders.

find_patterns(df) looks at the most recent bars and returns each pattern with the lines
to draw on the chart. The autopilot also writes which patterns were on the chart when it
entered a trade, so the learner can find out which patterns help or hurt.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from soloway_trader import pivots


def _pat(name, bias, lines, label_i, label_p, end_i, note=""):
    return {"name": name, "bias": bias, "lines": lines, "label": (label_i, label_p), "end": end_i, "note": note}


def _flags(df, atr, n, out):
    """Flag: a sharp move (the pole), then a short, tight drift the other way (the flag)."""
    c, h, l = df["Close"].values, df["High"].values, df["Low"].values
    for flag_len in range(5, 21):
        f0 = n - flag_len                       # flag runs f0 .. n-1
        if f0 < 12:
            continue
        for pole_len in (4, 6, 8, 10):
            p0 = f0 - pole_len
            if p0 < 0:
                continue
            move = c[f0 - 1] - c[p0]
            if abs(move) < 3 * atr:
                continue
            fh, fl = h[f0:n], l[f0:n]
            if fh.max() - fl.min() > 0.5 * abs(move):
                continue
            x = np.arange(flag_len)
            slope = np.polyfit(x, c[f0:n], 1)[0]
            bull = move > 0
            if (bull and slope > 0.02 * atr) or (not bull and slope < -0.02 * atr):
                continue                        # a flag drifts against the pole (or sideways)
            ub = np.polyfit(x, fh, 1)
            lb = np.polyfit(x, fl, 1)
            lines = [(p0, c[p0], f0 - 1, c[f0 - 1], "pole"),
                     (f0, ub[1], n - 1, ub[1] + ub[0] * (flag_len - 1), "flag"),
                     (f0, lb[1], n - 1, lb[1] + lb[0] * (flag_len - 1), "flag")]
            name = "bull flag" if bull else "bear flag"
            out.append(_pat(name, "bullish" if bull else "bearish", lines, f0,
                            fh.max() + 0.3 * atr if bull else fl.min() - 0.3 * atr, n - 1,
                            "a break " + ("above" if bull else "below") + " the flag often continues the pole's move"))
            return


def _doubles(df, atr, highs, lows, n, out):
    for pts, kind in ((highs, "top"), (lows, "bottom")):
        recent = [(i, p) for i, p in pts if n - i <= 80]
        for a in range(len(recent) - 1, 0, -1):
            (i2, p2), (i1, p1) = recent[a], recent[a - 1]
            if not (8 <= i2 - i1 <= 70) or abs(p2 - p1) > 0.35 * atr:
                continue
            seg = df.iloc[i1:i2 + 1]
            neck = seg["Low"].min() if kind == "top" else seg["High"].max()
            if abs(neck - (p1 + p2) / 2) < 1.5 * atr:
                continue
            lines = [(i1, p1, i2, p2, "level"), (i1, neck, n - 1, neck, "neckline")]
            out.append(_pat(f"double {kind}", "bearish" if kind == "top" else "bullish", lines, i1,
                            max(p1, p2) + 0.3 * atr if kind == "top" else min(p1, p2) - 0.3 * atr, i2,
                            f"neckline {neck:.2f}"))
            break


def _triangles(df, atr, highs, lows, n, out):
    hs = [(i, p) for i, p in highs if n - i <= 60][-3:]
    ls = [(i, p) for i, p in lows if n - i <= 60][-3:]
    if len(hs) < 2 or len(ls) < 2:
        return
    flat_top = max(p for _, p in hs) - min(p for _, p in hs) <= 0.35 * atr
    flat_bot = max(p for _, p in ls) - min(p for _, p in ls) <= 0.35 * atr
    rising_lows = all(b[1] > a[1] + 0.2 * atr for a, b in zip(ls, ls[1:]))
    falling_highs = all(b[1] < a[1] - 0.2 * atr for a, b in zip(hs, hs[1:]))
    start = min(hs[0][0], ls[0][0])
    if flat_top and rising_lows:
        top = float(np.mean([p for _, p in hs]))
        lines = [(hs[0][0], top, n - 1, top, "resistance"), (ls[0][0], ls[0][1], ls[-1][0], ls[-1][1], "rising lows")]
        out.append(_pat("ascending triangle", "bullish", lines, start, top + 0.3 * atr, max(hs[-1][0], ls[-1][0]),
                        f"flat top {top:.2f} with higher lows"))
    elif flat_bot and falling_highs:
        bot = float(np.mean([p for _, p in ls]))
        lines = [(ls[0][0], bot, n - 1, bot, "support"), (hs[0][0], hs[0][1], hs[-1][0], hs[-1][1], "falling highs")]
        out.append(_pat("descending triangle", "bearish", lines, start, bot - 0.3 * atr, max(hs[-1][0], ls[-1][0]),
                        f"flat bottom {bot:.2f} with lower highs"))


def _head_shoulders(df, atr, highs, lows, n, out):
    hs = [(i, p) for i, p in highs if n - i <= 100]
    for k in range(len(hs) - 1, 1, -1):
        (i1, l), (i2, hd), (i3, r) = hs[k - 2], hs[k - 1], hs[k]
        if hd > max(l, r) + 0.5 * atr and abs(l - r) <= 0.6 * atr and i3 - i1 >= 12:
            t1 = df["Low"].iloc[i1:i2 + 1].min()
            t2 = df["Low"].iloc[i2:i3 + 1].min()
            lines = [(i1, l, i2, hd, "shoulder"), (i2, hd, i3, r, "shoulder"),
                     (i1, t1, n - 1, t1 + (t2 - t1) / max(1, i3 - i1) * (n - 1 - i1), "neckline")]
            out.append(_pat("head and shoulders", "bearish", lines, i2, hd + 0.3 * atr, i3,
                            "a break of the neckline often leads lower"))
            return


def find_patterns(df: pd.DataFrame, lookback: int = 160) -> list[dict]:
    """Chart patterns in the last `lookback` bars. Bar positions are relative to df."""
    if len(df) < 40 or "ATR" not in df:
        return []
    atr = float(df["ATR"].iat[-1])
    if not atr or np.isnan(atr):
        return []
    n = len(df)
    highs, lows = pivots(df, 3, upto=n)
    out: list[dict] = []
    for fn in (lambda: _flags(df, atr, n, out), lambda: _doubles(df, atr, highs, lows, n, out),
               lambda: _triangles(df, atr, highs, lows, n, out), lambda: _head_shoulders(df, atr, highs, lows, n, out)):
        try:
            fn()
        except Exception:
            pass
    return [p for p in out if n - p["end"] <= lookback]


def active_patterns(df: pd.DataFrame, within: int = 6) -> list[str]:
    """Names of patterns that are still 'live' on the latest bar (ended within the last few bars)."""
    n = len(df)
    return sorted({p["name"] for p in find_patterns(df) if n - 1 - p["end"] <= within})


def draw(ax, df_shown: pd.DataFrame, off: int, pats: list[dict]):
    """Draw patterns on a chart whose first shown bar is df position `off`."""
    for p in pats:
        col = "#1a9850" if p["bias"] == "bullish" else "#d73027"
        for i1, p1, i2, p2, kind in p["lines"]:
            if i2 < off:
                continue
            ls = "-" if kind in ("pole", "flag", "shoulder", "level", "rising lows", "falling highs") else "--"
            ax.plot([i1 - off, i2 - off], [p1, p2], color=col, lw=2.2 if kind != "pole" else 1.4, ls=ls, alpha=0.9)
        li, lp = p["label"]
        if li >= off:
            ax.text(li - off, lp, p["name"].upper(), color="white", fontsize=9, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.3", fc=col, ec="none", alpha=0.9))
