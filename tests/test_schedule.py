import os
import plistlib

import pytest

from research_news import schedule
from research_news.util import Home


def test_parse_time():
    assert schedule.parse_time("07:20") == (7, 20)
    assert schedule.parse_time("7.05") == (7, 5)
    for bad in ("25:00", "7", "07:60", "seven"):
        with pytest.raises(ValueError):
            schedule.parse_time(bad)


def test_launchd_plist_is_valid(tmp_path):
    home = Home(tmp_path / "rn")
    data = plistlib.loads(schedule.launchd_plist(home, 7, 20).encode())
    assert data["StartCalendarInterval"] == {"Hour": 7, "Minute": 20}
    assert data["ProgramArguments"][1:4] == ["-m", "research_news", "run"]
    assert data["ProgramArguments"][-2:] == ["--home", str(home.root)]


@pytest.mark.skipif(os.name == "nt", reason="cron is not used on Windows")
def test_cron_line(tmp_path):
    line = schedule.cron_line(Home(tmp_path / "my folder"), 7, 5)
    assert line.startswith("5 7 * * * ")
    assert line.endswith(schedule.CRON_MARK)
    assert "'" in line  # the folder with a space is quoted


def test_windows_script_quotes_paths(tmp_path):
    script = schedule.windows_script(Home(tmp_path / "it's here"), 7, 20)
    assert "-At '07:20'" in script and "StartWhenAvailable" in script
    assert "it''s here" in script  # single quotes doubled for PowerShell


def test_mac_protected_folders(tmp_path, monkeypatch):
    monkeypatch.setattr(schedule.Path, "home", lambda: tmp_path)
    assert schedule.mac_protected(Home(tmp_path / "Documents" / "rn"))
    assert not schedule.mac_protected(Home(tmp_path / "research-news"))
