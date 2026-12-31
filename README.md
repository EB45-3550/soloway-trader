# Soloway-Style Stock Trader

A Python program that trades stocks on its own using the rules Gareth Soloway describes publicly, plus a book of well-known strategies from other traders that it tests and learns from. It also reads the news, gives a short outlook for each stock and learns from its losing trades. It draws charts for everything it does.

It trades a **pretend (paper) account by default**. It started with $25,000, and on December 22, 2026 Erik topped it up to an even $100,000 (counted as a deposit, not profit). During market hours a separate **practice account** on the same live prices takes every valid setup, even ones the learner would skip, at quarter size, so it learns from many more trades; the main account's size rules and safety limits don't change. From December 23, 2026, at Erik's request, the practice account also tries a wider stop: up to 0.75% (instead of 0.5%) with a 1.5% quick target, so a win still pays about twice the risk. The daily scorecard shows its trades with stops over 0.5% separately from the rest. The main account stays at a 0.5% stop and 1% target. This is an educational tool, not financial advice. No program can predict the market reliably, and past results don't guarantee future ones.

## Always on (recommended)

Open **"0 Always On"** (Control-click it and choose Open the first time) and leave the window open. Your Mac stays awake while it runs. It then works by itself day and night:
- **Weekdays 9:30 to 4:00:** it paper trades live, using real prices and pretend money.
- **Every morning:** it scans all S&P 500 companies and picks the 40 that move the most among the most heavily traded, and paper trades those plus its usual watchlist and gold.
- **All other times:** it studies the past 5-minute charts of all S&P 500 companies plus 40 other stocks, funds and gold, trading them on paper bar by bar. Each day is studied only once, and every evening it adds the day that just finished.
- **Learning:** live trades and practice trades feed the same memory, so what it learns at night is used the next morning.
- **Report:** it keeps a file called **REPORT.txt** in this folder up to date. To show Claude how it's going, drag REPORT.txt into the chat.

If it hits an error, it waits 5 minutes and carries on. A watchdog restarts it by itself if it ever gets stuck for 30 minutes, for example on a download that never finishes. It keeps the Mac awake while it runs, but a MacBook still sleeps when its lid is closed, so keep it plugged in with the lid open. If the Mac was asleep anyway, it shows a notification when it wakes up and writes the times in REPORT.txt. If the window gets closed, open "0 Always On" again; nothing it learned is lost.

## Gold

Besides stocks, it practice-trades **gold** using gold futures prices (Yahoo symbol `GC=F`), with pretend money. It only trades gold during US market hours, 9:45 to 3:30, with exactly the same rules as the stocks: a stop of 0.5% or less, the 1% daily loss limit, and everything closed by 3:50. Because one ounce of gold costs thousands of dollars, it trades gold in hundredths of an ounce. Gold is also part of the past charts it studies, next to the gold funds GLD and GDX. It is never sent to a real broker.

## Gold overnight account (pretend money, Erik's choice 2026-12-31)

A separate pretend $100,000 account buys GLD (the gold fund) 5 minutes before the close and sells it at
the next morning's open, based on a published study that gold has tended to rise overnight and fall
during the day (Blose, Gondhalekar & Kort, Journal of Economics and Finance, 2018). It has no stop and pays
0.02% on every buy and sale. The main and practice accounts don't change and still close everything by
3:50 pm. Its result in % shows in REPORT.txt under the QQQ scoreboard; the evening test `gold_night.txt`
checks the same rule over the stored 10 years of GLD prices.

## Soloway-style charts

The live page shows a 5-minute and a daily candlestick chart for each market it is trading, redrawn every 5 minutes. Like the charts in Gareth Soloway's videos, they show support and resistance levels, trend lines, the 20, 50 and 200 moving averages, Fibonacci levels, unfilled gaps (shaded yellow), the open trade's entry, stop and target, and chart patterns it finds: **bull and bear flags, double tops and bottoms, ascending and descending triangles, and head and shoulders**. The pattern breakouts are also strategies in the strategy book, and it keeps a record of each strategy on each stock, so it stops using a pattern on a stock where it keeps losing.

## Live dashboard

While "0 Always On" is running, open **http://localhost:8050** in your browser. It opens by itself when the program starts, and "5 Open Live Dashboard" opens it too. It refreshes every 5 seconds and shows:
- what the program is doing right now
- the account value and today's profit or loss
- each open trade with its entry, stop and target
- every trade today, and live activity as it happens
- the equity curve
- why trades lost and the rules it has learned
- the newest charts

Only your Mac can see this page.

## Claude reads the reports by itself

Open **"6 Connect Reports"** once and paste in a GitHub key (the steps are in the chat with Claude). After that, the program sends its report to the `reports` folder on your GitHub page every 15 minutes or so while it's busy, and at the end of every trading day. Every weekday evening, Claude reads the report, works out what went wrong and sends improvements, which your Mac installs by itself. Your safety limits are never loosened.

## Updates install themselves

The program updates itself from github.com/EB45-3550/soloway-trader: when it starts, and then every hour outside market hours. An update only replaces the program files. Your settings, account, journal and lessons stay on your Mac. To check for an update by hand, run `python3 soloway_trader.py update`.

## Easiest way on a Mac (no typing)

1. Install Python from python.org/downloads.
2. In this folder, **right-click "1 Setup and Test"** and choose **Open**. The first time, your Mac asks if you're sure, because it came from the internet: click Open. It installs everything and runs a 10-day test with charts.
3. On a trading day, before 9:30 am, right-click **"2 Start Autopilot"** and choose **Open**. Leave the window open until 4 pm. It also keeps your Mac awake.
4. To test it on the last 50 trading days (stocks and gold), open **"4 Test 50 Days"**. Each test adds to what it has learned.
5. Any time, open **"3 See Results and Lessons"** to see the account and what it has learned.

## Setup by hand (one time)

1. Install Python 3.10 or newer from python.org (tick "Add Python to PATH" on Windows).
2. Open a terminal in this folder and run:

   ```
   pip install -r requirements.txt
   ```

## The main commands

| What you want | Command |
|---|---|
| **Let it trade by itself all day** (leave the window open) | `python soloway_trader.py autopilot` |
| Replay the last 10 trading days to see what it would have done | `python soloway_trader.py simulate --days 10` |
| See why it lost and what it has learned | `python soloway_trader.py lessons` |
| News + outlook for each stock: likely range, bull case, bear case | `python soloway_trader.py outlook` |
| See the account, open trades and win rate | `python soloway_trader.py status` |
| Try any command with sample data (no internet needed) | add `--demo` |
| Choose your own stocks | add `--tickers AAPL,TSLA,SHOP.TO` |

To test it for a week or two: start `autopilot` before 9:30 am New York time each trading day and let it run until 4 pm. It waits for the market to open, then checks every 5 minutes.

## It trades both directions

It buys when a stock is set up to rise, and sells short when it's set up to fall, so it can make money either way. When the daily trend is up it only buys; when the trend is down it only sells short, and in a sideways market it can do both. Short trades follow the same safety rules: a stop of at most 0.5%, and everything is closed by 3:50 pm. To make it buy only, set `"allow_shorts": false` in `config.json`. At a real broker, short selling needs a margin account.

After every test it also lists why it passed on setups, for example no pattern, against the trend, or a stop that would have been too wide.

## How the autopilot protects your money

- **Every trade has a stop loss of 0.5% or less of the share price.** If the chart would need a wider stop, the trade is skipped. The stop is never widened.
- **Quick in and out.** The profit target is 1%, or twice the risk if that is smaller. At +1R it sells half and moves the stop to the entry price, so the rest can't turn into a loss. If a trade goes nowhere within an hour, it closes it.
- **Small positions.** No single trade can lose more than 0.5% of the account. In practice the most a trade can lose is about 0.125%, because each position is at most 25% of the account and the stop is at most 0.5% away.
- **Daily loss limit of 1%.** If the account is down 1% on the day, it closes everything and stops until tomorrow. It also stops for the day after three losing trades.
- **Nothing is held overnight.** Everything is sold by 3:50 pm, so an overnight gap can't jump past a stop.
- **News check every morning.** It skips stocks with earnings coming up. Size is cut in half when there is high-impact news, news that goes against the trade, or a shaky market (S&P 500 trend, VIX fear gauge, US dollar).

To change any of these numbers, edit the `"intraday"` section in `config.json`. For example, set `"max_stop_pct": 1.0` to allow stops up to 1%.

## How it learns from mistakes

Every losing trade gets a diagnosis, written into `journal.csv`. Possible reasons include:
- it was stopped out within minutes (it entered too early)
- it was up and then gave the gain back
- it went nowhere
- it chased a stretched move
- it fought the trend or the market
- the news was against it
- it traded during the choppy first 30 minutes
- the setup was a weaker one

It also records how the price was moving when it entered: calm or wild price swings, the last 30 minutes with or against the trade, heavy or light volume, the opening gap, how far the day had already moved, the day of the week, and whether it was a buy or a short. It keeps a scorecard for each situation, such as each setup type, time of day, trend, news and stock. When a situation does clearly worse than its normal results over 16+ trades, it halves the size of those trades. After 20+ trades of doing much worse, it stops taking them, but it still tests 1 in 5 of them at quarter size, so it can notice if things change and lift the rule. If quick stop-outs keep happening, it widens the minimum stop a little, but never past your 0.5% cap. **Learning only ever makes it more careful, never riskier.** It learns after every single trade, during tests and live. Every test adds to what earlier tests learned, and when the autopilot starts trading live it begins with everything the tests taught it. Run `lessons` to see the reasons, the rules it has learned and a chart.

## It studies many trading strategies, not just Soloway's

Besides the Soloway setups, it has a **strategy book** (`strategies.py`) of well-known strategies from other traders and authors:

| Strategy | Where it comes from |
|---|---|
| Opening-range breakout | Toby Crabel |
| VWAP reclaim | professional day-trader practice |
| Trend pullback ("Holy Grail") | Linda Bradford Raschke |
| RSI-2 dip buy | Larry Connors |
| Bollinger squeeze breakout | John Bollinger |
| Channel breakout | Richard Dennis's Turtle Traders |
| Gap fade | classic gap-fill trading |
| Inside-bar breakout | price-action trading (Al Brooks, Nial Fuller) |
| MACD trend cross | Gerald Appel |
| SuperTrend flip | TradingView community script by KivancOzbilgic |
| Squeeze Momentum | TradingView script by LazyBear (John Carter's TTM Squeeze) |
| WaveTrend cross | TradingView script by LazyBear |
| Williams VIX Fix bottom | TradingView script by ChrisMoody (Larry Williams) |
| Bollinger + RSI | TradingView strategy by ChartArt |
| Flag breakout (bull and bear flags) | classic chart pattern, as Gareth Soloway draws them |
| Double top/bottom break | classic chart pattern (Thomas Bulkowski) |
| Triangle breakout | classic chart pattern (Thomas Bulkowski) |
| Head and shoulders break | classic chart pattern (Thomas Bulkowski) |
| Overnight range breakout (gold only) | gold traders' Asian/London range breakout, moved to the New York open |

It studies each one by trading it on paper, on past charts and live, and runs every strategy through the same steps, like a small trading desk:
- **On trial:** a new strategy trades at **a quarter of the normal size** until it has 30 practice trades.
- **Robustness check:** it must make money on at least 60% of the stocks it was tried on (5 or more stocks), and in both the older and the newer half of its trades. A strategy that only worked on one stock or in one stretch of time doesn't pass.
- **Incubating:** after that, it must also make money on at least 15 trades on new days it had never seen when it was added, still at quarter size.
- **Proven:** only then does it earn normal size. It never goes above normal size.
- **Retired:** if its last 40 trades lost on average, it stops taking them, apart from rare quarter-size tests so it can come back if markets change.
- **Graveyard:** if it lost badly over 80 or more trades, it is never traded again.

When a new strategy is added, the **strategy lab** first tests it on the past days already studied, so it builds a track record over a weekend instead of over months. The live dashboard and REPORT.txt show the strategy book with each strategy's status, trades, win rate and average result.

Every strategy goes through the same safety checks as the Soloway setups: stop of 0.5% or less, aim for 2x the risk, only with the daily trend, the 1% daily loss limit, and nothing held overnight. Long-term investing styles such as value investing or dividend investing don't fit a program that is in and out within the day, so they aren't in the book.

## Charts (in the `charts` folder)

- `day_DATE_TICKER.png`: 5-minute chart of each stock traded that day, with entries (▲) and exits (✕).
- `simulation_equity.png`: account growth during a simulation.
- `lessons.png`: why trades lost, and results by situation.
- `outlook_TICKER.png`: daily chart with the likely range for next week, support and resistance, gap-fill targets and the bull and bear cases.
- `scan_TICKER.png` / `backtest_TICKER.png`: the slower daily-chart version of the strategy.

## The trading rules (from Gareth Soloway's public material)

- **Levels.** It uses only obvious support and resistance and clean trendlines, plus the 20/50 moving averages, Fibonacci 38.2/50/61.8 and RSI.
- **Setups:**
  - break-and-back retest of a broken level
  - double bottom with an engulfing "negation" candle
  - range fade into the middle of the range
- **Confirmation.** It acts only on a closing candle that confirms the setup.
- **Trend.** It trades only with the daily trend.
- **A-setups.** An A-setup lines up with a moving average, a Fibonacci level or a 3+ touch level.
- **Gap fills.** An unfilled gap is the first profit target.
- **From his Verified Investing site:**
  - no new trades during the choppy midday stretch from 11:30 to 2:30
  - every trade aims for at least 2 times what it risks
  - no buying just under an unfilled gap, which acts as a ceiling
  - the 10-year bond yield counts as part of the market check

## Connecting a broker (optional)

Right now the program trades a pretend account and uses free Yahoo Finance prices, which can lag by a few minutes. For trades at a real broker, it supports **Alpaca**, which has a free paper-trading account with real-time prices:
1. Make an account at alpaca.markets and copy your *paper* API keys.
2. In `config.json`, set `"broker": "alpaca"` and paste the keys into `key_id` and `secret_key`.

Each order goes in with its stop loss attached at the broker. That way the stop still works even if your computer or the program shuts down.

If you point `base_url` at a live account, the program warns you and asks you to type YES before trading real money.

Questrade, Wealthsimple and Interactive Brokers aren't connected yet.

## Other commands (daily-chart swing version)

`backtest`, `scan`, `scan --execute` and `manage` run the same strategy on daily charts and hold trades for days instead of minutes.


## Years of price history (optional)

Yahoo gives only about 59 days of 5-minute prices. With a free Massive account (formerly
Polygon.io), the program downloads about 2 years of 5-minute prices for SPY, QQQ, IWM, DIA, GLD and the
most-traded S&P 500 stocks, slowly (5 requests a minute), outside market hours, and picks up where
it left off. Run **7 Connect Price History** once and paste the key. It is price data only and never
trades. The files stay in the `history` folder on this Mac and are never uploaded (Massive's terms:
personal use only). Massive's terms also forbid training AI or machine-learning models on its data,
so this history is used only for backtests and the evening tests, not by the learner. If you ever
close the Massive account, delete the files within 30 days: `python3 history.py delete`.

If you'd rather have 5-minute prices back to 2000 that the program may also learn from, an Alpha
Vantage premium plan (from $49.99 a month) works too: run **7 Connect Price History**, choose 2 and
paste its key. Then the older charts are also studied (deep study), not only used in tests.
