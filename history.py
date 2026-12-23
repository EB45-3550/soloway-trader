"""
Long price history: years of 5-minute bars stored on this Mac, from whichever data provider is
connected (price data only - nothing here ever places orders).

Yahoo only gives about 59 days of 5-minute prices. A history provider fills in years more so the
program can study years of charts instead of weeks. The provider is a small adapter (see SOURCES);
everything else - storing, loading, the deep study and the evening tests - doesn't care which one.

  * Keys are entered once in the Mac's Terminal window (never in chat) and saved in config.json
    on this Mac only, under "price_history" - a separate place from the broker settings, so adding
    them can never switch on trading anywhere. The broker setting stays "paper". Nothing here is
    ever uploaded.
  * Outside market hours the program downloads, a bit at a time, 5-minute bars from 4:00 to 16:00
    New York time (premarket included) for SPY, QQQ, IWM, DIA, GLD (gold ETF, a stand-in for gold)
    and the 100 most-traded S&P 500 stocks, then 100 more at a time while there is room.
    Files: history/<TICKER>/<YEAR>.csv.gz (about 1 MB per stock-year). It pauses while the disk has
    less than 10 GB free, or when the history folder reaches HISTORY_MAX_GB.
"""
from __future__ import annotations

import gzip
import io
import json
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DIR = HERE / "history"
ALPACA_API = "https://data.alpaca.markets/v2/stocks/bars"
FIRST_YEAR = 2000
ETFS = ["SPY", "QQQ", "IWM", "DIA", "GLD"]
STEP = 100                    # stocks added per round
HISTORY_MAX_GB = 8.0
MIN_FREE_GB = 10.0
ET = "America/New_York"
_last_call = [0.0]


def settings(cfg: dict) -> dict:
    return cfg.get("price_history") or {}


def keys(cfg: dict) -> tuple[str, str] | None:
    a = settings(cfg)
    if a.get("source") in SOURCES and a.get("key_id"):
        return a["key_id"], a.get("secret_key", "")
    return None


# ------------------------------------------------------------------ provider: Alpaca (on hold:
# its sign-up doesn't accept people in Canada)
def _alpaca_get(cfg, params):
    import requests
    k = keys(cfg)
    h = {"APCA-API-KEY-ID": k[0], "APCA-API-SECRET-KEY": k[1]}
    for attempt in range(6):
        wait = 0.35 - (time.time() - _last_call[0])         # stay under 200 requests a minute
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
        r = requests.get(ALPACA_API, headers=h, params=params, timeout=60)
        if r.status_code == 429:
            time.sleep(10 * (attempt + 1))
            continue
        if r.status_code >= 300:
            raise RuntimeError(f"Alpaca said {r.status_code}: {r.text[:200]}")
        return r.json()
    raise RuntimeError("Alpaca kept saying 'too many requests'")


def _alpaca_fetch(cfg, ticker: str, start: datetime, end: datetime) -> pd.DataFrame:
    feed = settings(cfg).get("feed", "sip")
    rows, token = [], None
    while True:
        p = {"symbols": ticker, "timeframe": "5Min", "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
             "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 10000, "adjustment": "all",
             "feed": feed, "sort": "asc"}
        if token:
            p["page_token"] = token
        j = _alpaca_get(cfg, p)
        rows += (j.get("bars") or {}).get(ticker, [])
        token = j.get("next_page_token")
        if not token:
            break
    if not rows:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df["t"], utc=True)
    return df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})


# ------------------------------------------------------------------ provider: Massive (formerly Polygon.io)
# Free "Stocks Basic" plan: 2 years of history, about 5 requests a minute. Paid plans: 5 years
# (Starter), 10 years (Developer), all since 2003 (Advanced), no call limit. One key either way.
# Terms (massive.com/legal/market-data-terms-of-service): personal use only, never shared (so the
# files stay on this Mac and are never uploaded), delete within 30 days if the account ends
# ("python3 history.py delete"), and the data may not be used to train an AI or machine-learning
# model - so it is used for backtests and the evening tests only, never fed to the learner.
MASSIVE_API = "https://api.massive.com/v2/aggs/ticker/{t}/range/5/minute/{a}/{b}"
MASSIVE_GAP = [0.25]         # seconds between requests: paid plans have no call limit; slows to
                             # 12.5 s (5 a minute) by itself if Massive says "too many requests"
MASSIVE_YEARS = 10           # how far back to ask; older than the plan allows simply comes back empty


MASSIVE_PLAN = "_massive_plan.json"   # what the stock plan really allows (found out by trying)


def massive_plan() -> dict:
    try:
        return json.loads((DIR / MASSIVE_PLAN).read_text())
    except Exception:
        return {}


def _save_plan(p: dict):
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / MASSIVE_PLAN).write_text(json.dumps(p))


def massive_cutoff():
    """Earliest date the stock plan has allowed, or None if no limit has been seen."""
    p = massive_plan()
    return datetime.fromisoformat(p["earliest"]) if p.get("earliest") else None


def _massive_recheck(cfg, log=print):
    """Once a week, if the plan was limited, try one older week of SPY: if it now comes back
    (plan upgraded), lift the limit and re-download the years that were cut short."""
    p = massive_plan()
    if not p.get("earliest") or time.time() - p.get("checked", 0) < 7 * 86400:
        return
    p["checked"] = time.time()
    _save_plan(p)
    import requests
    a = datetime.fromisoformat(p["earliest"]) - timedelta(days=200)
    url = MASSIVE_API.format(t="SPY", a=a.strftime("%Y-%m-%d"), b=(a + timedelta(days=6)).strftime("%Y-%m-%d"))
    try:
        r = requests.get(url, params={"adjusted": "true", "limit": 50000, "apiKey": settings(cfg)["key_id"]}, timeout=60)
    except Exception:
        return
    if r.status_code == 200 and (r.json().get("results") or []):
        for name in p.get("partial", []):
            try:
                (DIR / name).unlink()
            except Exception:
                pass
        _save_plan({})
        log("Price history: the Massive plan now allows older prices - downloading the earlier years.")


def _massive_fetch(cfg, ticker: str, start: datetime, end: datetime) -> pd.DataFrame:
    import requests
    key = settings(cfg)["key_id"]
    years = int(settings(cfg).get("years", MASSIVE_YEARS))
    start = max(start, datetime.now(timezone.utc) - timedelta(days=int(365.25 * years) - 2))
    if massive_cutoff():
        start = max(start, massive_cutoff())
    rows, a = [], start
    while a < end:
        b = min(a + timedelta(days=40), end)       # about 40 days stays under the 50,000-minute cap
        url = MASSIVE_API.format(t=ticker, a=a.strftime("%Y-%m-%d"), b=(b - timedelta(days=1)).strftime("%Y-%m-%d"))
        params = {"adjusted": "true", "sort": "asc", "limit": 50000, "apiKey": key}
        while url:
            for attempt in range(6):
                wait = MASSIVE_GAP[0] - (time.time() - _last_call[0])
                if wait > 0:
                    time.sleep(wait)
                _last_call[0] = time.time()
                r = requests.get(url, params=params, timeout=60)
                if r.status_code == 429:
                    MASSIVE_GAP[0] = 12.5            # free plan: 5 requests a minute
                    time.sleep(60)
                    continue
                break
            if r.status_code == 403 and a < datetime.now(timezone.utc) - timedelta(days=700) \
                    and not massive_cutoff():
                # older than this plan allows (the free stock plan gives 2 years): remember it, so
                # no calls are wasted on older years, and jump to where the plan's data starts
                cut = datetime.now(timezone.utc) - timedelta(days=int(365.25 * 2) - 2)
                _save_plan({"earliest": cut.isoformat(), "checked": time.time(), "partial": []})
                log_note = f"Massive's stock plan only allows prices back to {cut:%Y-%m-%d}"
                print(log_note)
                url = None
                b = max(b, cut)
                break
            if r.status_code >= 300:
                raise RuntimeError(f"Massive said {r.status_code}: {r.text[:200]}")
            j = r.json()
            rows += j.get("results") or []
            url = j.get("next_url")
            params = {"apiKey": key}
        a = b
    if not rows:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df["t"], unit="ms", utc=True)
    return df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})


# ------------------------------------------------------------------ provider: Alpha Vantage (paid premium plan)
# 5-minute history back to January 2000, one month per request, 75 requests a minute on the
# cheapest premium plan. Terms (alphavantage.co/terms_of_service): personal, non-commercial use,
# including research and testing; nothing against learning from it; never shared with others.
AV_API = "https://www.alphavantage.co/query"
AV_GAP = 0.85


def _av_fetch(cfg, ticker: str, start: datetime, end: datetime) -> pd.DataFrame:
    import requests
    key = settings(cfg)["key_id"]
    parts = []
    m = datetime(start.year, start.month, 1)
    while m < end.replace(tzinfo=None):
        for attempt in range(5):
            wait = AV_GAP - (time.time() - _last_call[0])
            if wait > 0:
                time.sleep(wait)
            _last_call[0] = time.time()
            r = requests.get(AV_API, params={"function": "TIME_SERIES_INTRADAY", "symbol": ticker.replace("-", "."),
                                             "interval": "5min", "month": m.strftime("%Y-%m"), "outputsize": "full",
                                             "extended_hours": "true", "adjusted": "true", "datatype": "csv",
                                             "apikey": key}, timeout=60)
            text = r.text
            if r.status_code == 200 and text.startswith("timestamp"):
                x = pd.read_csv(io.StringIO(text), index_col=0)
                x.index = pd.to_datetime(x.index).tz_localize(ET, ambiguous="NaT", nonexistent="NaT")
                x = x[x.index.notna()]
                parts.append(x.rename(columns=str.title))
                break
            if "rate limit" in text.lower() or "frequency" in text.lower() or r.status_code == 429:
                time.sleep(20)
                continue
            if "invalid api call" in text.lower() or "no data" in text.lower():
                break                                   # e.g. the stock didn't trade yet that month
            raise RuntimeError(f"Alpha Vantage said: {text[:200]}")
        m = datetime(m.year + (m.month == 12), m.month % 12 + 1, 1)
    if not parts:
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    df = pd.concat(parts).sort_index()
    return df[~df.index.duplicated()]


SOURCES = {   # name -> (fetch function, first year it has, may the learner study it?)
    "alphavantage": (_av_fetch, 2000, True),
    "massive": (_massive_fetch, datetime.now().year - MASSIVE_YEARS, False),
    "alpaca": (_alpaca_fetch, 2016, True),           # on hold: sign-up not open to Canada
}


def learning_allowed(cfg) -> bool:
    """False when the provider's terms forbid training models on its data (Massive)."""
    s = settings(cfg).get("source")
    return bool(s in SOURCES and SOURCES[s][2])


def fetch(cfg, ticker: str, start: datetime, end: datetime) -> pd.DataFrame:
    """5-minute bars between start and end (UTC), 4:00-16:00 New York time, from the connected provider."""
    fn = SOURCES[settings(cfg)["source"]][0]
    df = fn(cfg, ticker, start, end)
    if not len(df):
        return pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
    df.index = pd.DatetimeIndex(df.index).tz_convert(ET)
    df = df[["Open", "High", "Low", "Close", "Volume"]]
    hm = df.index.strftime("%H:%M")
    return df[(hm >= "04:00") & (hm < "16:00") & (df.index.dayofweek < 5)]


def _file(t, year):
    return DIR / t.replace("/", "-") / f"{year}.csv.gz"


def load(ticker: str, start=None, end=None, premarket: bool = False) -> pd.DataFrame | None:
    """Stored 5-minute bars (New York time). Regular hours only unless premarket=True."""
    d = DIR / ticker.replace("/", "-")
    if not d.exists():
        return None
    parts = []
    for f in sorted(d.glob("*.csv.gz")):
        y = int(f.name[:4])
        if start is not None and y < pd.Timestamp(start).year:
            continue
        if end is not None and y > pd.Timestamp(end).year:
            continue
        try:
            x = pd.read_csv(f, index_col=0)
            x.index = pd.to_datetime(x.index, utc=True).tz_convert(ET)
            parts.append(x)
        except Exception:
            continue
    if not parts:
        return None
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    if not premarket:
        hm = df.index.strftime("%H:%M")
        df = df[(hm >= "09:30") & (hm < "16:00")]
    if start is not None:
        df = df[df.index >= pd.Timestamp(start, tz=ET)]
    if end is not None:
        df = df[df.index < pd.Timestamp(end, tz=ET)]
    return df if len(df) else None


def bars(ticker: str, cfg, demo: bool, days: int = 59) -> pd.DataFrame | None:
    """Regular-hours 5-minute bars: the long stored history (if any) joined with Yahoo's recent days."""
    from autopilot import get_intraday
    recent = get_intraday(ticker, cfg, demo, days)
    old = None if demo else load(ticker)
    if old is None:
        return recent
    if recent is None:
        return old
    df = pd.concat([old[old.index < recent.index[0]], recent[["Open", "High", "Low", "Close", "Volume"]]])
    return df


def stored() -> list[str]:
    if not DIR.exists():
        return []
    return sorted(p.name for p in DIR.iterdir() if p.is_dir() and any(p.glob("*.csv.gz")))


def size_gb() -> float:
    if not DIR.exists():
        return 0.0
    return sum(f.stat().st_size for f in DIR.rglob("*.csv.gz")) / 1e9


def wanted(cfg) -> list[str]:
    """ETFs, then the most-traded S&P 500 stocks, 100 more each round once a round is complete."""
    try:
        liquid = json.loads((HERE / "picks.json").read_text()).get("liquid") or []
    except Exception:
        liquid = []
    if not liquid:
        from sp500 import SP500
        liquid = list(SP500)
    order = ETFS + [t for t in liquid if t not in ETFS]
    have = set(stored())
    n = STEP
    while n < len(order) and all(t in have for t in order[:len(ETFS) + n]):
        n += STEP
    return order[:len(ETFS) + n]


def status(cfg) -> str:
    if not keys(cfg):
        return "Long price history: not connected yet (only Yahoo's ~59 days of 5-minute prices)."
    s = stored()
    years = sorted({int(f.name[:4]) for t in s for f in (DIR / t).glob("*.csv.gz")})
    rng = f"{years[0]}-{years[-1]}" if years else "none yet"
    first = None
    if "SPY" in s:                               # the real first day with prices, not just file names
        for y in years:
            try:
                d = pd.read_csv(DIR / "SPY" / f"{y}.csv.gz", index_col=0, nrows=1)
                if len(d):
                    first = str(d.index[0])[:10]
                    break
            except Exception:
                pass
    extra = f", prices from {first}" if first else ""
    if settings(cfg).get("source") == "massive" and massive_cutoff():
        extra += f" (the Massive stock plan only allows back to {massive_cutoff():%Y-%m-%d})"
    return (f"Long price history ({settings(cfg).get('source')}): {len(s)} stocks, years {rng}{extra}, "
            f"{size_gb():.2f} GB on disk.")


def download_step(cfg, minutes: float = 10.0, log=print) -> int:
    """Download missing stock-years for up to `minutes`. Returns how many files it saved."""
    try:                     # pick up keys entered with "7 Connect Price History" without a restart
        disk = json.loads((HERE / "config.json").read_text()).get("price_history")
        if disk:
            cfg["price_history"] = disk
    except Exception:
        pass
    if not keys(cfg):
        return 0
    free = shutil.disk_usage(HERE).free / 1e9
    if free < MIN_FREE_GB or size_gb() >= HISTORY_MAX_GB:
        return 0
    try:
        import watchdog
    except Exception:
        watchdog = None
    now = datetime.now(timezone.utc)
    this_year = now.year
    t0, saved = time.time(), 0
    first_year = SOURCES[settings(cfg)["source"]][1]
    if settings(cfg)["source"] in ("massive", "alphavantage"):
        minutes = max(minutes, 30)               # long downloads: give them longer turns
    massive = settings(cfg)["source"] == "massive"
    if massive:
        _massive_recheck(cfg, log)
    for t in wanted(cfg):
        for year in range(max(FIRST_YEAR, first_year), this_year + 1):
            cut = massive_cutoff() if massive else None
            if cut and year < cut.year:
                continue                         # the plan doesn't allow these years
            f = _file(t, year)
            fresh = 20 * 3600 if settings(cfg)["source"] != "massive" else 6 * 24 * 3600
            if f.exists() and (year < this_year or time.time() - f.stat().st_mtime < fresh):
                continue
            if time.time() - t0 > minutes * 60:
                return saved
            if watchdog:
                watchdog.beat(f"price history {t} {year}")
            start = datetime(year, 1, 1, tzinfo=timezone.utc)
            end = min(datetime(year + 1, 1, 1, tzinfo=timezone.utc), now - timedelta(minutes=20))
            try:
                df = fetch(cfg, t, start, end)
            except Exception as e:
                log(f"Price history: {t} {year} failed: {e}")
                return saved
            cut = massive_cutoff() if massive else None
            if cut and year < cut.year:
                continue                         # just found out the plan doesn't reach this year
            f.parent.mkdir(parents=True, exist_ok=True)
            buf = io.StringIO()
            df.to_csv(buf)
            with gzip.open(f, "wt") as g:
                g.write(buf.getvalue())
            saved += 1
            cut = massive_cutoff() if massive else None
            if cut and year <= cut.year:              # cut short by the plan: redo if it's upgraded
                p = massive_plan()
                name = f"{t}/{f.name}"
                if name not in p.get("partial", []):
                    p.setdefault("partial", []).append(name)
                    _save_plan(p)
    return saved


def connect(source: str):
    """Ask for the provider's keys in the Terminal window, test them, save them on this Mac."""
    import getpass
    if source not in SOURCES:
        print(f"Unknown price-history provider '{source}'.")
        return
    cfg_path = HERE / "config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    broker_before = cfg.get("broker", "paper")
    print(f"This connects {source} for PRICE HISTORY ONLY. It never trades.")
    print("Paste each key and press Return. (Nothing shows on screen while you paste. That's normal.)")
    kid = getpass.getpass("Key: ").strip()
    sec = getpass.getpass("Secret (press Return if there is none): ").strip()
    if not kid:
        print("No key entered. Nothing changed.")
        return
    test = {"price_history": {"source": source, "key_id": kid, "secret_key": sec}}
    try:
        day = datetime.now(timezone.utc) - timedelta(days=30)
        df = fetch(test, "SPY", day, day + timedelta(days=4))
        if not len(df):
            raise RuntimeError("no prices came back")
    except Exception as e:
        print(f"\nThose keys didn't work: {e}")
        return
    cfg["price_history"] = test["price_history"]
    cfg["broker"] = broker_before            # never changed by this
    cfg_path.write_text(json.dumps(cfg, indent=2))
    print(f"\nConnected ({len(df)} test bars). The program will now download years of price history")
    print("by itself, outside market hours. Trading stays in the practice accounts.")


def delete():
    """Remove all downloaded price history (for example within 30 days of ending the account)."""
    if DIR.exists():
        shutil.rmtree(DIR)
    print("All downloaded price history deleted.")


if __name__ == "__main__":
    import sys
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if not arg:
        print("Which price-history provider is this key for?")
        print("  1 = Massive (free plan, 2 years, testing only)")
        print("  2 = Alpha Vantage (paid plan, back to 2000, the program can learn from it)")
        arg = {"1": "massive", "2": "alphavantage"}.get(input("Type 1 or 2 and press Return: ").strip(), "")
    if arg == "delete":
        delete()
    elif arg:
        connect(arg)
    else:
        print("Nothing changed.")
