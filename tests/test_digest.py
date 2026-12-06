import datetime as dt
import json

from conftest import make_paper
from research_news import summarise
from research_news.digest import run

PAPERS = [
    make_paper("10.1/amoc", "AMOC weakening and tipping points", "We find the AMOC weakens. The ocean warms."),
    make_paper("10.1/rain", "Urban rainfall measurement", "Gauges were compared."),
    make_paper("10.1/bird", "Bird song in cities", "Birds sing louder.", source="Nature", broad=True),
    make_paper("10.1/enso", "ENSO teleconnections to the Indian monsoon", "We show ENSO drives monsoon rainfall.",
               source="Nature", broad=True),
]


def fake_fetch(papers):
    def fetch(cfg, from_date):
        return [dict(p) for p in papers], [], ["Journal of Climate", "Nature"]
    return fetch


def test_run_filters_ranks_and_renders(home):
    out = run(home, no_ai=True, today=dt.date(2026, 11, 24), fetch=fake_fetch(PAPERS))
    day = json.loads((home.days / "2026-11-24.json").read_text(encoding="utf-8"))
    keys = [p["key"] for p in day["papers"]]
    assert "10.1/bird" not in keys                 # broad journal, no matching topics
    assert "10.1/enso" in keys                     # broad journal, but matches topics
    scores = [p["score"] for p in day["papers"]]
    assert scores == sorted(scores, reverse=True)  # best match first
    html = out.read_text(encoding="utf-8")
    assert "AMOC weakening and tipping points" in html and "Top picks for you" in html
    assert (home.reports / "latest.html").exists()


def test_papers_are_not_shown_twice(home):
    run(home, no_ai=True, today=dt.date(2026, 11, 24), fetch=fake_fetch(PAPERS))
    newer = PAPERS + [make_paper("10.1/new", "Southern Ocean warming", "Ocean heat rises.")]
    run(home, no_ai=True, today=dt.date(2026, 11, 25), fetch=fake_fetch(newer))
    day2 = json.loads((home.days / "2026-11-25.json").read_text(encoding="utf-8"))
    assert [p["key"] for p in day2["papers"]] == ["10.1/new"]


def test_second_run_same_day_keeps_the_page(home):
    run(home, no_ai=True, today=dt.date(2026, 11, 24), fetch=fake_fetch(PAPERS))
    run(home, no_ai=True, today=dt.date(2026, 11, 24), fetch=fake_fetch(PAPERS))
    day = json.loads((home.days / "2026-11-24.json").read_text(encoding="utf-8"))
    assert len(day["papers"]) == 3


class FakeBackend:
    def __init__(self):
        self.calls = 0

    def complete(self, system, prompt):
        self.calls += 1
        if "bullet points" in prompt:
            return '["The AMOC paper stands out [p1]."]'
        ids = [line.split('"id": "')[1].split('"')[0] for line in prompt.split("{")[1:] if '"id": "' in line]
        return json.dumps([{"id": i, "summary": f"Summary of {i}.", "why": "Close to your work."} for i in ids])


def test_ai_summaries_and_brief(home, monkeypatch):
    backend = FakeBackend()
    monkeypatch.setattr(summarise, "get_backend", lambda cfg, secrets=None: backend)
    out = run(home, today=dt.date(2026, 11, 24), fetch=fake_fetch(PAPERS))
    day = json.loads((home.days / "2026-11-24.json").read_text(encoding="utf-8"))
    assert all(p.get("summary_by") == "ai" for p in day["papers"])
    assert day["brief"] == ["The AMOC paper stands out [p1]."]
    assert 'href="#p1"' in out.read_text(encoding="utf-8")
    calls = backend.calls
    run(home, rerender=True, today=dt.date(2026, 11, 24))   # nothing new: no new AI calls
    assert backend.calls == calls


def test_ai_failure_falls_back_to_key_sentence(home, monkeypatch):
    def broken(cfg, secrets=None):
        raise RuntimeError("claude not found")
    monkeypatch.setattr(summarise, "get_backend", broken)
    out = run(home, today=dt.date(2026, 11, 24), fetch=fake_fetch(PAPERS))
    html = out.read_text(encoding="utf-8")
    assert "from abstract" in html and "AI summaries off" in html


def test_parse_json_reply_ignores_extra_text():
    assert summarise.parse_json_reply('Here you go:\n```json\n[{"id": "p1"}]\n```') == [{"id": "p1"}]


def test_blocked_publisher_is_not_asked_again(home, monkeypatch):
    import research_news.digest as digest_mod
    from research_news.config import load_config, render_config
    from research_news.util import write_text
    cfg = load_config(home)
    cfg["settings"]["fetch_missing_abstracts"] = 10
    write_text(home.config, render_config(cfg))
    monkeypatch.setattr(digest_mod.time, "sleep", lambda s: None)
    asked = []

    def fake_landing(url, email=""):
        asked.append(url)
        if "10.1038" in url:
            raise digest_mod.Blocked("bot check")
        return "We find the AMOC weakens in this abstract from the publisher page."

    monkeypatch.setattr(digest_mod, "fetch_landing_abstract", fake_landing)
    papers = [make_paper("10.1038/a", "AMOC one"), make_paper("10.1038/b", "AMOC two"),
              make_paper("10.1007/c", "AMOC three")]
    run(home, no_ai=True, today=dt.date(2026, 11, 24), fetch=fake_fetch(papers))
    assert asked == ["https://doi.org/10.1038/a", "https://doi.org/10.1007/c"]


def test_challenge_page_raises_blocked(monkeypatch):
    from research_news import sources
    import pytest
    monkeypatch.setattr(sources, "http_get", lambda *a, **k: b"<html><title>Client Challenge</title></html>")
    with pytest.raises(sources.Blocked):
        sources.fetch_landing_abstract("https://doi.org/10.1038/x")
