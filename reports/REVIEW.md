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
