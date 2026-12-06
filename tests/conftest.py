import pytest

from research_news.config import render_config, default_config
from research_news.util import Home, write_text


def make_paper(key, title, abstract="", source="Journal of Climate", group="journal", broad=False, date="2026-11-20"):
    return {"key": key, "doi": key, "url": f"https://doi.org/{key}", "title": title, "title_text": title,
            "authors": ["A. Author", "B. Author"], "source": source, "short": source, "group": group,
            "broad": broad, "date": date, "abstract": abstract}


@pytest.fixture
def home(tmp_path):
    h = Home(tmp_path / "rn")
    cfg = default_config()
    cfg["settings"]["open_page"] = False
    cfg["settings"]["fetch_missing_abstracts"] = 0
    write_text(h.config, render_config(cfg))
    return h
