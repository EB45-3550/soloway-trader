#!/bin/bash
cd "$(dirname "$0")"
PY=python3
for p in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3; do
  [ -x "$p" ] && PY="$p" && break
done
"$PY" soloway_trader.py status
echo
"$PY" soloway_trader.py lessons
open charts 2>/dev/null
read -p "Press Return to close."
