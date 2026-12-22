#!/bin/bash
# Double-click me and leave the window open. Trades live (paper) in market hours, studies past charts the rest of the time.
cd "$(dirname "$0")"
PY=python3
for p in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3; do
  [ -x "$p" ] && PY="$p" && break
done
"$PY" -m pip install -q -r requirements.txt >/dev/null 2>&1
# keep the Mac awake, and restart automatically if anything ever crashes
while true; do
  caffeinate -ims "$PY" soloway_trader.py always-on
  code=$?
  [ $code -eq 0 ] && break
  if [ $code -eq 3 ]; then echo "Restarting with the new version..."; sleep 2; continue; fi
  echo "Restarting in 60 seconds..."; sleep 60
done
read -p "Stopped. Press Return to close."
