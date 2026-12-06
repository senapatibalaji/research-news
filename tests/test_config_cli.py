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
