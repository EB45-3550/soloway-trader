#!/bin/bash
# Double-click me: replays the last 50 trading days (stocks + gold) so the program can learn more.
cd "$(dirname "$0")"
PY=python3
for p in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3; do
  [ -x "$p" ] && PY="$p" && break
done
"$PY" soloway_trader.py simulate --days 50 --tickers SPY,QQQ,AAPL,MSFT,NVDA,AMZN,META,GOOGL,AMD,TSLA,GLD,GDX
echo; echo "Done. Select all this text (Command A), copy (Command C) and paste it into the chat."
open charts 2>/dev/null
read -p "Press Return to close."
