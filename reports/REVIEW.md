# Evening reviews by Claude

## 2026-12-21 (Monday) - first review

**What the numbers showed**
- 2,838 trades studied so far: 2,837 practice/study trades and 1 live trade. Won 45.9%, average -0.04R (a very small loss per trade). Nearly break-even, not yet making money.
- Best book strategies (practice): head and shoulders break +0.28R (28 trades, only 3 stocks - too few), opening-range breakout +0.08R (110), MACD trend cross +0.06R (204), Squeeze Momentum +0.03R (191), inside-bar breakout +0.02R (284). Worst: triangle breakout, Bollinger squeeze, gap fade, WaveTrend, VIX Fix (the last three are in the graveyard).
- Time of day: entries 14:30-15:00 were the weakest (713 trades, -0.09R) and 11:00-11:30 next (451, -0.08R); the open and 15:00+ were about flat. The gap is only about 2 standard errors, so I did not act on it yet - worth watching.
- Long vs short: about the same (-0.04R vs -0.04R). Exits: the 1% target and trailing stops make the money; 543 time stops lost -0.19R on average (trades that went nowhere).
- Why losers lost (most common): B-setup (1,288), market in high-risk mode (781), entry far from the level (496), no follow-through (377). The learner has not found any situation clearly worse than the rest, so it has no skip/half-size rules. Minimum stop has climbed to 0.5% (the cap).
- Best/worst stocks (30+ trades): MU, BAC, KO, SLV, CRM best; AMZN, GDX, CAT, GLD, META worst.

**Gold (GC=F)**
- Live today: 1 gold trade. Short at 10:12 on an overnight-range breakout, it never moved our way and the time stop closed it at 11:00: -0.79R, -$1.43.
- Practice on gold: 76 trades, won 45%, average -0.02R. All 76 were shorts, because gold's daily trend has been "down". Best on gold so far: channel breakout (Turtle) 10 trades +0.34R, Bollinger + RSI 10 trades +0.06R, opening-range breakout 11 trades +0.02R. Overnight range breakout (gold) 9 trades -0.18R. All too few to trust.
- Why only one gold trade today (no internet price data here, so this is from the code and the lessons): (1) the daily trend filter throws out every long setup while gold's trend is down; (2) no new entries 11:30-14:30; (3) most of the strategies that fire on gold are "retired" and only take 1 in 10 of their signals as tests; (4) only one gold position at a time; (5) **a bug**: gold's chart keeps only US-hours bars, so the jump from yesterday's 16:00 bar to today's 9:30 bar looked like an "unfilled gap" even though gold traded through that price overnight. That fake gap could block trades (the "unfilled gap ceiling" rule). Fixed tonight (see below). The other reasons are safety/quality rules and stay.

**Strategy statuses**
- No strategy is incubating or proven yet. None passes the robustness check (needs +0.05R average, positive on 60% of 5+ stocks and in both halves of time).
- On trial (quarter size): channel breakout (Turtle), inside-bar breakout, SuperTrend flip, Squeeze Momentum, Bollinger + RSI, double top/bottom break, triangle breakout, head and shoulders break, overnight range breakout (gold), and the new overnight false break (gold).
- Retired (recent 40 trades lost): opening-range breakout, VWAP reclaim, Holy Grail, RSI-2, Bollinger squeeze, MACD trend cross, flag breakout.
- Graveyard: gap fade, Williams VIX Fix bottom, WaveTrend.
- Note: all strategies were "added" 2026-12-20, so incubation only counts trades from new days. While only gold trades live (until 12-27), stock strategies can't earn new-day trades.

**What I changed and why**
1. `news_outlook.unfilled_gaps`: for gold (any chart with the overnight range columns), the gap between yesterday's last bar and today's first bar is ignored when the overnight session already traded through it. Real gaps (price jumped past the whole night's range) still count. This removes a false "ceiling" that could block gold trades; it is a data fix, not a looser safety rule.
2. `learner.py`: a retired strategy now stays retired until its recent trades are actually positive. Before, "flag breakout" flipped between retired and on trial six times in 70 trades on tiny wobbles around -0.1R. This only makes it more careful.
3. Live report now lists "Setups seen but passed over" for the day, by market and reason (daily trend, stop cap, gap ceiling, retired strategy, discipline rules...). Saved in passed_over.json on the Mac and shown in REPORT.txt, so the next review can say exactly why gold was skipped instead of guessing.

**New strategy studied (Monday = gold)**
- Added **overnight false break (gold)**: when gold pokes past its overnight (Asian/London) high or low after the New York open and then closes back inside the range, trade back into the range, stop just past the poke. First poke only, before 11:30, gold only (returns nothing without the ON_High column). It is the opposite idea of the overnight range breakout, which has been losing, so the two will be compared side by side. Starts on trial at quarter size and will stay at quarter size (gold-only can't pass the 5-stock robustness check).
- Sources: TradingView "XAUUSD Fake Breakout Reversal Strategy" by SunAlgo (https://tw.tradingview.com/script/wkMI2EXz-XAUUSD-Fake-Breakout-Reversal-Strategy-SunAlgo) and "Session Liquidity Reversion Strategy (Asia Range False Breakout)" (https://br.tradingview.com/script/uHN2BQiV-Session-Liquidity-Reversion-Strategy-Asia-Range-False-Breakout). The exact stop/target numbers there aren't published, so the program uses its own 0.5% stop cap and 2x target.

**Tests**: imports OK; `simulate --demo --days 5` ran; the new strategy and gap fix were checked on a made-up gold chart with an overnight range.

## 2026-12-22 (Tuesday)

**Running count of ideas and strategies tried: 10** (no new one tonight).

**Cost change:** from 2026-12-23 every trade also pays slippage on the exit. All days below are before that (marked * in the scorecard). The 3,000 study trades in tonight's lessons upload already carry exit_cost=true. The Mac's own older trades without exit cost average -0.037R as recorded and -0.077R with the exit cost added. So old and new days are not directly comparable: expect about 0.04R lower from tomorrow.

**Scorecard**
- Main account: 12-21: 1 trade, 0% won, -0.79R. 12-22: 29 trades, 48% won, +0.01R. 5-day: 47% won, -0.02R. That is the first day near break-even, but 29 trades is far too few to call it better. P&L -$11.26 for the day, account $100,000.12.
- Practice account: 12-22: 114 trades, 45% won, -0.06R (5-day the same; first day).
- Study (newest 3,000 trades, 146 stocks P-W, 52 days 10-08 to 12-21, with exit cost): 44% won, -0.081R.
- Better: the main account went from -0.79R to +0.01R. Worse: nothing measurable yet (only one or two live days).
- Main-account trades are tiny ($1-7 risk each, 0.12% risk in total all day). This is by design: quarter size for trial/retired strategies times 0.5 for the high-risk market times the news/lean halvings. It also explains "position size came out to zero shares" on SPY/QQQ. These are safety rules, so I left them alone.

**Main live trades 12-22 by strategy (too few to judge):** flag breakout 9 trades, -0.36R (all 4 morning bear flags in the 10:15-10:45 window lost, then 2 won). break-and-back 4, +0.40R. RSI-2 4, +0.51R. Channel breakout 2, -1.00R. The 14:30-15:05 longs were 7 losses out of 8. Exits: 12 stops at -1R; targets and trails made the money. Flag breakout and channel breakout went to the graveyard during the day.

**Study trades by setup (3,000, with exit cost):** RSI-2 623 trades -0.075R, break-and-back 575 -0.041R, inside-bar 397 -0.118R, Bollinger+RSI 372 -0.024R, MACD 249 -0.075R, SuperTrend 215 -0.169R, Squeeze 163 -0.059R, Holy Grail 126 -0.261R, VWAP reclaim 103 -0.083R, double-top 65 -0.001R, ORB 61 -0.028R. No setup is positive after costs.
- **Chart pattern at entry:** none 2,500 trades -0.063R; bull flag 141 -0.274R (older half longs -0.11, newer -0.48: not stable); double top 80 -0.324R (older -0.37, newer -0.28: consistent but only 80 trades); bear flag 124 -0.046R; double bottom 95 -0.098R; head and shoulders 54 -0.077R. Too few trades to act on. The learner already tracks "chart pattern" situations and will halve or skip one by itself if it gets clearly worse.
- **Time of day:** 09:xx -0.022R (319 trades), 10:xx -0.053R (878), 11:xx -0.100R (495), 14:xx -0.084R (689), 15:xx -0.130R (619). The late entries are the weakest again, same as yesterday.
- **Side:** long -0.080R, short -0.081R.
- **Exit reason:** stop 1,073 at -1.04R; time stop 435 at -0.22R (older -0.25, newer -0.20); end of day +0.26R; trail +0.77R; target +1.50R.
- **Why losers lost:** B-setup 1,396, against the market 919, far from the level 717, late day 349, no follow-through 314, opening chop 308, gave back 290, instant stop 229.
- **Stocks (25+ trades):** best SN +0.35R, PRU +0.33R, VRTX/SBAC +0.16R. Worst SBUX -0.48R, VTRS -0.45R, SWK -0.44R, OXY -0.30R. 25-47 trades each, so this is mostly noise.

**Gold (GC=F):** live main 12-21: 1 trade, overnight range breakout short, -0.79R. 12-22: 1 trade, break-and-back short, +0.24R (time stop). One long gold setup was passed over because it went against the daily trend. Overnight range breakout (gold): on trial, 10 trades, -0.22R. Overnight false break (gold): on trial, 2 trades, +0.65R. None of tonight's 3,000 uploaded study trades are gold.

**Strategy statuses (from REPORT.txt):**
- On trial: SuperTrend flip (980 trades -0.07R; new days 34 trades -0.01R), overnight range breakout (gold), overnight false break (gold).
- Retired, because their recent trades lose: break-and-back, double-top, range-fade, ORB (+0.00R over 259, works on only 41% of stocks), VWAP reclaim, Holy Grail, RSI-2, inside-bar, MACD, Squeeze, Bollinger+RSI, double top/bottom break, triangle, head and shoulders.
- Graveyard: gap fade, VIX Fix, WaveTrend, Bollinger squeeze, flag breakout, channel breakout (Turtle), double-bottom.
- Nothing is incubating or proven, and nothing passes the robustness check.

**Evening tests (all finished today, except the long-history tests, which have no data yet)**
- Market health (55 days, 8,081 trades; cut-offs set before 11-12): six-sign score sizing newer half -0.153R vs current rule -0.115R. The score was worse on the newer days. No recommendation.
- Noise band (59 days): SPY +0.057%/trade, luck 0.28; QQQ +0.089%, luck 0.22; with Erik's stop: SPY luck 0.33, QQQ luck 0.24. On 2 years of 1-hour bars: SPY -0.058%/trade, QQQ -0.001%/trade, both losing vs buy-and-hold. Not proven.
- Trend Join (503 stocks, 59 days): 270 trades, 4% won, -0.506%/trade; older half -0.495%, newer -0.517%. Clearly a loser.
- QQQ opening-range breakout (59 days): buy-only with the video's stop -0.026%/trade (luck 0.57); with 0.5% cap +0.036% (luck 0.38); two-sided +0.048-0.065% (luck 0.30-0.36). It beats the baseline (buy at 10:00 every day: -0.321%), but it is not proven.
- Random entries (Benjamini-Hochberg): Bollinger+RSI (849 trades, edge +0.19R, luck 0.000) and WaveTrend (100, +0.26R, luck 0.001) beat random entries, but both still lose in R (-0.016R and -0.025R), so "beats random" here means only "loses less than random". 13 strategies are WORSE than random, including break-and-back, inside-bar, MACD, Squeeze, Holy Grail, SuperTrend, flag and channel breakout.
- Let winners run (8,081 trades, 55 days): -0.097R vs -0.100R as traded (gap +0.003R, luck 0.54); older half +0.006R, newer half -0.001R. No difference. No recommendation.
- Agreement: other-family agreement looked good on the older days (+0.188R, luck 0.000) but vanished on the newer days (-0.018R, luck 0.66). Not reliable, and its luck figures count trades separately, so they are too optimistic.
- Bottoming tail (503 symbols, about 20 years of daily bars): next day -0.211% vs ordinary days -0.028%; worse in both halves (older -0.284%, newer -0.088%). Clearly not an edge.
- Long-history tests (ideas_long): no long price history yet. The REPORT says "Long price history: not connected yet". Erik needs to run "7 Connect Price History".
- No "WARNING - times nothing ran" in tonight's report.

**Recommendation:** none. No evening test passes luck below 1%, holding in both halves, beating its baseline and making money after full costs.

**Trading-rule change tonight: none.** No cause with 30+ trades holds up in both halves and is not already handled by the learner. The double-top-on-screen bucket (-0.32R over 80 trades, both halves negative) is the closest candidate. I left it to the learner rather than hand-tune it.

**Bug fixes**
1. `report_upload.py`: the uploaded lessons.json held only the newest 3,000 trades. The deep study adds thousands of trades a night, so every live trade (main and practice) was pushed out and tonight's file had zero trades with ctx.acct. It now uploads the newest 3,000 study trades plus the newest 3,000 live trades, in their original order. This does not touch trading. The fresh reviewer's verdict was OK: it handles a missing or None ctx, keeps the order and is bounded at 6,000 trades. Its one nit, a stale comment, is fixed.
2. Noted, not fixed: reports/practice_today.json has never been uploaded, although the scorecard shows 114 practice trades today. The upload code is there, so the Mac's running copy is probably older than the files on GitHub. It should appear once the program restarts after updating itself. I'll check tomorrow.

**Read tonight (Tuesday = stock day trading):** Zarattini & Aziz (2023), "Volume Weighted Average Price (VWAP): The Holy Grail for Day Trading Systems" (https://concretumgroup.com/volume-weighted-average-price-vwap-the-holy-grail-for-day-trading-systems/). The rule: on QQQ/TQQQ 1-minute bars, be long when price is above VWAP and short when below, flipping on every cross. The paper reports large returns. A QuantConnect replication ("not so fast", https://www.quantconnect.com/forum/discussion/16706/bear-bull-traders-039-paper-on-quot-the-holy-grail-quot-not-so-fast/) found the result depends on the leveraged fund, the 1-minute bars and low costs. Our own "VWAP reclaim" is a close cousin, and it is retired (-0.09R over 408 trades) and no better than random entries. I'm not adding it: there is no new reason it would work on 5-minute bars with a 0.5% stop and full costs.

**Predictions vs actual for strategies added earlier:** overnight false break (gold), added 2026-12-21, had no written prediction (it was added before that rule existed). So far 2 trades, +0.65R: too few to compare.

**Tests:** all imports OK; `simulate --demo --days 5` ran without errors.
