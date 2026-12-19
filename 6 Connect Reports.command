#!/bin/bash
# Run once: lets the program send its report to your GitHub page so Claude can read it.
cd "$(dirname "$0")"
PY=python3
for p in /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3; do
  [ -x "$p" ] && PY="$p" && break
done
"$PY" report_upload.py
read -p "Press Return to close."
