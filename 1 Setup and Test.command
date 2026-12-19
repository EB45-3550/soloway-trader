#!/bin/bash
# Double-click me: installs what the program needs, then tests it on the last 10 trading days.
cd "$(dirname "$0")"
PY=python3
for p in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3; do
  [ -x "$p" ] && PY="$p" && break
done
echo "Using Python: $PY"
"$PY" --version || { echo; echo "Python isn't installed yet. Get it from python.org/downloads, then double-click me again."; read -p "Press Return to close."; exit 1; }
# Mac python.org installs need their web certificates set up once, so prices can download
CERT=$(ls -d /Applications/Python\ 3*/Install\ Certificates.command 2>/dev/null | tail -1)
[ -n "$CERT" ] && "$PY" -m pip install --quiet --upgrade certifi >/dev/null 2>&1 && bash "$CERT" >/dev/null 2>&1
echo; echo "Installing the parts the program needs (takes a minute)..."
"$PY" -m pip install --upgrade pip --quiet
"$PY" -m pip install -r requirements.txt || "$PY" -m pip install --user -r requirements.txt
echo; echo "Testing the program on the last 10 trading days of real prices..."
"$PY" soloway_trader.py simulate --days 10
echo; echo "Done. Charts are in the charts folder. You can close this window."
open charts 2>/dev/null
read -p "Press Return to close."
