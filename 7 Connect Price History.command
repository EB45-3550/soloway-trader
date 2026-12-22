#!/bin/bash
# Run once: paste the key for years of price history (Massive or Alpha Vantage). Price data only - it never trades.
cd "$(dirname "$0")"
PY=python3
for p in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3; do
  [ -x "$p" ] && PY="$p" && break
done
"$PY" history.py
read -p "Press Return to close."
