#!/bin/bash
# Double-click me on a trading day before 9:30 am New York time. Leave the window open until 4 pm.
cd "$(dirname "$0")"
PY=python3
for p in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3; do
  [ -x "$p" ] && PY="$p" && break
done
caffeinate -i "$PY" soloway_trader.py autopilot
read -p "Autopilot stopped. Press Return to close."
