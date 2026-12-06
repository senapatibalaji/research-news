"""Paths, logging and small file helpers."""

import datetime as dt
import json
import os
import sys
from pathlib import Path

_logfile = None


def default_home():
    env = os.environ.get("RESEARCH_NEWS_HOME")
    return Path(env).expanduser() if env else Path.home() / "research-news"


class Home:
    """The folder that holds config.yaml, reports/, data/ and logs/."""

    def __init__(self, path=None):
        self.root = Path(path).expanduser().resolve() if path else default_home()

    @property
    def config(self):
        return self.root / "config.yaml"

    @property
    def reports(self):
        return self.root / "reports"

    @property
    def data(self):
        return self.root / "data"

    @property
    def days(self):
        return self.root / "data" / "days"

    @property
    def seen(self):
        return self.root / "data" / "seen.json"

    @property
    def secrets(self):
        return self.root / "secrets.yaml"

    @property
    def logfile(self):
        return self.root / "logs" / "research-news.log"

    def is_default(self):
        return self.root == default_home().resolve()


def set_logfile(path):
    global _logfile
    _logfile = Path(path)
    _logfile.parent.mkdir(parents=True, exist_ok=True)


def log(msg):
    line = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    if sys.stdout is not None:  # None under pythonw.exe (Windows scheduled task)
        try:
            print(line, flush=True)
        except (OSError, UnicodeEncodeError):
            pass
    if _logfile is not None:
        try:
            with open(_logfile, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def short_date(iso):
    """'2026-11-21' -> '21 Nov' (works on every OS, unlike %-d)."""
    try:
        d = dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{d.day} {d:%b}"


def long_date(d):
    return f"{d:%A} {d.day} {d:%B %Y}"
