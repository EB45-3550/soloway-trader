"""
Watchdog: keeps the always-on program honest.

  * The program "checks in" (beat()) every few minutes while it works.
  * A small background thread watches those check-ins. If the program has not checked in for
    30 minutes, it is stuck (usually a download that never finishes), so the watchdog stops it
    and the "0 Always On" window starts it again a minute later.
  * The same thread notices when the Mac was asleep (its own clock jumps ahead), writes that in
    the log and the report, and shows a notification on the Mac when it wakes up, so a sleeping
    Mac never goes unnoticed again.
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from datetime import datetime

STUCK_AFTER = 30 * 60          # seconds without a check-in before restarting
_last_beat = time.time()
_what = "starting"
sleeps: list[str] = []          # "slept 19:16 to 03:15" notes, shown in the report


def beat(what: str = ""):
    global _last_beat, _what
    _last_beat = time.time()
    if what:
        _what = what


def notify(title: str, text: str):
    """macOS notification (does nothing on other systems)."""
    try:
        t = text.replace('"', "'")
        subprocess.run(["osascript", "-e", f'display notification "{t}" with title "{title}" sound name "Basso"'],
                       timeout=10, capture_output=True)
    except Exception:
        pass


def start(log, tz):
    def loop():
        last_wall = time.time()
        while True:
            time.sleep(30)
            now = time.time()
            gap = now - last_wall
            last_wall = now
            if gap > 180:                       # this thread was frozen too: the Mac was asleep
                a = datetime.fromtimestamp(now - gap, tz).strftime("%a %H:%M")
                b = datetime.fromtimestamp(now, tz).strftime("%a %H:%M")
                note = f"Mac was asleep from {a} to {b} ({gap / 60:.0f} minutes) - nothing ran in that time"
                sleeps.append(note)
                del sleeps[:-10]
                log("WARNING: " + note)
                notify("Soloway Trader", f"Your Mac was asleep from {a} to {b}. Keep it plugged in with the lid open.")
                beat()                          # don't count the sleep as being stuck
                continue
            if now - _last_beat > STUCK_AFTER:
                log(f"WARNING: the program was stuck for {(now - _last_beat) / 60:.0f} minutes "
                    f"(last step: {_what}). Restarting it.")
                notify("Soloway Trader", "The program got stuck and is restarting itself.")
                os._exit(4)                     # the "0 Always On" window restarts it in 60 seconds
    threading.Thread(target=loop, daemon=True, name="watchdog").start()
