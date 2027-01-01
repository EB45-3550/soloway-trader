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

## 2026-12-23 (Wednesday)

**Running count of ideas and strategies tried: 12** (no new one tonight; the two-close breakout was the 11th, the daily-range target filter the 12th).

**Cost change:** from today every trade also pays slippage on the exit (exit_cost=true on all of today's live trades). Today's results are about 0.04R lower than they would have been under the old costs - not a real drop. Older days are marked * below. The 3,000 older Mac trades average -0.037R as recorded, -0.077R with the exit cost added.

**Scorecard (REPORT.txt)**
- Main: *12-22: 29 trades, 48% won, +0.01R. 12-23: 25 trades, 48% won, -0.13R. 5-day: 47% won, -0.07R (was -0.02R). Same win rate, average R lower. Roughly 0.04R of the drop is the new exit cost; the rest is ordinary noise on 25 trades. Account $99,991 (-0.02%).
- Practice: *12-22: 114 trades, 45% won, -0.06R. 12-23: 168 trades, 42% won, -0.14R. 5-day: 43% won, -0.11R. Worse on both measures. About 0.04R of it is the cost change.
- Practice wider-stop trial (since the mid-day restart): stops of 0.5% or less, 97 trades, 48% won, +0.03R. Stops over 0.5%, 11 trades, 45% won, -0.11R. Eleven trades are far too few to judge. The 10-year STOP LIMIT COMPARISON (only SPY and QQQ done so far, every 3rd day, raw setups): 0.5% stop -0.363R, 0.75% -0.351R, 1.0% -0.349R; 0.5%/1% target -0.362R vs 0.75%/1.5% target -0.350R; 0 good years out of 10 for every one. The wider stop is about 0.01R less bad, which is no real difference. No recommendation yet. Keeping or ending the trial is Erik's call.
- Better: nothing clearly. Worse: average R in both accounts, partly the cost change.

**Live trades in lessons.json (main 47 since 12-22; practice 302 since 12-22, today's to 12:15; study 3,000 from 10-08 to 12-22)**
- Main by setup (all small samples): RSI-2 18 trades +0.04R, flag breakout 6 -0.38R, break-and-back 5 +0.39R. Shorts 32 +0.00R, longs 15 -0.13R. Exits: 16 stops at -1.02R; end of day +0.29R, trails +0.65R.
- Practice by setup: RSI-2 57 -0.30R, break-and-back 57 -0.25R, VIX Fix 30 +0.41R (graveyard strategy; the practice account takes every valid setup), inside-bar 26 -0.07R, VWAP reclaim 11 +0.25R. Side: shorts 164 trades, 32% won, -0.33R; longs 138, 54% won, +0.08R. That is a big gap, but it covers only 2 days in one market mood (all trades "market high"), so it is noise until more days back it. Hours: 13:xx 33 trades -0.46R, 09:xx 14 -0.52R, 11:xx 122 +0.01R.
- Chart pattern at entry (practice): bear flag 46 trades +0.17R, none 224 -0.21R. Study: bear flag 124 +0.00R, bull flag 145 -0.15R, double top 70 -0.27R (same as last night), none 2,480 -0.08R. Not enough to act on; the learner already tracks these situations.
- Study by setup (unchanged since last night, no new study trades in the upload): no setup is positive after costs. Best VWAP reclaim -0.00R (106), ORB -0.00R (60). Worst Holy Grail -0.23R (118), SuperTrend -0.15R (238). Older half -0.090R, newer half -0.083R. Best stocks (25+ trades): SN +0.35, PRU +0.27, VRTX +0.19. Worst: SWK -0.48, SBUX -0.47, VTRS -0.42. Mostly noise at 25-30 trades.
- Why losers lost (practice): against the market 175, B-setup 142, far from the level 70, no follow-through 32, instant stop 29, gave back 29.

**Gold (GC=F):** main today: 1 trade, overnight range breakout short, -0.42R (time stop). Practice: 3 trades, -0.06R on average (break-and-back short +1.12R on 12-22; channel breakout -0.42R and RSI-2 -0.89R today). One gold setup was passed over for going against the daily trend. Overnight range breakout (gold): on trial, 11 trades, -0.24R. Overnight false break (gold): on trial, 2 trades, +0.65R.

**Strategy statuses:** VWAP reclaim moved back to on trial today (442 trades -0.08R, but its newest 29 trades were +0.12R). Retired today: break-and-back, Squeeze Momentum, RSI-2 (2,306 trades, -0.08R). Also retired: double-top, range-fade, ORB, Holy Grail, inside-bar, MACD, SuperTrend, Bollinger+RSI, double top/bottom break, triangle, head and shoulders. Graveyard: gap fade, VIX Fix, WaveTrend, Bollinger squeeze, flag breakout, channel breakout, double-bottom. Nothing is incubating or proven, and none passes robustness (best is Bollinger+RSI, working on 47% of 204 stocks; 60% is needed). New skip pairs: RSI-2 on PPG and PLD, inside-bar on WMB, break-and-back on MU.

**Evening tests (all dated today)**
- Market health (55 days, 13,331 trades; cut-offs set before 11-12, judged on 6,282 newer trades): six-sign sizing -0.140R per unit vs the current rule -0.112R on the newer days. Worse. No recommendation.
- Noise band, 59 days: SPY +0.067%/trade (luck 0.26), QQQ +0.106% (luck 0.18); with Erik's stop the luck chance is 0.31 and 0.20. Two years of 1-hour bars: SPY -0.058%, QQQ +0.001%. 10 years of 5-minute bars (ideas_long): SPY -0.039%/trade, 1 good year out of 10; QQQ -0.010%, 2 out of 10; with Erik's stop both are worse. Not an edge.
- Trend Join: 59 days, 270 trades, 5% won, -0.495% (older -0.465, newer -0.524). Ten years, 96 stocks: 17,700 trades, -0.067%, every year negative. A clear loser.
- QQQ opening-range breakout: 59 days, buy-only with 0.5% cap +0.071% (luck 0.28), beating buy at 10:00 (-0.300%). Ten years: buy-only -0.035% (video stop) / -0.047% (0.5% cap), 1 good year out of 10; two-sided -0.052%/-0.059%; buy at 10:00 -0.045%. Over the long run it does not beat the baseline. Not an edge.
- Busy-stock opening breakout (10 years): busy days -0.177%/trade (12,404 trades) vs other days -0.161%; older -0.207%, newer -0.151%. No edge.
- Random entries: Bollinger+RSI (1,520 trades, edge +0.19R), WaveTrend (106, +0.32R) and RSI-2 (2,306, +0.08R) beat random entries (luck 0.000), but they still lose or are flat in R (-0.008, +0.005, -0.011), so all three only "lose less than random". Thirteen strategies are worse than random.
- Let winners run (13,776 trades, 56 days): -0.086R vs -0.093R as traded, a gap of +0.007R (luck 0.34). Older half gap +0.007R (luck 0.55), newer +0.007R (luck 0.24). No real difference. No recommendation.
- Agreement: same-family +0.208R and other-family +0.170R on the older days (luck 0.000), but on the newer days +0.039R (luck 0.33) and +0.000R (0.99). It does not hold, and these luck figures are too optimistic anyway.
- Bottoming tail (503 symbols, 20 years of daily bars): -0.211% next day vs -0.028% for ordinary days; worse in both halves. Not an edge.
- Two-close breakout (confirm.py; 66 of 105 stocks, 59 days): A, first close, 5,964 trades, 36% won, -0.219R. B, two closes, 3,419 trades, 39% won, -0.223R. **Actual vs prediction:** average R differs by only 0.004R, so on the measure the prediction names (within 0.05R) it HELD. The file said "B did better, passes the luck test, prediction did not hold", but that came from a bug (below): B's total loss per day was smaller only because it takes 43% fewer trades of a losing setup. B wins more often (39% vs 36%) but each trade earns the same. By pattern, A and B are within 0.04R everywhere. No recommendation.
- Daily-range target filter (range_filter.py; 13,777 trades): 23% skipped (prediction: under 15%). Skipped trades -0.066R vs kept -0.089R overall (skipped were slightly BETTER; luck 0.90). Older half: skipped -0.007 vs kept -0.086. Newer half: skipped -0.147 vs kept -0.091 (luck 0.014). The halves disagree. Practice: skipped 78 trades -0.46R vs kept -0.03R (luck 0.000, optimistic because it counts trades separately). Main: 17 vs 30 trades, too few. **Actual vs prediction:** more trades skipped than predicted, and skipped trades were not worse overall, so the prediction did not hold on either count. There is still no reason to use the filter: it fails the both-halves test. Not recommended. The practice-only gap is worth watching as more live days come in.
- 10-year strategy replay (book_long.txt, only SPY and QQQ finished when the file was written; the Mac has done 6 since): every strategy is negative. The best is gap fade (-0.12R, 246 trades) and RSI-2 is the worst (-0.86R). No strategy has more than 4 good years out of 10. Too early for verdicts per stock.
- No "WARNING - times nothing ran" tonight. Long price history: Massive, 102 stocks, prices from 2016-12-27 (2016-2026, about 10 years, so the plan reaches further back than the 2 years expected), 0.34 GB. With Massive it is used only for testing, never for learning.

**Recommendation:** none. No test passes luck below 1%, holding in both halves, beating its baseline and making money after full costs.

**Trading-rule change tonight: none.** The biggest pattern, practice shorts at -0.33R against longs at +0.08R, rests on 2 days in one market mood, so I'm not acting on it. No other cause with 30+ trades holds in both halves.

**Bug fixes**
1. `confirm.py` (test report only, trading untouched): the verdict compared each day's TOTAL R of B against A. When both lose, B wins that comparison just by trading less, which is how a per-trade tie (-0.223R vs -0.219R) came out as "B did better, luck 0.000". It now compares each day's AVERAGE R per trade, on days where both had trades, and notes that a smaller total alone is not an edge. The trade simulation itself is unchanged. Hand check of the statistic: day 1 A = -1R and +1R (average 0), B = +1R; day 2 A = -1R, no B. The difference is +1.0 on day 1, and day 2 is left out. The code returns exactly [1.0]. Tomorrow's file will show the corrected verdict. Fresh reviewer's verdict: OK; no division by zero, look-ahead or cost changes. Its caveat: dropping days without B trades leaves out the days where filtering removed everything. That is fine for a per-trade comparison, and the A/B trade counts are still shown.
2. Last night's open item is fixed: reports/practice_today.json is now uploaded (168 trades today).

**Read tonight (Wednesday = gold intraday):** "intraday momentum" studies: Gao, Han, Li & Zhou, "Market intraday momentum" (https://www3.nd.edu/~zda/intramom.pdf), and follow-up work on commodity futures, including gold (https://hull-repository.worktribe.com/OutputFile/3303156). The finding is that the first half-hour's return (measured from the previous close) predicts the last half-hour's, explained by late-day hedging and informed trading. The trade is entered for the last 30 minutes only, so its edge sits in the close itself (gold futures' main session settles at 13:30 ET). It is essentially the "follow the day's direction near the close" idea dropped on 2026-12-22 after a published test lost heavily after costs. Gains per trade are a few basis points, below our 0.06% round-trip cost. Not added.

**Tests:** all imports OK; `simulate --demo --days 5` ran without errors.

## 2026-12-24 (Thursday, Christmas Eve - 1 pm early close)

**Running count of ideas and strategies tried: 13** (no new one tonight; the outside-value day test was the 13th).

**Cost change:** all days from 12-23 pay the exit cost too; 12-22 and earlier (marked *) did not, so they look about 0.04R better than they would today. Not a real drop.

**Scorecard (REPORT.txt)**
- Main: *12-22 29 trades 48% won +0.01R; 12-23 25 trades 48% -0.13R; 12-24 7 trades 43% +0.04R. 5-day: 47% won, -0.06R (was -0.07R). Account $99,994 (-0.02%). Seven trades on a half day is far too few to call better.
- Practice: *12-22 114 trades 45% -0.06R; 12-23 188 trades 40% -0.19R; 12-24 98 trades 48% -0.01R. 5-day: 43%, -0.11R. Today was the best practice day on both win rate and average R, but see bug fix 1: practice trades stopped at 10:05 today, so today is only morning trades.
- Practice wider-stop trial (since 12-23): stop 0.5% or less 247 trades, 41% won, -0.15R; stop over 0.5% 39 trades, 51% won, +0.04R. Wider-stop trades were better on both days (12-23: 11 trades -0.11 vs 177 at -0.19; 12-24: 28 trades +0.10 vs 70 at -0.05), but 39 trades is too few. 10-year STOP LIMIT COMPARISON (157 stocks, ~1 million trades, raw setups): 0.5% -0.251R, 0.75% -0.228R, 1.0% -0.218R; 0.5%/1% target -0.252R vs 0.75%/1.5% target -0.228R; 0 good years out of 10 for all. The wider stop loses about 0.02R less per trade over 10 years, still losing. No recommendation; keeping or ending the trial is Erik's call.
- Better: practice today, main 5-day average a touch. Worse: nothing new beyond noise.

**Live trades in lessons.json** (main 54 trades 12-22 to 12-24; practice 400; study 3,000 from 10-08 to 12-23, all with exit cost)
- Main by setup: RSI-2 18 trades +0.04R, break-and-back 7 -0.02R, flag breakout 6 -0.38R, Bollinger+RSI 5 +0.69R. Shorts 36 +0.09R, longs 18 -0.26R. Exits: 19 stops at -1.02R; end of day +0.34R, trails +0.76R, targets +1.54R. Too few per bucket to act on.
- Practice by setup: VIX Fix 41 trades +0.50R (graveyard strategy, still traded by practice), VWAP reclaim 11 +0.25R, Squeeze 18 +0.16R; worst RSI-2 57 -0.30R, break-and-back 59 -0.25R, Holy Grail 19 -0.32R. Hours: 11:xx 122 trades +0.01R best, 13:xx 33 -0.46R worst (all from 12-22). Patterns at entry: bear flag 46 +0.17R, none 313 -0.15R, bull flag 15 -0.06R.
- **Side (looked at carefully):** practice shorts 227 trades 34% won -0.28R vs longs 173 trades 55% +0.12R, and shorts were worse on all 3 days. Study shorts also worse (older half -0.14 vs -0.09, newer -0.12 vs -0.02). But the main account shows the opposite (shorts +0.09R, longs -0.26R), and on the market-health file's full 14,162 trades the newer half has shorts BETTER than longs (-0.079R vs -0.126R) while the older half had them worse. It does not hold across samples; it most likely reflects a rising pre-holiday market. No change.
- Study by setup (3,000): only ORB is positive (57 trades +0.04R); worst Holy Grail -0.18R, SuperTrend -0.17R, inside-bar -0.15R. Older half -0.115R, newer -0.063R. Patterns: double top 71 -0.18R, bull flag 147 -0.12R, bear flag 119 +0.01R (bear flags are again the least bad pattern, in practice and study).
- Why losers lost (practice): against the market 225, B-setup 190, far from the level 77, opening chop 65, no follow-through 45, instant stop 40.
- Stocks (8+ live trades): best TSLA +0.28R, TTWO +0.22R, BE +0.15R; worst ON -0.52R, LITE -0.52R, AMAT -0.41R. 8-10 trades each: noise.

**Gold (GC=F):** main today: no trade (8 setups passed over for going against the daily trend). Practice today: 1 trade, WaveTrend short, -0.53R (time stop). All live gold so far: 5 trades, all shorts, net about -1.1R. Overnight range breakout (gold): on trial, 11 trades -0.24R. Overnight false break (gold): on trial, 2 trades +0.65R.

**ANT (Anthropic, practice only, first day):** 1 trade: Bollinger+RSI short, 0.65% stop, +0.41R (trailing stop). Far too early to say anything.

**Strategy statuses:** nothing incubating or proven; none passes robustness. Only on trial: the two gold strategies. Retired today: RSI-2 (2,377 trades -0.07R), Holy Grail (810, -0.08R), break-and-back (2,346, -0.08R) and VWAP reclaim (476, -0.09R; it was briefly back on trial). Also retired: double-top, range-fade, ORB, inside-bar, MACD, SuperTrend, Squeeze, Bollinger+RSI, double top/bottom break, triangle, head and shoulders. Graveyard: gap fade, VIX Fix, WaveTrend, Bollinger squeeze, flag breakout, channel breakout, double-bottom. New skip pair: break-and-back on PCAR. Ten-year replay agrees: every book strategy loses in every year (best gap fade -0.12R, worst RSI-2 -0.65R).

**Evening tests (all dated today)**
- Market health (57 days, 14,162 trades; cut-offs set before 11-13, judged on 6,893 newer trades): six-sign sizing -0.133R per unit vs current rule -0.103R on newer days. Worse. No recommendation.
- Noise band, 59 days: SPY +0.076%/trade (luck 0.23), QQQ +0.127% (luck 0.15); 2 years of 1-hour bars: SPY -0.057%, QQQ +0.003%; 10 years of 5-minute bars: SPY -0.039% (1 good year of 10), QQQ -0.010% (2 of 10). Not an edge.
- Trend Join: 59 days 258 trades 4% won -0.504% (older -0.461, newer -0.547); 10 years 43,829 trades -0.069%, every year negative. Clear loser.
- QQQ opening-range breakout: 59 days, buy-only with 0.5% cap +0.071% (luck 0.28) vs buy at 10:00 -0.306%; 10 years: buy-only -0.035%/-0.047%, 1 good year of 10, no better than the 10:00 baseline (-0.045%). Not an edge.
- Busy-stock opening breakout (10 years): busy -0.173%/trade (36,005 trades) vs other days -0.159%; older -0.189, newer -0.157. No edge.
- Random entries: Bollinger+RSI (1,583, edge +0.18R), RSI-2 (2,377, +0.08R), WaveTrend (120, +0.22R, luck 0.004) beat random, but all lose or are flat in R; "beats random" only means "loses less than random". 12 strategies are worse than random.
- Let winners run (14,161 trades, 57 days): -0.085R vs -0.092R as traded, gap +0.007R (luck 0.33); older +0.007 (0.55), newer +0.008 (0.23). No real difference.
- Agreement: older days same-family +0.21R, other-family +0.17R (luck 0.000); newer days +0.05R (0.22) and +0.02R (0.45). Does not hold.
- Bottoming tail (503 symbols, 20 years daily): -0.211% vs ordinary -0.028%; worse in both halves. Not an edge.
- Two-close breakout (67 stocks, 59 days): A 5,932 trades 36% won -0.217R; B 3,388 trades 40% -0.216R; per-day difference +0.004R, luck 0.41. **Prediction (within 0.05R, luck above 1%) held** again, now with the fixed verdict.
- Daily-range target filter (14,161 trades): 22% skipped (predicted under 15%). Skipped -0.058R vs kept -0.090R (skipped were better; luck 0.96). Older: skipped -0.005 vs kept -0.080; newer: -0.134 vs -0.099 (luck 0.08). Practice: skipped 50 trades -0.39R vs kept -0.07R (luck 0.014, optimistic). **Prediction did not hold** (more skipped, and skipped not worse overall). Halves disagree; not recommended.
- Outside-value day test (first full result; 156 stocks, 10-year replay, 1,031,847 trades): 65% of stock-days were outside days (predicted about a third). Outside -0.252R vs inside -0.251R; older -0.267 vs -0.265, newer -0.236 vs -0.237; luck 0.28 overall. **Prediction partly held**: trades on outside days still lose and the gap is not beyond luck, but outside days are twice as common as predicted and are not "a little better" (a tie). Not recommended.
- 10-year strategy replay (157 of 263 stocks): every strategy negative, 0 good years of 10 for all. See statuses above.
- No "WARNING - times nothing ran". Long price history: Massive, 263 stocks, prices from 2016-12-27, 0.81 GB; used only for testing.
- Market calendar checked: HOLIDAYS and EARLY_CLOSE already hold the 2027 NYSE dates (Jan 1, Jan 18, Feb 15, Mar 26, May 31, Jun 18, Jul 5, Sep 6, Nov 25, Dec 24; early close Nov 26). Today's early close worked: last main entry 11:15, everything closed by 12:50.

**Recommendation:** none. No test passes luck below 1%, holds in both halves, beats its baseline and makes money after full costs.

**Trading-rule change tonight: none.** The practice short/long gap does not hold across samples (see above).

**Bug fixes**
1. `always_on.py` (practice account only): the practice account stopped taking new trades every day once 1.5% of its money had been put at risk: 12-22 last entry 13:40, 12-23 12:15, 12-24 10:05, with nothing after while the market was open. Cause: the daily risk cap is checked by the broker's `Discipline`, which reads the TOP-LEVEL `max_daily_risk_pct` (1.5%), while the practice set-up only raised the intraday one to 100. Hand check from the uploaded trades: summed risk (shares x entry x stop %) of practice entries was $375 on 12-22 and $374 on 12-24 = 1.5% of the $25,000 practice account; 12-23 was $654 because the mid-day restart reset the count. With the fix the code allows a trade at 1.49% used (before: "daily risk cap reached"); the main account still refuses it. The fix sets the top-level value to 100 for the practice copy only, which was the clear intent and is what Erik asked for (as many practice trades as possible). Practice will now trade all day, so from tomorrow it will have more trades, including afternoon ones, which have been weaker: keep that in mind when comparing practice days. Fresh reviewer's verdict: OK - claim confirmed in the code, deep copy so the main account is untouched, no hard limit loosened, all three Discipline keys now set for practice. Its side note: the main account's real cap is therefore the top-level 1.5% (the intraday 3.0% does nothing) - the stricter direction, so left alone; and always_on.py already sets the main account's three-strikes limit to 999 (an earlier choice, not changed tonight).

**Read tonight (Thursday = stock day trading):** Zarattini, Barbon & Aziz (2024), "A Profitable Day Trading Strategy For The U.S. Equity Market" (https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4729284): a 5-minute opening-range breakout traded only on "stocks in play" (high relative volume in the first minutes), stop at a fraction of the daily ATR, held to the close; they report large returns after commissions. Our idea 4 (busy-stock opening breakout) is the same core rule, and over 10 years on 263 stocks it lost -0.173%/trade, no better than other days, with our conservative fills and 0.05% extra slippage. The paper's result likely depends on 1-minute-level fills, very low costs and the top-20 relative-volume ranking. Not added: no new reason it would work with our bars, stop cap and costs.

**Predictions vs actual:** two-close breakout - held (see above). Daily-range target filter - did not hold. Outside-value day test - partly held (still losing, no gap beyond luck; but 65% outside days, not a third). Overnight false break (gold) - no written prediction (added before the rule), 2 trades.

**Tests:** all imports OK; `simulate --demo --days 5` ran without errors.

## 2026-12-25 (Friday, Christmas Day - market closed)

**Running count of ideas and strategies tried: 14** (no new one tonight; the win-rate search was the 14th; the noise-band cost test is a re-check of idea 1, not a new idea).

**Holiday rule (step 3):** no live trades since the last review (last entry 2026-12-24 11:25), so no strategy logic changed and nothing added. All 12 evening tests finished today (first lines dated 2026-12-25). live_account.json and practice_today.json are still from 12-24, as expected on a holiday. No "WARNING - times nothing ran". Long price history: Massive, 263 stocks, prices from 2016-12-27, 0.81 GB, used only for testing.

**Scorecard (unchanged since last night - no trading today)**
- Main: *12-22 29 trades 48% won +0.01R; 12-23 25 trades 48% -0.13R; 12-24 7 trades 43% +0.04R. 5-day: 47% won, -0.06R. Account $99,994 (-0.02%).
- Practice: *12-22 114 trades 45% -0.06R; 12-23 188 trades 40% -0.19R; 12-24 98 trades 48% -0.01R. 5-day: 43%, -0.11R.
- Cost change: days marked * (before 12-23) paid no exit cost and look about 0.04R better than they would today.
- **Break-even win rate vs the 70% goal** (trades since 12-23, all with full costs): main 32 trades, average win +0.76R, average loss -0.84R -> break-even 53%; actual 47%, so 6 points short of break-even and 23 points short of 70%. Practice 286 trades, +0.86R / -0.86R -> break-even 50%; actual 43%.
- Practice wider-stop trial (since 12-23): stop 0.5% or less 247 trades 41% won -0.15R; stop over 0.5% 39 trades 51% won +0.04R. Still too few wider-stop trades. 10-year STOP LIMIT COMPARISON (255 of 263 stocks now, raw setups): 0.5% -0.248R, 0.75% -0.225R, 1.0% -0.217R; 0.5%/1% target -0.249R vs 0.75%/1.5% target -0.226R; 0 good years of 10 for all. Win-rate search (trader-style stops): practice stop at 1R target -0.076R, trader stop -0.078R, wide stop -0.051R. Wider stops lose a little less per trade everywhere, but all still lose. No recommendation; the trial is Erik's call.
- Improved / got worse: nothing new (no trading).

**Gold (GC=F):** no trading today. All live gold so far: 5 trades, all shorts, net -1.14R. Overnight range breakout (gold) on trial 11 trades -0.24R; overnight false break (gold) on trial 2 trades +0.65R.
**ANT (practice only):** still 1 trade (12-24 Bollinger+RSI short, +0.41R). Too early.

**Strategy statuses:** unchanged from last night (no new trades). Nothing incubating or proven; only the two gold strategies are on trial; the rest retired or in the graveyard (gap fade, VIX Fix, WaveTrend, Bollinger squeeze, flag breakout, channel breakout, double-bottom).

**Evening tests (all dated 2026-12-25)**
- Market health (57 days, 14,244 trades; cut-offs before 11-13, judged on 6,975 newer): six-sign sizing -0.139R per unit vs current rule -0.105R on newer days; mirrored -0.104R. No better. No recommendation.
- Noise band, 59 days at 0.03% cost: SPY +0.076%/trade (luck 0.23), QQQ +0.127% (luck 0.15); 2 years of 1-hour bars: SPY -0.057%, QQQ +0.003%; 10 years: SPY -0.039% (1 good year of 10), QQQ -0.010% (2 of 10).
- **Noise band at different costs (noise_costs.py, first full run; 10 years, 2,511 days).** QQQ: 0% +0.050%/trade (10/10 good years, luck 0.000), 0.01% +0.030% (9/10, luck 0.005, older +0.030%/day, newer +0.035%/day), 0.02% +0.010% (5/10, luck 0.19), 0.03% -0.010%. SPY: 0% +0.021% (luck 0.009), 0.01% +0.001% (4/10, luck 0.47), 0.02% -0.019%. Buy-and-hold: QQQ +18.8% a year, SPY +12.5%; the noise band on QQQ at 0.01% makes about +8.1% a year (simple sum). **Actual vs prediction: held exactly** - QQQ about +0.03% a trade at 0.01%, SPY about flat, neither beats buy-and-hold. QQQ at 0.01% is the first result in any test to pass luck below 1%, both halves and most years. But it fails the baseline (less than half of buy-and-hold per year), its edge is gone at 0.02% cost (our trader's own setting), and with Erik's 0.5% stop it is worse. Not recommended. Worth remembering if Erik ever wants a low-cost QQQ-only idea.
- Trend Join: 59 days 268 trades 4% won -0.506% (older -0.464, newer -0.547); 10 years 43,829 trades -0.069%, every year negative. Clear loser.
- QQQ opening-range breakout: 59 days buy-only 0.5% cap +0.071% (luck 0.28) vs buy at 10:00 -0.306%; 10 years buy-only -0.035% / -0.047%, 1 good year of 10, no better than buy at 10:00 (-0.045%). Not an edge.
- Busy-stock opening breakout (10 years): busy -0.173% (36,005 trades) vs other days -0.159%; older -0.189, newer -0.157. No edge.
- Random entries (first run with the new rule: random entries only from the signal's time onward, so verdicts are NOT comparable with earlier nights): no strategy is now better than random (best ORB +0.107R edge, luck 0.07; VWAP reclaim +0.048R, luck 0.055); channel breakout is worse than random (luck 0.98 the other way). Under the old rule Bollinger+RSI, RSI-2 and WaveTrend "beat random" - that came from the bias the fix removed.
- Let winners run (14,243 trades, 57 days): -0.085R vs -0.093R as traded, gap +0.008R (luck 0.32); older +0.007 (0.55), newer +0.009 (0.23). No real difference.
- Agreement: older days same-family +0.21R and other-family +0.17R vs alone (luck 0.000); newer days +0.05R (0.22) and +0.02R (0.40). Does not hold (and these luck figures are too optimistic).
- Bottoming tail (503 symbols, 20 years daily): -0.211% vs ordinary -0.028%; worse in both halves. Not an edge.
- Two-close breakout (67 stocks, 59 days): A 5,932 trades 36% -0.217R; B 3,388 trades 40% -0.216R; per-day gap +0.004R, luck 0.41. **Prediction held** (third night).
- Daily-range target filter (14,243 trades): 22% skipped (predicted under 15%); skipped -0.058R vs kept -0.091R; older -0.005 vs -0.081, newer -0.134 vs -0.100 (luck 0.09); practice skipped 51 -0.36R vs kept -0.07R (luck 0.023). **Prediction did not hold**; halves disagree; not recommended.
- Outside-value day (254 stocks, 10-year replay, 1.69 million trades): 64% outside days; outside -0.247R vs inside -0.250R; older -0.259/-0.262, newer -0.235/-0.238; luck 0.32. **Prediction partly held** (still losing, no gap beyond luck; but 64% outside, not a third). Not recommended.
- **Win-rate search v2 (39 of 100 stocks done in the file; the Mac had reached 44 by 18:30).** Setups' own stops: median 0.254% of the price, 77% under the 0.5% minimum. All setups together at 0.02% cost: trader stop 0.25R target 71% won -0.092R, 0.33R 67% -0.089R, 0.5R 59% -0.084R, 1R 46% -0.078R, 2R 40% -0.073R; wide stop 0.25R 69% -0.058R, 2R 43% -0.047R; raw stops -0.32R to -0.42R. Older and newer halves within 0.01R everywhere. 119 combinations reach 65%+ wins; none makes money; none passes. Best average: gap fade, wide stop, 2R +0.034R (luck 0.19) - not real. With no costs, trader-stop lines run -0.013R to +0.008R. **Actual vs prediction: held** - ~70% wins only at 0.25-0.33R targets (or 0.25R with the wide stop), all losing about -0.09R (predicted -0.1 to -0.2R; a bit less bad), none passing; and with no costs the trader lines are close to 0R. Plain meaning: a 70% win rate is easy to reach with tiny targets, but it does not make money - the setups have no edge before costs, and costs then decide the loss. Chasing win rate with smaller targets would make average R slightly WORSE (-0.092R at 0.25R vs -0.078R at 1R).
- 10-year strategy replay (255 of 263 stocks): every strategy negative, 0 good years of 10 for all; least bad gap fade -0.133R and MACD -0.142R, worst RSI-2 -0.656R (raw tiny stops make R losses larger than the trader's).

**Recommendation:** none. Nothing passes all the checks at our realistic costs and beats its baseline.

**Trading-rule change tonight: none** (holiday; no new trades). **Bug fixes: none.**

**Market calendar:** checked again. HOLIDAYS has 2026-12-25 (today, correctly no trading) and the 2027 NYSE dates (Jan 1, Jan 18, Feb 15, Mar 26 Good Friday, May 31, Jun 18 Juneteenth observed, Jul 5, Sep 6, Nov 25, Dec 24 observed Christmas); EARLY_CLOSE 2027-11-26. No early close on 2027-07-02 or 2027-12-23 (correct: July 4 and Christmas fall on weekends). 2028 dates are not needed yet.

**Read tonight (Friday = gold intraday):** "Overnight versus day returns in gold and gold related assets", Journal of Economics and Finance 42(3), 2018 (https://link.springer.com/10.1007/s12197-017-9403-0), plus "Gold Price Dynamics Around the Clock" (Copenhagen Business School thesis, https://research.cbs.dk/en/studentProjects/gold-price-dynamics-around-the-clock/). These look at when during the 24 hours gold's gains come, splitting returns into the overnight (Asian/London) part and the U.S. day session. What I took away: much of gold's long-run gain comes outside U.S. day hours, so a day-only account that is flat by 15:50 gets little of it, and our gold strategies already use the overnight range only as levels to trade against. These studies give no tested intraday entry rule with results after costs, so there is no written reason to add anything. Not added.

**Predictions vs actual so far:** two-close breakout - held (3 nights). Daily-range target filter - did not hold. Outside-value day - partly held. Noise band at different costs - held. Win-rate search v2 - held. Overnight false break (gold) - no written prediction (added before the rule), 2 trades.

**Tests:** all imports OK; `simulate --demo --days 5` ran without errors.

## 2026-12-26 (Saturday - market closed)

**Running count of ideas and strategies tried: 14** (nothing new tonight).

**Weekend rule (step 3):** no live trades since the last review (last trades 2026-12-24; lessons.json main 7 and practice 98 on that day, nothing later), so no strategy logic changed and nothing was added. The evening tests have not run again since last night: all 12 files are still dated 2026-12-25 (17:03-18:08) and were reported in full in the 12-25 section; numbers below are unchanged. The Mac is running (report 09:31 today), the study says "All available days studied", no "WARNING - times nothing ran". Long price history: Massive, 263 stocks, prices from 2016-12-27, 0.81 GB, testing only.

**Scorecard (unchanged - no trading since 12-24)**
- Main: 5-day 47% won, -0.06R a trade; last day 12-24 7 trades 43% +0.04R. Account $99,994 (-0.02%). Days before 12-23 (*) paid no exit cost and look about 0.04R better.
- Practice: 5-day 43% won, -0.11R; 12-24 98 trades 48% -0.01R.
- Break-even win rate (trades since 12-23, full costs): main 53% (actual 47%, 6 points short; 23 points short of 70%); practice 50% (actual 43%).
- Practice wider-stop trial: stop 0.5% or less 247 trades 41% -0.15R; over 0.5% 39 trades 51% +0.04R (too few). 10-year stop comparison: 0.5% -0.248R, 0.75% -0.225R, 1% -0.217R. Win-rate search: practice stop at 1R -0.076R, trader stop -0.078R, wide stop -0.051R.
- Improved / got worse: nothing (no trading).

**Gold:** no trading. 5 live trades so far, -1.14R. **ANT:** still 1 practice trade (+0.41R).

**Evening tests:** same as 12-25 (no new run). Win-rate search file still shows 39 of 100 stocks; book_long 255 of 263. Nothing passes all the checks. **Recommendation:** none.

**Trading-rule change: none. Bug fixes: none.** Market calendar checked: 2027 holidays and the 2027-11-26 early close are in place.

**Read tonight (weekend - stock day-trading):** Zarattini & Aziz, "Volume Weighted Average Price (VWAP): The Holy Grail for Day Trading Systems" (2023, SSRN; summary at https://quantifiedstrategies.substack.com/p/systematic-intraday-trend-following and related St. Gallen work at https://alexandria.unisg.ch/). Rule: on QQQ (and its 3x fund) hold long while price is above the day's VWAP and short while below, checked on 1-minute bars, many trades a day. The paper reports gains, but it trades a single index fund very often, so - like the noise band we already tested at different costs - its edge depends on near-zero costs, and it has no 0.5% stop. Our own tests show index momentum ideas lose their edge by 0.02% cost each way. No written reason to expect it to beat costs on our setup, so not added.

**Predictions vs actual:** unchanged from 12-25 (two-close breakout held; daily-range filter did not hold; outside-value day partly held; noise-band costs held; win-rate search v2 held).

**Tests:** all imports OK; `simulate --demo --days 5` ran without errors.

## 2026-12-28 (Monday - first day of the QQQ competition)

**Running count of ideas and strategies tried: 14** (nothing new tonight; the QQQ hold competition, stocks-vs-QQQ and the QQQ 200-day trend rule (trend200.txt) are comparisons, not trading ideas).

**COMPETITION (day 1, since 2026-12-28 09:31):** QQQ hold -0.48% ($99,520; worst drop -1.18%) vs main account -0.01% ($99,985; worst drop -0.03%). **Main account leads by 0.47 points.** Days won: main 1, QQQ 0. Practice (not in the contest): 447 trades, 39% won, -0.12R. One day says nothing: the main account's lead today is just that QQQ fell and the main account barely traded money.

**Scorecard (REPORT.txt; days before 12-23 marked * paid no exit cost and look about 0.04R better - not a real drop)**
- Main: 12-23 25 trades 48% -0.13R; 12-24 7 trades 43% +0.04R; **12-28 11 trades 36% won, -0.16R**. 5-day: 45% won, -0.07R (was 47%, -0.06R). Account $99,985 (-0.03% since start).
- Practice: 12-23 188 trades 40% -0.19R; 12-24 98 48% -0.01R; **12-28 447 trades 39% won, -0.12R**. 5-day: 41%, -0.12R (was 43%, -0.11R). Practice now trades all day (the 12-24 risk-cap fix works: 447 trades, entries until 15:25).
- **Break-even win rate vs the 70% goal** (trades since 12-23, full costs): main 43 trades, average win +0.75R, average loss -0.79R -> break-even 51%; actual 44% (7 points short; 26 short of 70%). Practice 733 trades, +0.75R / -0.72R -> break-even 49%; actual 40% (30 short of 70%).
- **Practice wider-stop trial** (since 12-23): stop 0.5% or less 629 trades 38% won -0.17R; **stop over 0.5% 104 trades 55% won +0.14R**. Today alone: 382 trades -0.18R vs 65 trades +0.20R. The wider-stop trades have now been better on all 3 trial days (12-23 -0.11 vs -0.19, 12-24 +0.10 vs -0.05, 12-28 +0.20 vs -0.18). Caution: these are not the same setups - stops over 0.5% are setups whose own stop was naturally wider, while the 0.5% group includes tiny-stop setups pushed out to the minimum. The 10-year replay still has 0.75%/1.5% losing (-0.226R vs -0.249R at 0.5%/1%, 0 good years of 10). Worth watching; still too few days, and any change to the main account is Erik's decision. No recommendation yet.
- **Better:** practice traded all day; wider-stop trial trades good again. **Worse:** main win rate and average R today, both 5-day averages slightly down. Neither moved beyond day-to-day noise.

**Live trades (lessons.json; main 11 today, practice 447 today, study 3,000+ from 10-08)**
- Main today: break-and-back 4 trades +0.40R (3 won), Holy Grail 2 -0.42R, MACD 2 -0.47R, inside-bar 2 -0.73R, RSI-2 1 -0.17R. Shorts 7 -0.11R, longs 4 -0.27R. 10:xx entries 3 for 3 (+0.71R), 11:xx 0 for 3 (-0.90R). Exits: 3 stops -1.04R, 1 target +1.46R. Too few to act on.
- Practice today by setup (biggest): RSI-2 76 trades -0.16R, inside-bar 55 -0.30R, break-and-back 48 -0.27R, VIX Fix 42 -0.11R, Bollinger+RSI 40 +0.06R, WaveTrend 39 +0.10R. Shorts 214 -0.19R vs longs 233 -0.06R (practice shorts worse again; on the market-health file's newer half shorts were better, so still not consistent). Exits: time stop 157 trades -0.24R (largest group), stops 112 -1.04R, trails 73 +0.70R, targets 26 +1.50R.
- Why losers lost (practice today): B-setup 240, no follow-through 120, far from the level 109, opening chop 58, gave back 35, instant stop 28.
- **Time of day, looked at carefully (all 3,912 trades, older half before 11-17 vs newer):** entries from 15:00 averaged -0.168R vs -0.097R for earlier entries on older days, and -0.129R vs -0.078R on newer days - about 0.047R worse per day in both halves. But on daily averages the luck chance is 0.21 in each half (0.12 overall), far from 1%. Not acted on; it is the same weak late-day pattern seen on 12-21 and 12-22, so keep watching.

**Gold (GC=F):** main: no trade. Practice: 1 trade, flag breakout short, -0.23R (time stop). All live gold: 6 trades, 1 won, -0.23R average. Overnight range breakout (gold) on trial 11 trades -0.24R; overnight false break (gold) on trial 2 trades +0.65R.
**ANT (practice only):** 7 trades today, 4 won (+1.47R RSI-2 target, +1.52R break-and-back target, +0.42R, +0.18R; losses -0.73, -0.30, -0.55). All ANT so far: 8 trades, 62% won, +0.30R average. Promising but far too few.

**Strategy statuses:** nothing incubating or proven. On trial: Bollinger+RSI (1,667 trades -0.06R, back on trial), Squeeze Momentum (717, -0.09R, back on trial today), and the two gold strategies. Retired: break-and-back, double-top, range-fade, inside-bar, MACD, Holy Grail, RSI-2, ORB, VWAP reclaim, SuperTrend, double top/bottom break, triangle, head and shoulders. Graveyard: double-bottom, channel breakout, Bollinger squeeze, gap fade, VIX Fix, WaveTrend, flag breakout. New skip pairs since last review: break-and-back on UNH, flag breakout on UNH. 10-year replay (257 of 264 stocks): every strategy loses, 0 good years of 10 for all (least bad gap fade -0.133R, MACD -0.142R; worst RSI-2 -0.656R, raw tiny stops).

**Evening tests (all 15 files dated 2026-12-28 - all finished today)**
- Market health (58 days, 14,702 trades; cut-offs before 11-16; newer 7,189): six-sign sizing -0.126R per unit vs current rule -0.104R; mirrored -0.089R. No better. No recommendation.
- Ideas, 59 days: noise band SPY +0.101%/trade (luck 0.18), QQQ +0.120% (luck 0.17); 2 years of 1-hour bars SPY -0.057%, QQQ +0.003%. QQQ ORB buy-only 0.5% cap +0.095% (luck 0.21) vs buy at 10:00 -0.290%. Trend Join 268 trades 4% won -0.506% (older -0.464, newer -0.547). Nothing proven.
- Ideas, long (10 years): noise band SPY -0.039% (1 good year), QQQ -0.010% (2 good years); QQQ ORB -0.035%/-0.047%, no better than buy at 10:00 (-0.045%); busy-stock breakout -0.173% vs others -0.159% (older -0.190, newer -0.157); Trend Join -0.069%, every year negative. No edge.
- Random entries (rule since 12-25, not comparable with earlier nights): no strategy better than random (best VWAP reclaim +0.050R edge, luck 0.046; ORB +0.092R, luck 0.11); channel breakout worse than random (0.98). Let winners run: 14,701 trades -0.090R vs -0.094R as traded, gap +0.004R (luck 0.37); older +0.005 (0.59), newer +0.004 (0.25). No real difference.
- Agreement: older days same-family +0.21R, other-family +0.17R (luck 0.000); newer +0.06R (0.09) and +0.02R (0.52). Does not hold (luck figures too optimistic anyway).
- Bottoming tail (503 symbols, 20 years daily): -0.211% vs ordinary -0.028%; worse in both halves. Not an edge.
- Two-close breakout (67 stocks, 59 days): A 5,929 trades 36% -0.225R; B 3,390 trades 40% -0.217R; per-day gap +0.011R, luck 0.26. **Prediction held** (4th night).
- Daily-range filter (14,694 trades): 22% skipped; skipped -0.059R vs kept -0.092R (luck 0.97); older -0.010 vs -0.081, newer -0.134 vs -0.102 (luck 0.11); practice skipped 72 -0.33R vs kept 767 -0.10R (luck 0.021). **Prediction did not hold**; halves disagree; not recommended.
- Outside-value day (256 stocks, 1.7 million replay trades): 64% outside days; outside -0.247R vs inside -0.250R (luck 0.32); both halves the same. **Prediction partly held.** Not recommended.
- Stocks vs QQQ (10 years, 262 stocks; HINDSIGHT WARNING - today's most-traded stocks, so past winners are over-represented): QQQ +18.7% a year (worst drop -36%); equal split across 227 stocks with ~10 years +17.7% a year (QQQ same days +17.8%), worst drop -35%; 79 of 262 beat QQQ (57 of 227 full-length). Day-trading setups over the same years: -0.081R a trade. Some rows were wrong (see bug fix): SN, AXON and BNY.
- QQQ hold history: +18.7% a year 2016-12-27 to 2026-12-22; worst drop -35.6% (2021-11 to 2022-12, recovered 2023-12). Worst drop each year up to -35% (2022), -28% (2020), -23% (2025).
- QQQ 200-day trend rule (trend200.txt, Yahoo daily with dividends): last 10 years rule +14.9% a year (worst drop -23%) vs hold +19.7% (-35%); since 2000 rule +7.1% (-38%) vs hold +8.3% (-83%). Older half the rule won (+1.4% vs -1.4% a year), newer half hold won (+18.9% vs +13.2%). It falls less but earns less; it matches its written prediction (smaller drop, lower return). A comparison, not a trading idea.
- Noise band at different costs (10 years): QQQ at 0.01% +0.030%/trade (9/10 good years, luck 0.005, both halves positive) = about +8.1% a year vs buy-and-hold +18.8%; at 0.02% (our trader's cost) +0.010% (luck 0.19). SPY flat at 0.01%. **Prediction held.** Fails the buy-and-hold baseline; not recommended.
- Win-rate search v2 (100 of 100 stocks, now complete): at 0.02% cost, trader stop: 0.25R target 72% won -0.093R, 0.5R 59% -0.086R, 1R 47% -0.081R, 2R 40% -0.076R; wide stop 0.25R 69% -0.059R, 2R 43% -0.049R. With no costs the trader-stop lines run -0.015R to +0.004R. 123 combinations reach 65%+ wins, none makes money, none passes. Best average: gap fade, wide stop, 2R, +0.000R (luck 0.62). **Prediction held** (final): ~70% wins only at tiny targets and all lose; no edge before costs.
- No "WARNING - times nothing ran". Long price history: Massive, 264 stocks, 2016-2026, 0.81 GB, testing only (never learning).
- Market calendar: checked; 2027 holidays and the 2027-11-26 early close are in place.

**Recommendation:** none. Nothing passes luck below 1%, both halves, its baseline (including buy-and-hold) and full costs. Whether the main account should stop day trading and hold QQQ instead is Erik's decision only; for now the competition has one day.

**Trading-rule change tonight: none.** The late-day (15:00+) weakness and the practice short/long gap both fail the luck check.

**Bug fix (test report only, trading untouched):** `stocks_vs_qqq.py` showed impossible years for reused tickers: SN 2023 +14,090% (no prices 2020-22; the old SN was another company), AXON 2021 +12,875% (2020 missing), BNY 2026 +1,292%. New `_clean()` keeps only the prices after the last break in a stock's data (no prices for more than 60 calendar days, or one close to the next rising 3x or falling to a third); such stocks are marked "(data break: counted from ...)", and any left with under 60 days are listed as "Left out". Hand check on made-up series: [10, 11, gap to 2023, 30, 33] keeps [30, 33] from 2023-01-03; [5, 5.5, 70, 71] keeps [70, 71]; [100, 60, 61, 62] (a real -40% day) keeps all four. The code returns exactly these. Tomorrow's file will show the corrected rows and counts. Fresh reviewer's verdict: OK - no crashes (dates, zero prices, short series checked), no trading, costs or upload touched, only derived percentages written. Its notes: a single bad price drops the earlier history (safe direction; I added the "Left out" line it suggested), and a missing year of downloads would also show as a data break.

**Read tonight (Monday = gold intraday):** "Forecast-to-Fill: Benchmark-Neutral Alpha and Billion-Dollar Capacity in Gold Futures (2015-2025)", arXiv preprint (https://arxiv.org/abs/2511.08571v1). A smoothed trend-momentum signal on gold futures with volatility-targeted sizing and ATR exits, walk-forward tested (10-year training, 6-month test windows), costs 0.7 basis points plus market impact; reports Sharpe 2.9, about 43% a year and a 0.52% worst drop out of sample. What I took away: it is a daily trend system, not 5-minute in-and-out trades, its exact signal is not given, so it cannot be reproduced, and the numbers (43% a year with a 0.5% worst drop) are far beyond what published gold strategies usually show, in a paper that is not peer reviewed. No clear reason for our book. Not added.

**Predictions vs actual:** two-close breakout - held (4 nights); daily-range filter - did not hold; outside-value day - partly held; noise band at different costs - held; win-rate search v2 - held (complete, 100 stocks); QQQ 200-day trend rule - held (smaller drop, lower return). Overnight false break (gold) - no written prediction, 2 trades.

**Tests:** all imports OK (including trend200); `simulate --demo --days 5` ran without errors.

## 2026-12-29 (Tuesday - day 2 of the QQQ competition)

**Running count of ideas and strategies tried: 14** (nothing new tonight).

**COMPETITION (since 2026-12-28 09:31, 2 trading days):** QQQ hold -1.02% ($98,977; worst drop -1.18%) vs main account +0.01% ($100,008; worst drop -0.03%). **Main account leads by 1.04 points.** Days won: main 2, QQQ 0. Practice (not in the contest): 459 trades, 43% won, -0.05R. Two days say nothing: QQQ fell two days in a row and the main account trades small amounts of money. Over 10 years QQQ held made about +18.9% a year while the day-trading setups lost (-0.081R a trade, win-rate search).

**Scorecard (days before 12-23 marked * paid no exit cost and look about 0.04R better - not a real drop)**
- Main: 12-28 11 trades 36% -0.16R; **12-29 17 trades 47% won, +0.13R**. 5-day: 46% won, -0.03R (was 45%, -0.07R). Account $100,008 (+0.01%).
- Practice: 12-28 447 trades 39% -0.12R; **12-29 459 trades 43% won, -0.05R**. 5-day: 42%, -0.09R (was 41%, -0.12R).
- **Break-even win rate vs 70%** (trades since 12-23, full costs): main 60 trades, average win +0.77R, average loss -0.71R -> break-even 48%; actual 45% (3 points short; 25 short of 70%). Practice 1,192 trades, +0.73R / -0.67R -> break-even 48%; actual 41% (7 short; 29 short of 70%).
- **Practice wider-stop trial** (since 12-23): stop 0.5% or less 1,029 trades 40% won -0.12R; **stop over 0.5% 163 trades 52% won +0.10R**. Today: 400 trades -0.05R vs 59 trades +0.01R. The wider group has been better on all 4 trial days, but by less today. Same caution as before: these are different setups (naturally wider stops), and the 10-year replay still has 0.75%/1.5% losing (-0.226R vs -0.249R at 0.5%/1%, 0 good years of 10). Any change to the main account is Erik's decision. No recommendation yet.
- **Better:** both accounts' win rate AND average R today, and both 5-day averages. **Worse:** nothing much; ANT had a bad day. Win rate and average R rose together, so this is not a "higher win rate, worse money" day - but one day is within normal noise.

**Live trades (lessons.json: main 82, practice 1,306, study 3,000)**
- Main today: break-and-back 11 trades 64% won +0.41R (on trial, quarter size); other setups 6 trades, 1 won. Shorts 9 +0.13R, longs 8 +0.12R. Exits: 3 targets +1.46R, 3 stops -1.04R, 5 time stops -0.10R, 5 end-of-day +0.19R. Why losers lost: news headwind 7, B-setup 6, no follow-through 4. Too few to act on.
- Practice today by setup: RSI-2 75 trades +0.01R, VIX Fix 67 -0.26R (graveyard; practice tries every setup), inside-bar 56 -0.07R, break-and-back 55 +0.13R, SuperTrend 31 -0.18R, WaveTrend 20 -0.38R. Shorts 217 50% +0.07R vs longs 242 37% -0.15R (yesterday it was the other way: shorts -0.19, longs -0.06 - not consistent). Exits: time stop 166 trades -0.21R (biggest group again), stops 105 -1.04R, trails 81 +0.73R, end-of-day 79 +0.28R, targets 27 +1.50R. By hour: 10:xx best (+0.10R), 09:xx worst (-0.14R). Why losers lost: B-setup 230, far from level 121, no follow-through 121, opening chop 61.
- No cause with 30+ trades holds up across days and both halves; nothing changed.

**Gold (GC=F):** main: no trade. Practice: 3 trades, all small wins by time stop (MACD short +0.01R, +0.12R; break-and-back short +0.25R). All live gold: 9 trades, 44% won, -0.11R. Overnight range breakout (gold) on trial 11 trades -0.24R; overnight false break (gold) on trial 2 trades +0.65R.
**ANT (practice only):** 3 trades today, all stopped (-1.03R each: Bollinger+RSI short, VIX Fix long twice). All ANT: 11 trades, 45% won, -0.06R (was +0.30R after 8). Still far too few.

**Strategy statuses:** nothing incubating or proven. On trial: break-and-back (2,510 trades -0.08R, back on trial), RSI-2 dip buy (2,568, -0.07R, back on trial), and the two gold strategies. Retired again after another try on trial: Bollinger+RSI (1,730, -0.06R), SuperTrend, Squeeze Momentum. Other retired: double-top, range-fade, ORB, VWAP reclaim, Holy Grail, inside-bar, MACD, double top/bottom break, triangle, head and shoulders. Graveyard unchanged: gap fade, VIX Fix, WaveTrend, Bollinger squeeze, flag breakout, channel breakout, double-bottom. New skip pairs: RSI-2 on RCL, VIX Fix on AMZN. 10-year replay (262 of 267 stocks): every strategy loses, 0 good years of 10 for all.

**Evening tests (all 16 files dated 2026-12-29 - all finished today)**
- Market health (59 days, 15,411 trades; cut-offs before 11-16; newer 7,898): six-sign sizing -0.116R per unit vs current rule -0.101R; mirrored -0.101R. No better. No recommendation.
- Ideas, 59 days: noise band SPY +0.101%/trade (luck 0.18), QQQ +0.126% (luck 0.16) - but holding SPY/QQQ these 59 days lost; 2 years of 1-hour bars SPY -0.058%, QQQ +0.002%. QQQ ORB buy-only 0.5% cap +0.089% (luck 0.23) vs buy at 10:00 -0.309%. Trend Join 270 trades 4% won -0.506% (older -0.465, newer -0.547). Nothing proven.
- Ideas, long (10 years): noise band SPY -0.039% (1 good year), QQQ -0.010% (2 good years); QQQ ORB -0.035%/-0.047% vs buy at 10:00 -0.045%; busy-stock breakout -0.172% vs others -0.159% (older -0.190, newer -0.156); Trend Join -0.069%, every year negative. No edge.
- Random entries (rule since 12-25, not comparable with earlier nights): none better than random after correction (best VWAP reclaim +0.045R, luck 0.060; ORB +0.107R, luck 0.075); channel breakout worse than random. Let winners run: 15,410 trades -0.091R vs -0.094R as traded, gap +0.003R (luck 0.36); older +0.005 (0.59), newer +0.001 (0.24). No real difference.
- Agreement: older same-family +0.21R, other-family +0.17R (luck 0.000); newer +0.05R (0.14) and +0.01R (0.60). Does not hold in the newer half (and its luck figures are too optimistic).
- Bottoming tail (503 symbols, 20 years daily): -0.211% vs ordinary -0.028%, worse in both halves. Not an edge.
- Two-close breakout (68 stocks, 59 days): A 6,042 trades 36% -0.225R; B 3,472 trades 39% -0.223R; per-day gap +0.005R, luck 0.38. **Prediction held** (5th night).
- Daily-range filter (15,400 trades): 21% skipped; skipped -0.061R vs kept -0.091R (luck 0.96); older -0.022 vs -0.089, newer -0.126 vs -0.094 (luck 0.11); practice skipped 94 -0.27R vs kept 1,201 -0.08R (luck 0.020). **Prediction did not hold**; halves disagree; not recommended.
- Outside-value day (261 stocks, 1.7 million replay trades): 64% outside days; outside -0.247R vs inside -0.250R (luck 0.28); both halves the same. The file now says **prediction did not hold** (outside share 64%, not about a third; I had called this "partly held" because the no-edge part held). Not recommended.
- Stocks vs QQQ (10 years, 265 stocks; HINDSIGHT WARNING - today's most-traded stocks, so past winners are over-represented; dividends not included): QQQ +18.8% a year (worst drop -36%); equal split across 227 stocks with ~10 years +17.8% a year (QQQ same days +17.9%), worst drop -35%; 81 of 265 beat QQQ (56 of 227 full-length). Yesterday's fix works: SN, COHR, SMCI, META, COR now show "(data break: counted from ...)" instead of impossible years. Its day-trading line (-0.081R) was read from the previous win-rate file (stocks_vs_qqq runs two minutes before winrate); tonight's is -0.081R too.
- QQQ hold history: +18.9% a year 2016-12-27 to 2026-12-28; worst drop -35.6% (2021-11 to 2022-12, recovered 2023-12). Worst drop within a year up to -35% (2022), -28% (2020), -23% (2025), -20% (2026).
- QQQ 200-day trend rule (trend200.txt, a comparison): last 10 years rule +14.9% a year (worst drop -23%) vs hold +19.6% (-35%); since 2000 rule +7.1% (-38%) vs hold +8.2% (-83%). Falls less, earns less - as predicted.
- Noise band at different costs (10 years): QQQ at 0.01% +0.030%/trade (9/10 good years, luck 0.005, both halves positive) = about +8.1% a year vs buy-and-hold +18.9%; at 0.02% +0.010% (luck 0.19). SPY flat at 0.01%. **Prediction held.** Fails the buy-and-hold baseline; not recommended.
- Win-rate search v2 (101 stocks - see bug fix): at 0.02% cost, trader stop: 0.25R target 72% won -0.094R, 0.5R 59% -0.086R, 1R 47% -0.081R, 2R 40% -0.076R; wide stop 0.25R 69% -0.059R, 2R 43% -0.049R. No costs: trader-stop lines -0.015R to +0.004R. 122 combinations reach 65%+ wins, none makes money, none passes. **Prediction held.**
- 10-year replay (book_long, raw stops): all 22 strategies lose, 0/10 good years (least bad MACD -0.142R, gap fade -0.133R; worst RSI-2 -0.656R).
- No "WARNING - times nothing ran". Long price history: Massive, 267 stocks, 2016-2026, 0.82 GB, testing only (never learning).
- Market calendar checked: 2027 holidays (01-01, 01-18, 02-15, 03-26, 05-31, 06-18, 07-05, 09-06, 11-25, 12-24) and the 2027-11-26 early close are correct; no 2026-12-31 early close (NYSE has none).

**Recommendation:** none. Nothing passes luck below 1%, both halves, its baseline (including buy-and-hold) and full costs. Whether the main account should stop day trading and hold QQQ is Erik's decision only.

**Trading-rule change tonight: none.**

**Bug fix (test only, trading untouched):** the win-rate file said "101 of 100 stocks done". Cause: `winrate.todo()` takes the top 100 of the busiest-stock list, which shifts from day to day, so a new name that entered the top 100 was studied after the first 100 were done, and this would keep growing. Fix: `always_on.history_batch` now stops the win-rate study once 100 stocks are done and moves on to the 10-year replay as before; the report line now reads "N stocks done (planned 100; ...)". Hand check: with 101 result files, `len(done()) < 100` is False, so the win-rate block is skipped and book_long runs; with 99 files and a stock left to do, it studies that one. The extra stock already studied stays in the totals (its file is on the Mac; not deleted). Fresh reviewer's verdict: OK - no crash, no trading, risk, stop or cost change, fall-through to the 10-year replay still works, nothing reaches learner.py, nothing parses the reworded line.

**Read tonight (Tuesday = stock day-trading):** Gao, Han, Li & Zhou, "Market intraday momentum", Journal of Financial Economics 129(2), 2018 (https://doi.org/10.1016/j.jfineco.2018.05.009). Finding: on SPY, the first half hour's return (from the previous close) predicts the last half hour's return, stronger on volatile and high-volume days and news days. What I took away: it is one trade a day in the last 30 minutes on an index fund, the edge per trade is a few hundredths of a percent, so - like the noise band - it likely disappears at our 0.02% cost each way, and our own late-day entries (15:00+) have been our weakest. No written reason to expect it to beat costs on our setup. Not added.

**Predictions vs actual:** two-close breakout - held (5 nights); daily-range filter - did not hold; outside-value day - did not hold on the share of outside days (64%, not a third), held on no edge; noise band at different costs - held; win-rate search v2 - held; QQQ 200-day trend rule - held. Overnight false break (gold) - no written prediction, 2 trades.

**Tests:** all imports OK (including trend200); `simulate --demo --days 5` ran without errors.

## 2026-12-30 (Wednesday - day 3 of the QQQ competition)

**Running count of ideas and strategies tried: 14** (nothing new tonight; the new setup-tuning test, tune.py, is a measuring test of the existing setups, not a new trading idea).

**COMPETITION (since 2026-12-28 09:31, 3 trading days):** QQQ hold -1.55% ($98,451; worst drop -2.21%) vs main account +0.04% ($100,030; worst drop -0.03%). **Main account leads by 1.58 points.** Days won: main 3, QQQ 0. Practice (not in the contest): 509 trades, 46% won, -0.02R. Three days still say little: QQQ fell three days running and the main account trades small amounts of money. Over 10 years QQQ held made about +18.8-19.5% a year while the day-trading setups lost (-0.081R a trade, win-rate search).

**Scorecard (days before 12-23 marked * paid no exit cost and look about 0.04R better - not a real drop)**
- Main: 12-29 17 trades 47% +0.13R; **12-30 25 trades 56% won, +0.19R**. 5-day: 48% won, +0.03R (was 46%, -0.03R) - the first positive 5-day average. Account $100,030 (+0.03%).
- Practice: 12-29 459 trades 43% -0.05R; **12-30 509 trades 46% won, -0.02R**. 5-day: 43%, -0.07R (was 42%, -0.09R).
- **Break-even win rate vs 70%** (trades since 12-23, full costs): main 85 trades, average win +0.81R, average loss -0.71R -> break-even 46%; actual 48% (2 points above break-even for the first time; 22 short of 70%). Practice 1,701 trades, +0.79R / -0.72R -> break-even 48%; actual 43% (5 short; 27 short of 70%).
- **Practice wider-stop trial** (since 12-23): stop 0.5% or less 1,461 trades 42% won -0.09R; **stop over 0.5% 240 trades 49% won +0.04R**. Today: 432 trades 46% -0.01R vs 77 trades 44% -0.08R - the first trial day the wider group did worse (was better on the first 4 days). Same caution: different setups, and the 10-year replay has 0.75%/1.5% losing (-0.226R vs -0.249R, 0/10 good years); the new tuning test also has the 0.75% stop losing in the holdout years (-0.060R to -0.063R vs -0.084R to -0.086R at 0.5%). No recommendation; any main-account change is Erik's.
- **Better:** win rate AND average R in both accounts today, and both 5-day averages. **Worse:** the wider practice stops today; ANT. Caution: it was a falling day (QQQ about -0.5%) and the main account was mostly short (19 of 25); main gains came almost all from SuperTrend flip (15 trades, 80% won, +0.68R, on trial at quarter size). One good day of one setup is within normal noise.

**Live trades (lessons.json: main 107, practice 1,801+, study 3,000)**
- Main today: SuperTrend flip 15 trades +0.68R; break-and-back 6 trades 1 won -0.60R; 4 single trades (ORB, Holy Grail, Squeeze, Bollinger+RSI). Shorts 19 47% +0.11R, longs 6 83% +0.47R. 10:xx entries 8 trades +0.56R, 14-15:xx 12 trades about -0.07R (the late-day weakness again, few trades). Exits: 6 stops -1.04R, 4 trails +0.72R, 4 1R targets +0.96R, 2 targets +1.51R, 6 end-of-day +0.35R, 3 time stops -0.25R. Why losers lost: news headwind 9, B-setup 9, far from level 7.
- Practice today by setup: RSI-2 72 trades -0.20R, VIX Fix 71 14% won -0.58R (graveyard; practice tries every setup), inside-bar 60 68% +0.42R, break-and-back 58 +0.07R, WaveTrend 47 -0.04R, Bollinger+RSI 31 -0.11R, flag breakout 30 +0.26R, SuperTrend 24 +0.61R. Shorts 245 65% +0.37R vs longs 264 28% -0.38R (a falling day; the short/long gap flips with the market, as on 12-28/12-29). Exits: stops 184 -1.04R, trails 98 +0.72R, time stop 92 -0.29R, targets 66 +1.50R, end-of-day 63 +0.51R. By hour: 10:xx best (+0.10R), 09:xx and 11:xx worst (-0.20R, -0.18R). Why losers lost: B-setup 251, far from level 125, no follow-through 73, opening chop 61.
- No cause with 30+ trades holds up across days and both halves; nothing changed.

**Gold (GC=F):** main: no trade (1 ever, -0.42R). Practice: 1 trade, range-fade short +0.45R (end of day). All practice gold: 9 trades, 56% won, -0.01R. Overnight range breakout (gold) on trial 11 trades -0.24R; overnight false break (gold) on trial 2 trades +0.65R - both unchanged (no signal today).
**ANT (practice only):** 3 trades today: gap fade short -1.03R (stop) and +0.47R (trail), RSI-2 short -1.04R. All ANT: 14 trades, 43% won, -0.16R. Still far too few.

**Strategy statuses:** nothing incubating or proven. On trial: break-and-back (2,699 trades -0.07R), inside-bar (1,992, -0.08R, back on trial), MACD (962, -0.08R, back on trial), SuperTrend (1,218, -0.07R, back on trial), Squeeze Momentum (800, -0.08R, back on trial), and the two gold strategies. Retired: RSI-2 (retired again), Bollinger+RSI, double-top, range-fade, ORB, VWAP reclaim, Holy Grail, double top/bottom break, triangle, head and shoulders. Graveyard unchanged: gap fade, VIX Fix, WaveTrend, Bollinger squeeze, flag breakout, channel breakout, double-bottom. New skip pairs: WaveTrend on META, RSI-2 on PANW, OKTA, FTNT and FFIV, Bollinger+RSI on AMZN, break-and-back on KKR. 10-year replay (262 of 267 stocks, raw stops): all 22 strategies lose, 0/10 good years (least bad gap fade -0.133R, MACD -0.142R; worst RSI-2 -0.656R).

**Evening tests (all 17 files dated 2026-12-30 - all finished today; tune.txt is partial, 15-20 of 100 stocks)**
- Market health (60 days, 16,345 trades; cut-offs before 11-17; newer 8,604): six-sign sizing -0.085R per unit vs current rule -0.084R; mirrored -0.115R. No better. No recommendation.
- Ideas, 59 days: noise band SPY +0.109%/trade (luck 0.17), QQQ +0.128% (luck 0.16) - while holding SPY/QQQ these 59 days lost (-6%, -11%); 2 years of 1-hour bars SPY -0.057%, QQQ +0.001%. QQQ ORB buy-only 0.5% cap +0.104% (luck 0.20) vs buy at 10:00 -0.325%. Trend Join 260 trades 4% won -0.510% (older -0.473, newer -0.547). Nothing proven.
- Ideas, long (10 years): noise band SPY -0.039% (1 good year), QQQ -0.010% (2 good years); QQQ ORB -0.035%/-0.047% vs buy at 10:00 -0.045%; busy-stock breakout -0.172% vs others -0.159% (older -0.190, newer -0.156); Trend Join -0.069%, every year negative. No edge.
- Random entries (rule since 12-25, not comparable with earlier nights): none better than random after correction (best break-and-back +0.030R, luck 0.048; ORB +0.113R, luck 0.064); double-bottom worse than random. Let winners run: 16,331 trades -0.088R vs -0.089R as traded, gap +0.001R (luck 0.38); older +0.006 (0.55), newer -0.004 (0.30). No real difference.
- Agreement: older same-family +0.21R, other-family +0.15R (luck 0.000); newer +0.03R (0.36) and +0.02R (0.51). Does not hold in the newer half (and its luck figures are too optimistic).
- Bottoming tail (503 symbols, 20 years daily): -0.211% vs ordinary -0.028%, worse in both halves. Not an edge.
- Two-close breakout (68 stocks, 59 days): A 6,075 trades 36% -0.213R; B 3,503 trades 40% -0.211R; per-day gap +0.005R, luck 0.39. **Prediction held** (6th night).
- Daily-range filter (16,331 trades): 21% skipped; skipped -0.069R vs kept -0.084R (luck 0.82); older -0.027 vs -0.088 (0.996), newer -0.137 vs -0.081 (0.013); practice alone skipped 163 -0.33R vs kept 1,638 -0.05R (luck 0.000) but study trades go the other way (0.97). **Prediction did not hold**; halves disagree; not recommended. Worth watching only in the live practice trades.
- Outside-value day (261 stocks, 1.7 million replay trades): 64% outside days; outside -0.247R vs inside -0.250R (luck 0.28); both halves the same. Prediction did not hold (share), no edge. Not recommended.
- Stocks vs QQQ (10 years, 265 stocks; HINDSIGHT WARNING - today's most-traded stocks, so past winners are over-represented; dividends not included): QQQ +18.8% a year (worst drop -36%); equal split across 227 stocks with ~10 years +17.8% a year (QQQ same days +17.9%), worst drop -35%; 81 of 265 beat QQQ (56 of 227 full-length). Day-trading setups -0.081R a trade over the same years.
- QQQ hold history: +18.9% a year 2016-12-27 to 2026-12-28; worst drop -35.6% (2021-11 to 2022-12, recovered 2023-12).
- QQQ 200-day trend rule (comparison): last 10 years rule +14.9% a year (worst drop -23%) vs hold +19.5% (-35%); since 2000 rule +7.1% (-38%) vs hold +8.2% (-83%). Falls less, earns less - as predicted.
- Noise band at different costs (10 years): QQQ at 0.01% +0.030%/trade (9/10 good years, luck 0.005, both halves positive) = about +8.1% a year vs buy-and-hold +18.9%; at 0.02% +0.010% (luck 0.19). SPY flat at 0.01%. **Prediction held.** Fails the buy-and-hold baseline; not recommended.
- Win-rate search v2 (101 stocks, complete): at 0.02% cost, trader stop: 0.25R target 72% won -0.094R, 1R 47% -0.081R, 2R 40% -0.076R; wide stop 0.25R 69% -0.059R, 2R 43% -0.049R. 122 combinations reach 65%+ wins, none makes money, none passes. **Prediction held.**
- **NEW: setup tuning, round 1 (tune.py, tune.txt; added today at Erik's request "change set ups on the last 10 year stock test till its perfected"):** 864 versions per setup (stop 0.5/0.75/1%, target 1R/2R/3R/none, breakeven on/off, time-of-day, daily trend, volume filters) x 22 setups = 19,008 versions; chooses on 2017-2022 only, checks on 2023-2026 only; costs 0.02% each way. Partial (15 of 100 stocks in the file): all chosen versions together train +0.080R -> holdout -0.073R a trade - the drop shows how much choosing flatters. Passed: none. Closest: Squeeze Momentum (1% stop, 3R, early entries) holdout +0.071R, luck 0.29; flag breakout (0.5% stop, no target, mid-day, with trend, not heavy volume) holdout +0.076R, luck 0.18 - both far from 1%, and the 1% stop is above the hard limits. Stop sizes, all setups, no filters, holdout: 0.5% -0.084 to -0.086R, 0.75% -0.060 to -0.063R, 1% -0.040 to -0.044R - wider loses less, but all lose. **Prediction holding so far** (wait for all 100 stocks). Even a passing version could not be used with a stop above 0.5% on the main account, and any change from it is Erik's decision.
- No "WARNING - times nothing ran". Long price history: Massive, 267 stocks, 2016-2026, 0.82 GB, testing only (never learning). Several long tests end on 2026-12-28 (the newest two days are not downloaded yet - normal).
- Market calendar checked: tomorrow 2026-12-31 is a normal full day; 2027-01-01 holiday in place; 2027 list and the 2027-11-26 early close correct.

**Recommendation:** none. Nothing passes luck below 1%, both halves, its baseline (including buy-and-hold) and full costs. Whether the main account should stop day trading and hold QQQ is Erik's decision only.

**Trading-rule change tonight: none.** No bug fixes tonight (no code changed, so no reviewer was needed).

**Read tonight (Wednesday = gold intraday):** Blose, Gondhalekar & Kort, "Overnight versus day returns in gold and gold related assets", Journal of Economics and Finance 42(3), 2018, pp. 526-549 (https://ideas.repec.org/a/spr/jecfin/v42y2018i3d10.1007_s12197-017-9403-0.html). Finding: for COMEX gold futures, the London fix, gold miners and gold funds, returns from the close to the next open are positive and returns from the open to the close are negative, in up and down gold markets, and the authors say it stays economically important after costs. What I took away: the profitable side is holding overnight, which our trader may not do (flat by 15:50); the day side would mean a short-gold-at-the-open bias, but the paper gives no 5-minute rule, stop or cost figures I could check (full text restricted). Our few live gold trades (9 practice, mostly shorts, -0.01R) are far too few to say anything. No clear written rule with published after-cost evidence for 5-minute trades, so not added.

**Predictions vs actual:** two-close breakout - held (6 nights); daily-range filter - did not hold; outside-value day - did not hold on the share, held on no edge; noise band at different costs - held; win-rate search v2 - held; QQQ 200-day trend rule - held; setup tuning round 1 - holding so far (partial). Overnight false break (gold) - no written prediction, 2 trades.

**Tests:** all imports OK (including trend200 and tune); `simulate --demo --days 5` ran without errors.

## 2026-12-31 (Thursday, daytime) - Erik's request: gold overnight account

**Running count of ideas and strategies tried: 15** (15th: gold overnight, buy GLD near the close and sell at the next open).

**Erik's decision (2026-12-31, in this session):** after last night's reading he said "you can add overnight part to gold", then chose "Own pretend account" (over "test on history only" or "main account"), and added "whatever is good to make money, and add percentages on the outside is good". So: a separate pretend $100,000 gold overnight account, like the QQQ hold account, with its result shown in %. **The main and practice accounts are unchanged** (still flat by 15:50, same stops, sizes and limits). The QQQ hold account and this gold overnight account are now the only positions allowed overnight, both by Erik's choice; neither goes through `_try_entry` (they are not BOOK strategies) and neither is sent to a broker.

**Reason and source (written before any testing):** Blose, Gondhalekar & Kort, "Overnight versus day returns in gold and gold related assets", Journal of Economics and Finance 42(3), 2018 (https://ideas.repec.org/a/spr/jecfin/v42y2018i3d10.1007_s12197-017-9403-0.html): gold futures, the London fix and gold funds rise close-to-open and fall open-to-close, in up and down markets, "economically important even with transaction costs" (their exact cost figures are behind a paywall).

**Rule (gold_night.py):** buy GLD with all the account's pretend cash at the close of the 15:50 bar (12:50 on a 1 pm early close), sell at the next trading day's 09:30 opening price (if the program isn't running by 09:45, sell at the latest price, marked "late"). No stop. 0.02% on every buy and sale. State in gold_night.json on the Mac (never uploaded). REPORT.txt shows a "GOLD OVERNIGHT" line under the QQQ scoreboard: value, % since start, nights, nights up, average % a night, and GLD's own % since the first buy. First buy: Monday 2027-01-04 at about 15:55 (the Mac installs the update after today's close; 2027-01-01 is a holiday).

**Evening test (gold_night.txt, runs after the QQQ hold test):** the same rule on the stored 10 years of GLD 5-minute bars at 0%, 0.01% and 0.02% each way, vs the day side and vs holding GLD; by year, older/newer halves, luck. Derived percentages only; nothing reaches learner.py.

**PREDICTION (written before the first run):** with no costs the overnight side makes money, clearly more than the day side (about flat or negative), in most years, luck below 1%. At 0.02% each way (about 0.04% a night, roughly 10% a year in costs) it makes only about +2% to +8% a year and earns LESS than just holding GLD (about +12% to +18% a year over these years); at 0.01% closer but still behind holding. If that holds, the honest advice will be that holding gold beats trading it overnight - Erik's decision.

**Hand check (made-up bars - no GLD prices can be downloaded in this workspace; the stored history is only on the Mac):** day 1 the 15:50 bar closes at $402.00, day 2 opens at $404.00. Shares = 100,000 x (1 - 0.0002) / 402 = 248.70; sale = 248.70 x 404 x (1 - 0.0002) = $100,457.32, a night of +0.4573%. The code gives exactly $100,457.32 and +0.4573%. The test function gives the same night as (404/402 - 1) = +0.4975% before costs, and day sides (402/398 - 1) = +1.005% and (401/404 - 1) = -0.743%, all exactly matching. Also checked: no second buy in the same window, no sale before the 09:30 bar is complete, a "late" sale after a missed morning, and a log line when the 15:50 bar is missing. The next review should hand-check the first real night from the Mac's log against GLD's real 15:50 close and next open.

**Fresh reviewer's verdict: OK to push** - main and practice accounts untouched (GLD is never added to the practice account's prices), costs on both sides, no look-ahead (the live account and the test use the same two prices), restarts, weekends and holidays handled, errors can't break the live loop, file names match the evening-test upload. Its small points, fixed before pushing: a missed 15:50 bar now writes a log line; "GLD itself since then" now starts at the first buy price, not the first price seen; docstring corrected (12:50 bar on early closes); the hold line labelled "15:50 to 15:50". Left as they are: an extra one-ticker download each 5 minutes when GLD isn't already loaded (after both accounts have traded, so it changes nothing for them); demo mode writes the state file, like hold.py.

**Tests:** all imports OK (including gold_night); `simulate --demo --days 5` ran without errors.

## 2026-12-31 (Thursday evening - day 4 of the QQQ competition)

**Running count of ideas and strategies tried: 15** (nothing new tonight).

**COMPETITION (since 2026-12-28 09:31, 4 trading days):** QQQ hold -2.77% ($97,232; worst drop -3.46%) vs main account +0.04% ($100,033; worst drop -0.03%). **Leader: main account by 2.81 points.** Days won: main 4, QQQ 0. Practice (not in the contest) today: 516 trades, 40% won, -0.15R. Four days is far too short to mean anything; over 10 years QQQ made about +18.9% a year while the day-trading setups lost (see below). Whether to switch is Erik's decision only. Gold overnight account: first buy Monday 2027-01-04 (tomorrow is a holiday).

**Scorecard (costs on entry and exit from 2026-12-23; days before are marked * and are about 0.04R a trade higher for that reason only):**
- Main: today 20 trades, 60% won, **+0.24R** (5-day: 51% won, +0.13R; yesterday 56%, +0.19R). Since 12-23: 105 trades, 50.5% won, +0.07R; average win 0.86R, average loss 0.74R, so **break-even win rate 46%**; 70% goal is 10 points away and the 10-year search says 70% only comes with 0.25R targets that lose money.
- Practice: today 516 trades, 40% won, **-0.15R** (5-day: 42%, -0.08R; yesterday 46%, -0.02R). Since 12-23: 2,217 trades, 42% won, -0.09R; break-even win rate 48%.
- **Better:** main win rate and average R, today and 5-day (3rd good day in a row). **Worse:** practice win rate and average R today, and its 5-day average R slipped (-0.07 -> -0.08R).
- **Practice wider-stop trial:** since 12-23, stop 0.5% or less 1,915 trades 41% won -0.10R; stop over 0.5% 302 trades 45% won -0.04R. Today alone the wider stops did worse (62 trades, 30% won, -0.35R vs 454 trades, 40%, -0.12R). Overall the wider stops still lose less; still a trial, Erik's decision.

**Live trades (lessons.json: main 127, practice 2,331, study 3,000)**
- Main today: SuperTrend flip 16 trades 62% +0.31R (on trial, quarter size; main all-time 36 trades +0.41R); single trades: Bollinger+RSI +0.96R, VWAP reclaim +0.96R, Holy Grail -1.04R, head and shoulders -1.04R. Longs 13 +0.13R, shorts 7 +0.44R. By hour: 10:xx 2 trades +1.75R, 14:xx 5 trades -0.31R, 15:xx 8 trades +0.15R (many late SuperTrend longs 14:55-15:25 into the year-end close). Exits: 5 stops -1.04R, 4 1R targets, 3 trails +1.34R, 1 target, 7 end-of-day +0.07R. Why losers lost: against the market 8, B-setup 8, far from level 6, news headwind 6.
- Main by hour since 12-23 (105 trades): 10:xx 32 trades +0.28R, 11:xx 19 -0.22R, 14:xx 21 -0.06R, 15:xx 29 +0.04R - small groups, no change.
- Practice today by setup: RSI-2 78 -0.19R, break-and-back 74 -0.06R, inside-bar 67 +0.10R, VIX Fix 51 17% won -0.57R (graveyard; practice tries everything), Bollinger+RSI 45 -0.37R, WaveTrend 43 -0.14R, MACD 30 -0.31R, flag breakout 25 68% +0.46R, SuperTrend 24 +0.29R. Shorts 270 +0.01R vs longs 246 -0.33R. By hour: 10:xx +0.08R and 15:xx +0.09R best; 09:xx -0.44R worst. Exits: stops 184, time stops 124 -0.34R, trails 74 +0.80R, end-of-day 69 +0.26R, targets 65. Why losers lost: against the market 312, B-setup 284, far from level 127, no follow-through 103.
- Practice by hour since 12-23, older vs newer half: 09:xx -0.19/-0.17R (worst in both halves, 349 trades), 10:xx -0.14/+0.13R, 15:xx -0.21/+0.13R - only the opening half hour is consistently bad, and it already counts as "opening chop" in the learner. Not a new cause; nothing changed.

**Gold (GC=F):** main: no trade today (1 ever, -0.42R). Practice: no gold trade today; all practice gold 9 trades, 56% won, -0.01R. Gold strategies on trial unchanged: overnight range breakout 11 trades -0.24R, overnight false break 2 trades +0.65R.
**ANT (practice only):** 3 trades today: Bollinger+RSI long -1.03R, VWAP reclaim long -1.04R, opening-range short +0.46R. All ANT: 17 trades, 41% won, -0.23R. Still too few.

**Strategy statuses (learner changes today):** break-and-back **retired** (2,895 trades -0.07R), inside-bar retired again, MACD retired again; on trial: SuperTrend flip (1,394 trades +0.00R; new days 393 +0.20R), Squeeze Momentum (854, -0.07R), the two gold strategies. Retired: RSI-2, Bollinger+RSI, double-top, ORB, VWAP reclaim, Holy Grail, double top/bottom break, triangle, head and shoulders, break-and-back, inside-bar, MACD. Graveyard unchanged (8). New skip pairs: break-and-back on AMD/WDC, Holy Grail on COIN, RSI-2 on CDNS/APO/HOOD/CIEN. Nothing incubating or proven.

**Evening tests (all dated 2026-12-31 - all finished today, including tune.txt now 100/100 stocks)**
- Market health (61 days, 17,431 trades; newer 9,690): six-sign sizing -0.049R per unit vs current rule -0.063R; mirrored -0.118R. Slightly better tonight, last night slightly worse - flips night to night, still losing. No recommendation.
- Ideas, 59 days: noise band SPY +0.110%/trade (luck 0.18), QQQ +0.134% (0.16) while holding lost (-6.7%, -12.1%); 2 years 1-hour SPY -0.067%, QQQ +0.004%. QQQ ORB buy-only 0.5% cap +0.098% (0.22) vs buy at 10:00 -0.346%. Trend Join 258 trades 4% won -0.510%. Nothing proven.
- Ideas, long (10 years): noise band and QQQ ORB lose; busy-stock breakout -0.171% vs others -0.159% (older -0.188, newer -0.155); Trend Join -0.068%, every year negative. No edge.
- Random entries (this file still uses the old per-trade luck): SuperTrend +0.091R over random (p 0.000), inside-bar +0.049R (0.004), break-and-back +0.047R (0.004) "beat random" - first night any does. **But see bug fix below:** per-trade luck is too optimistic; from tomorrow p is on daily averages with an older/newer split. Not acted on either way. Let winners run: 17,403 trades -0.080R vs -0.082R as traded, gap +0.002R (luck 0.36); older +0.007, newer -0.001. No real difference.
- Agreement: older same-family +0.21R, other-family +0.15R (luck 0.000); newer +0.009R (0.79) and +0.011R (0.66). Fails in the newer half.
- Bottoming tail (503 symbols, 20 years): -0.211% vs ordinary -0.028%, worse in both halves.
- Two-close breakout: A 5,891 trades -0.207R, B 3,394 -0.204R, per-day gap +0.008R (luck 0.32). **Prediction held** (7th night).
- Daily-range filter: skipped -0.069R vs kept -0.076R (0.65); older 0.997, newer 0.001 - halves disagree. Practice alone skipped 210 trades -0.28R vs kept -0.07R (0.000), study the other way (0.89). **Prediction did not hold**; not recommended; keep watching the practice line.
- Outside-value day: 64% outside; -0.247R vs -0.251R (0.069); same in both halves. Not recommended.
- Stocks vs QQQ (10 years; **HINDSIGHT WARNING** - today's most-traded stocks, past winners over-represented; dividends not included): QQQ +18.8% a year (worst drop -36%); equal split over 230 full-length stocks +17.8% vs QQQ same days +17.9%, worst drop -35%; 82 of 268 beat QQQ (57 of 230 full-length). Day-trading setups -0.081R a trade over the same years.
- QQQ hold history: +18.9% a year 2016-12-27 to 2026-12-28; worst drop -35.6% (2021-11 to 2022-12). QQQ 200-day trend rule: 10 years +14.9% a year (drop -23%) vs hold +19.4% (-35%). Falls less, earns less.
- Noise band at costs (10 years): QQQ at 0.01% +0.030%/trade (9/10 good years, luck 0.005) = about +8.1% a year vs hold +18.9%. SPY flat at 0.01%. Prediction held; fails the buy-and-hold baseline.
- Win-rate search v2 (101 stocks): trader stop at 0.02%: 0.25R target 72% won -0.094R, 1R 47% -0.081R, 2R 40% -0.076R; no costs about 0R. 122 combinations with 65%+ wins, none makes money. Prediction held.
- 10-year replay (266 of 270 stocks, raw stops): every strategy loses, 0/10 good years. Stop limits: 0.5% -0.248R, 0.75% -0.226R, 1% -0.217R a trade.
- **Setup tuning round 1 (tune.txt) - now complete, 100 of 100 stocks:** 19,008 versions; all chosen versions together train +0.048R -> holdout -0.027R a trade. **Passed: none.** Best holdouts (VWAP reclaim 1% stop +0.106R luck 0.17; Bollinger+RSI +0.070R 0.16) fail luck and the stock-breadth check, and several use stops above the 0.5% limit. Stop sizes holdout: 0.5% -0.078 to -0.086R, 0.75% -0.053 to -0.058R, 1% -0.039 to -0.040R. **Prediction held** (holdout under +0.03R, at most 1-2 pass, 1% stop still loses). Note SuperTrend's current version loses over 10 years (holdout -0.072R) even though it is doing well live - so its live run is more likely luck than edge.
- **Gold overnight test (first run, gold_night.txt, GLD 2016-12-27 to 2026-12-28):** no costs: overnight +0.049%/night, about +12.3% a year, 10/11 good years, luck 0.001, both halves positive, worst drop -18%; day side -0.9% a year (luck 0.56). At 0.01% each way: +6.7% a year, 6/11 years, luck 0.035. At 0.02%: +1.5% a year, 5/11, luck 0.29. Holding GLD: +11.3% a year, worst drop -35%. **Prediction: held** on direction (overnight beats day side without costs; at 0.01-0.02% it trails holding GLD); slightly off on size (0.02% gave +1.5%, predicted +2 to +8%; GLD hold +11.3%, predicted +12 to +18%). At a realistic cost it does not pass (luck above 1%, not most years) and earns less than holding gold. The live pretend account runs anyway (Erik's choice); it records 0.02% each way.
- No "WARNING - times nothing ran". Long price history: Massive, 270 stocks, 2016-2026, 0.83 GB, testing only (never learning). Long tests end 2026-12-28 (newest days not yet downloaded - normal).
- Market calendar checked: 2027-01-01 holiday in place; 2027 list (Jan 18, Feb 15, Mar 26 Good Friday, May 31, Jun 18, Jul 5, Sep 6, Nov 25, Dec 24) and the 2027-11-26 early close are correct.

**Recommendation:** none. Nothing passes luck below 1% (on daily averages), both halves, its baseline (including buy-and-hold) and full costs. Whether the main account should stop day trading and hold QQQ is Erik's decision only.

**Trading-rule change tonight: none.**

**Bug fix (test only, benchmark.py - random-entry yardstick):** the luck chance for each strategy's edge over random entries treated every trade as independent, so it was too small (the rules require daily averages when many stocks trade the same day). Now: luck p is a one-sided test on the daily averages of the edge; new columns "days", "older", "newer" (edge in each half, split at the middle day); "beats" and "worse" also need the daily-average edge to have the same sign. Benjamini-Hochberg and thresholds unchanged; nothing in the trading changes. Do not compare verdicts from before tonight with those from tomorrow on. Hand check (synthetic bars, no real prices): first trade of setup X on 2026-11-02 enters at the 10:30 close 100.4184, stop 99.9163, target 101.4226; the stop is touched on the 11:30 bar, so -1.0R - the code gives exactly -1.0R; an independent recomputation of setup X's daily averages gave 20 days, edge +0.002R, p 0.496, exactly the table's numbers. **Fresh reviewer's verdict: OK to push**; its one real point (edge sign vs the daily-average sign could disagree on the verdict) and two nits (stale comment, "split at None" header with no data) were fixed before pushing.

**Read tonight (Thursday = stock day-trading):** Gao, Han, Li & Zhou, "Market intraday momentum", Journal of Financial Economics 129(2), 2018, pp. 394-414 (https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414). Finding: on SPY 1993-2013, the first half-hour's return (from the prior close) predicts the last half-hour's return, stronger on volatile, busy and news days, and in ten other big ETFs. What I took away: the trade happens in the last 30 minutes (15:30-16:00), but our trader must be flat by 15:50, so it could only catch 20 minutes of it; the page gives no after-cost figures, and the study ends in 2013. It is close to the noise-band idea we already test (which loses to buy-and-hold). No clear rule with published after-cost evidence that fits our limits, so not added.

**Predictions vs actual:** two-close breakout - held (7 nights); daily-range filter - did not hold; outside-value day - did not hold on the share, held on no edge; noise band at different costs - held; win-rate search v2 - held; QQQ 200-day trend rule - held; setup tuning round 1 - **held (complete)**; gold overnight test - held on direction, a little too high on the size of the returns. Overnight false break (gold) - no written prediction, 2 trades.

**Tests:** all imports OK; `simulate --demo --days 5` ran without errors.

## 2027-01-01 (Friday evening - New Year's Day, market closed)

**No trading today (NYSE holiday), so 0 new trades: no strategy logic changed (rule for holidays).** Latest trade in lessons.json is 2026-12-31 15:50; practice_today.json is still 2026-12-31.

**Running count of ideas and strategies tried: 18** (the three slower strategies in slow.py - stock momentum top-10, dual momentum, SPY RSI-2 dip - count as 16th to 18th; setup tuning round 1 was the 15th).

**COMPETITION (since 2026-12-28 09:31, 4 trading days, unchanged - holiday):** QQQ hold -2.77% ($97,232; worst drop -3.46%) vs main account +0.04% ($100,033; worst drop -0.03%). **Leader: main account by 2.81 points.** Days won: main 4, QQQ 0. Practice (not in the contest) last day 12-31: 516 trades, 40% won, -0.15R. Four days mean nothing; over 10 years QQQ made about +18.9% a year while the day-trade setups lost. Gold overnight: first buy Monday 2027-01-04 at 15:55 (hold.py/gold account skip the holiday).

**Scorecard:** no new day. As of 12-31: main last day 60% won +0.24R, 5-day 51% won +0.13R, break-even win rate 46%, 70% goal 10 points above the last day and 19 above the 5-day; practice 5-day 42% -0.08R, break-even 48%. Wider practice stops (over 0.5%) still lose less overall (302 trades -0.04R vs 1,915 trades -0.10R). **From Monday 2027-01-04 the main account uses the exact 1% stop and 2% target (Erik's decision today, same dollar risk, half the shares)** - main-account R results from then on are NOT directly comparable with 2026 days; costs on both sides since 2026-12-23 (about 0.04R lower than before, not a real drop). The code has MAIN_STOP = 1.0, MAIN_TARGET = 2.0, min_stop_floor 1.0 in place (checked).

**Evening tests (all dated 2027-01-01 except slow.txt):**
- **slow.txt did not run tonight.** slow.py was pushed at 17:08 New York time, after the evening tests had started (17:03), so the Mac did not have it yet. It should pick it up at its next hourly update check and run tomorrow evening. Its prediction is in the file.
- Random entries - **first night with the fixed luck chance (daily averages):** nothing beats random any more. SuperTrend flip +0.086R over random (older +0.021, newer +0.133, luck 0.026), break-and-back +0.051R (0.070), inside-bar +0.083R (0.43). Last night's "beats random" verdicts came from the too-small per-trade luck. Double-bottom WORSE than random (-0.191R; retired anyway). Let winners run: gap +0.001R (luck 0.36; older +0.007, newer -0.004) - no difference.
- Market health (61 days, newer 10,100 trades): six-sign sizing -0.049R per unit vs current rule -0.059R; mirrored -0.118R. Still losing either way; no recommendation.
- Agreement: older +0.21R / +0.14R (luck 0.000); newer +0.003R (0.93) / +0.002R (0.93). Fails in the newer half.
- Two-close breakout: per-day gap +0.007R (luck 0.34) - no difference; prediction held (8th night).
- Daily-range filter: skipped -0.068R vs kept -0.072R (0.61); older half 0.994, newer half 0.003 - the halves disagree, so not real. Practice alone skipped 208 trades -0.285R vs kept -0.069R (0.000). Not recommended; keep watching.
- Ideas, ideas_long, bottoming tail, outside-value day, stocks vs QQQ (HINDSIGHT - equal split +17.8%/yr vs QQQ +17.9%), QQQ hold, trend200 (10 yrs +14.9%/yr, drop -23% vs hold +19.7%, -35%), noise band at costs, gold overnight (0.02% each way +1.5%/yr vs hold GLD +11.3%), win-rate search, 10-year replay, tune.txt: same long data as last night, same results - nothing passes.
- No test failed to run except slow.txt (not yet on the Mac).

**Gold (GC=F) and ANT:** no trades (holiday). Totals unchanged: practice gold 9 trades -0.01R; ANT 17 trades 41% won -0.23R.

**Strategy statuses:** unchanged from 12-31 (no learner run on new trades). On trial: SuperTrend flip, Squeeze Momentum, the two gold strategies. Nothing incubating or proven. Graveyard 8.

**Recommendation:** none. **Trading-rule change tonight: none. Bug fixes: none.** Market calendar re-checked: 2027 holidays and the 2027-11-26 early close are in place.

**Read tonight:** nothing new (holiday, no trades; the slow-strategy sources were read when slow.py was written).

**Predictions vs actual:** two-close breakout held; other tests unchanged from last night; slow.txt prediction to be judged after its first run.

**Tests:** all imports OK (including slow); `simulate --demo --days 5` ran without errors. No code changed.
