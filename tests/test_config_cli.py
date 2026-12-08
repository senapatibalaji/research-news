import re

import yaml

from research_news.cli import main
from research_news.config import default_config, load_config, presets, render_config
from research_news.util import Home


def test_default_config_round_trips():
    cfg = default_config()
    loaded = yaml.safe_load(render_config(cfg))
    assert loaded["interests"] == cfg["interests"]
    assert loaded["journals"] == cfg["journals"]
    assert loaded["preprints"] == cfg["preprints"]
    assert loaded["settings"]["ai"]["provider"] == "none"
    assert loaded["settings"]["top_pick_min_score"] == 12


def test_long_values_keep_their_comments_separate():
    # A typical email is long enough to reach the comment column; the # must still have a space before it.
    cfg = default_config()
    cfg["settings"]["contact_email"] = "first.lastname@example.ac.uk"
    cfg["settings"]["browser"] = "/Applications/Firefox.app"
    cfg["settings"]["ai"]["claude_command"] = "/opt/homebrew/bin/claude"
    cfg["settings"]["ai"]["model"] = "claude-sonnet-5-5"
    loaded = yaml.safe_load(render_config(cfg))
    assert loaded["settings"]["contact_email"] == "first.lastname@example.ac.uk"
    assert loaded["settings"]["browser"] == "/Applications/Firefox.app"
    assert loaded["settings"]["ai"]["claude_command"] == "/opt/homebrew/bin/claude"
    assert loaded["settings"]["ai"]["model"] == "claude-sonnet-5-5"


def test_broken_config_gives_a_clear_message(tmp_path, capsys):
    home = tmp_path / "h"
    assert main(["init", "--defaults", "--home", str(home)]) == 0
    cfg = home / "config.yaml"
    text = cfg.read_text(encoding="utf-8")
    broken = re.sub(r"(?m)^  contact_email:.*$", "  contact_email: someone@example.org# note: here", text)
    assert broken != text
    cfg.write_text(broken, encoding="utf-8")
    assert main(["run", "--no-open", "--home", str(home)]) == 1
    out = capsys.readouterr().out
    assert "has a mistake on line" in out and "init --force" in out


def test_presets_cover_all_default_journals_without_duplicates():
    p = presets()
    issns = [j["issn"] for name in p["journal_presets"] for j in p["journal_presets"][name]["journals"]]
    assert len(issns) == len(set(issns)) == len(default_config()["journals"])


def test_default_research_is_generic():
    text = default_config()["my_research"].lower()
    assert "ukesm" not in text and "reading" not in text


def test_init_defaults_and_status(tmp_path, capsys):
    home = tmp_path / "h"
    assert main(["init", "--defaults", "--home", str(home)]) == 0
    cfg = load_config(Home(home))
    assert len(cfg["journals"]) == 36
    assert main(["--home", str(home), "init", "--defaults"]) == 1   # refuses to overwrite
    assert main(["status", "--home", str(home)]) == 0
    assert str(home) in capsys.readouterr().out


def test_missing_settings_get_defaults(tmp_path):
    h = Home(tmp_path)
    (tmp_path / "config.yaml").write_text("settings: {lookback_days: 3}\njournals: []\n", encoding="utf-8")
    cfg = load_config(h)
    assert cfg["settings"]["lookback_days"] == 3
    assert cfg["settings"]["ai"]["provider"] == "none"
