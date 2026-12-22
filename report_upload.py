"""
Sends REPORT.txt (and a summary of what it has learned) to your GitHub page, in the
"reports" folder, so Claude can read how the program is doing without you copying anything.

Needs a GitHub access key that can only write to the soloway-trader project. Run
"6 Connect Reports" once to paste it in; it is saved in config.json on your Mac only.
"""
from __future__ import annotations

import base64
import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "https://api.github.com"
_last = {"t": 0.0}


def _repo(cfg: dict) -> str:
    return cfg.get("github_repo", "EB45-3550/soloway-trader")


def _put(cfg: dict, path: str, data: bytes, message: str):
    import requests
    h = {"Authorization": f"Bearer {cfg['github_token']}", "Accept": "application/vnd.github+json"}
    url = f"{API}/repos/{_repo(cfg)}/contents/{path}"
    r = requests.get(url, headers=h, timeout=30)
    sha = r.json().get("sha") if r.status_code == 200 else None
    body = {"message": message, "content": base64.b64encode(data).decode()}
    if sha:
        body["sha"] = sha
    r = requests.put(url, headers=h, json=body, timeout=60)
    if r.status_code >= 300:
        raise RuntimeError(f"GitHub said {r.status_code}: {r.text[:200]}")


def upload(cfg: dict, force: bool = False, min_minutes: int = 30) -> bool:
    """Upload the report if a key is set and it's been at least min_minutes since the last one."""
    if not cfg.get("github_token"):
        return False
    if not force and time.time() - _last["t"] < min_minutes * 60:
        return False
    report = HERE / "REPORT.txt"
    if not report.exists():
        return False
    _put(cfg, "reports/REPORT.txt", report.read_bytes(), "Report update from the Mac")
    # a compact copy of what it learned (newest 3000 study + newest 3000 live trades) for deeper analysis
    try:
        les = json.loads((HERE / "lessons.json").read_text())
        # newest 3000 study trades plus the newest 3000 live trades (main and practice), in their
        # original order - the study floods in thousands of trades, so a plain "newest 3000"
        # would leave out every live trade
        tr = les.get("trades", [])
        live = [k for k, x in enumerate(tr) if (x.get("ctx") or {}).get("acct") in ("main", "practice")]
        study = [k for k, x in enumerate(tr) if (x.get("ctx") or {}).get("acct") not in ("main", "practice")]
        keep = set(live[-3000:]) | set(study[-3000:])
        les["trades"] = [x for k, x in enumerate(tr) if k in keep]
        _put(cfg, "reports/lessons.json", json.dumps(les, default=str).encode(), "Lessons update from the Mac")
    except Exception:
        pass
    acct = HERE / cfg.get("state_file", "paper_account.json")
    if acct.exists():
        _put(cfg, "reports/live_account.json", acct.read_bytes(), "Live paper account update from the Mac")
    pt = HERE / "practice_today.json"
    if pt.exists():
        _put(cfg, "reports/practice_today.json", pt.read_bytes(), "Practice trades today from the Mac")
    _last["t"] = time.time()
    return True


def connect():
    """Ask for the GitHub key in the Terminal window, test it, and save it in config.json."""
    import getpass
    cfg_path = HERE / "config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    print("Paste your GitHub key below and press Return.")
    print("(Nothing shows on screen while you paste. That's normal.)")
    key = getpass.getpass("GitHub key: ").strip()
    if not key:
        print("No key entered. Nothing changed.")
        return
    cfg["github_token"] = key
    cfg.setdefault("github_repo", "EB45-3550/soloway-trader")
    try:
        _put(cfg, "reports/CONNECTED.txt", b"The Mac can send reports.\n", "Mac connected for reports")
    except Exception as e:
        print(f"\nThat key didn't work: {e}")
        print("Check it can write 'Contents' on soloway-trader, then try again.")
        return
    cfg_path.write_text(json.dumps(cfg, indent=2))
    print("\nConnected. The program will now send its report to GitHub by itself.")


if __name__ == "__main__":
    connect()
