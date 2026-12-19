"""
Self-update: downloads the newest version of the program from your GitHub page and
replaces only the program files. Your settings (config.json), account, journal, lessons
and charts are never touched.

The address is "update_url" in config.json. Always-on mode checks it when it starts and
then every hour outside market hours. When something changed, it restarts itself.
"""
from __future__ import annotations

import io
import os
import stat
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROGRAM_FILES = (".py", ".command", ".md")
ALSO = {"requirements.txt"}
NEVER = {"config.json", "REPORT.txt"}


def check_and_update(cfg: dict) -> list[str]:
    url = (cfg.get("update_url") or "").strip()
    if not url:
        return []
    import requests
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    changed = []
    for info in z.infolist():
        parts = info.filename.split("/", 1)
        name = parts[1] if len(parts) == 2 else ""
        if not name or "/" in name or name in NEVER:
            continue                                   # only top-level program files
        if not (name.endswith(PROGRAM_FILES) or name in ALSO):
            continue
        data = z.read(info)
        dest = HERE / name
        if dest.exists() and dest.read_bytes() == data:
            continue
        tmp = dest.with_suffix(dest.suffix + ".new")
        tmp.write_bytes(data)
        os.replace(tmp, dest)
        if name.endswith(".command"):
            dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        changed.append(name)
    return changed
