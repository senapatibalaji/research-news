from research_news import sources

ARXIV_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2611.01234v2</id>
    <published>2026-11-22T10:00:00Z</published>
    <title>A new   look at
      ocean heat</title>
    <summary>  We find more heat.  </summary>
    <author><name>Ada Lovelace</name></author>
    <arxiv:primary_category term="physics.ao-ph"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2611.00001v1</id>
    <published>2026-11-10T10:00:00Z</published>
    <title>Old paper</title><summary>Old.</summary>
  </entry>
</feed>"""


def test_parse_arxiv_stops_at_old_entries():
    papers, done = sources.parse_arxiv(ARXIV_XML, "2026-11-20")
    assert done
    assert len(papers) == 1
    p = papers[0]
    assert p["key"] == "arxiv:2611.01234"
    assert p["title_text"] == "A new look at ocean heat"
    assert p["abstract"] == "We find more heat."
    assert p["short"] == "arXiv physics.ao-ph"


def test_from_crossref_skips_corrections_and_nature_news():
    good = {"DOI": "10.1175/JCLI-D-1", "title": ["Tropical Atlantic variability"], "created": {"date-time": "2026-11-21T00:00:00Z"},
            "author": [{"given": "A", "family": "B"}], "abstract": "<jats:p>Text.</jats:p>"}
    p = sources.from_crossref(good, "Journal of Climate", "J. Climate", "journal", False)
    assert p["doi"] == "10.1175/jcli-d-1" and p["authors"] == ["A B"] and p["date"] == "2026-11-21"
    assert sources.from_crossref({"DOI": "10.1/x", "title": ["Correction to: something"]}, "J", "J", "journal", False) is None
    assert sources.from_crossref({"DOI": "10.1038/d41586-026-1", "title": ["News"]}, "Nature", "Nature", "journal", True) is None


def test_essoar_keeps_first_versions_only(monkeypatch):
    items = [{"DOI": "10.22541/essoar.111/v1", "title": ["First"]},
             {"DOI": "10.22541/essoar.222/v3", "title": ["Revised"]},
             {"DOI": "10.22541/authorea.333/v1", "title": ["Not ESSOAr"]}]
    monkeypatch.setattr(sources, "crossref_items", lambda *a, **k: items)
    got = sources.fetch_essoar("2026-11-20")
    assert [p["key"] for p in got] == ["10.22541/essoar.111"]


def test_egusphere_filter(monkeypatch):
    items = [{"DOI": "10.5194/egusphere-2026-1", "title": ["Preprint"]},
             {"DOI": "10.5194/essd-2026-2", "title": ["Data paper"]}]
    monkeypatch.setattr(sources, "crossref_items", lambda *a, **k: items)
    assert [p["source"] for p in sources.fetch_egusphere("2026-11-20")] == ["EGUsphere"]


def test_fetch_all_survives_a_failing_source(monkeypatch):
    def fake_journal(j, from_date, email=""):
        if j["issn"] == "bad":
            raise OSError("boom")
        return [{"key": j["issn"]}]
    monkeypatch.setattr(sources, "fetch_journal", fake_journal)
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    cfg = {"settings": {"contact_email": ""}, "preprints": {},
           "journals": [{"name": "Good", "issn": "1"}, {"name": "Bad", "issn": "bad"}]}
    papers, errors, checked = sources.fetch_all(cfg, "2026-11-20")
    assert papers == [{"key": "1"}] and checked == ["Good"] and errors[0].startswith("Bad")
