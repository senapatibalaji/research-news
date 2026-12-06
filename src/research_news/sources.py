"""Fetching new papers: Crossref (journals, ESSOAr, EGUsphere) and arXiv."""

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from . import __url__, __version__
from .text import SKIP_TITLE, clean_abstract, plain, title_html
from .util import log

def api_user_agent(email=""):
    contact = f"; mailto:{email}" if email else ""
    return f"research-news/{__version__} ({__url__}{contact})"


def http_get(url, ua=None, timeout=60, tries=4):
    ua = ua or api_user_agent()
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and k < tries - 1:
                try:
                    wait = float(e.headers.get("Retry-After"))
                except (TypeError, ValueError):
                    wait = 4 * (k + 1)
                time.sleep(min(wait, 60))
                continue
            raise
        except OSError:
            if k < tries - 1:
                time.sleep(4 * (k + 1))
                continue
            raise


# ----------------------------------------------------------------------------- Crossref

def crossref_items(path, filters, email=""):
    params = {"filter": ",".join(filters), "rows": 1000, "cursor": "*",
              "select": "DOI,title,author,abstract,created,URL,type"}
    if email:
        params["mailto"] = email
    items = []
    for _ in range(10):
        url = f"https://api.crossref.org/{path}/works?" + urllib.parse.urlencode(params)
        msg = json.loads(http_get(url, ua=api_user_agent(email)))["message"]
        batch = msg.get("items", [])
        items += batch
        if len(batch) < params["rows"] or not msg.get("next-cursor"):
            break
        params["cursor"] = msg["next-cursor"]
    return items


def from_crossref(it, source, short, group, broad):
    doi = it.get("DOI", "").lower()
    raw_title = " ".join(it.get("title") or [])
    t_text = plain(raw_title)
    if not doi or not t_text or SKIP_TITLE.search(t_text) or doi.startswith("10.1038/d41586"):
        return None  # no title, a correction/erratum etc., or a Nature news item
    authors = []
    for a in it.get("author") or []:
        name = " ".join(x for x in (a.get("given"), a.get("family")) if x) or a.get("name", "")
        if name:
            authors.append(name)
    return {"key": doi, "doi": doi, "url": f"https://doi.org/{doi}", "title": title_html(raw_title),
            "title_text": t_text, "authors": authors, "source": source, "short": short, "group": group,
            "broad": broad, "date": it.get("created", {}).get("date-time", "")[:10],
            "abstract": clean_abstract(it.get("abstract"))}


def fetch_journal(j, from_date, email=""):
    items = crossref_items(f"journals/{j['issn']}", [f"from-created-date:{from_date}", "type:journal-article"], email)
    out = [from_crossref(it, j["name"], j.get("short") or j["name"], "journal", bool(j.get("broad"))) for it in items]
    return [p for p in out if p]


def fetch_essoar(from_date, broad=True, email=""):
    items = crossref_items("prefixes/10.22541", [f"from-created-date:{from_date}", "type:posted-content"], email)
    out = []
    for it in items:
        m = re.match(r"(10\.22541/essoar\.[^/]+)(?:/v(\d+))?$", it.get("DOI", "").lower())
        if not m or (m.group(2) and m.group(2) != "1"):
            continue  # not ESSOAr, or a revised version of an older preprint
        p = from_crossref(it, "ESSOAr", "ESSOAr", "preprint", broad)
        if p:
            p["key"] = m.group(1)
            out.append(p)
    return out


def fetch_egusphere(from_date, broad=True, email=""):
    items = crossref_items("prefixes/10.5194", [f"from-created-date:{from_date}", "type:posted-content"], email)
    out = []
    for it in items:
        if "/egusphere-" in it.get("DOI", "").lower():
            p = from_crossref(it, "EGUsphere", "EGUsphere", "preprint", broad)
            if p:
                out.append(p)
    return out


def search_journals(query, email="", rows=8):
    """Find journals on Crossref by name -> [{name, issn, publisher}]."""
    url = "https://api.crossref.org/journals?" + urllib.parse.urlencode({"query": query, "rows": rows})
    items = json.loads(http_get(url, ua=api_user_agent(email)))["message"].get("items", [])
    out = []
    for it in items:
        types = {t.get("type"): t.get("value") for t in it.get("issn-type", [])}
        issn = types.get("electronic") or types.get("print") or (it.get("ISSN") or [None])[0]
        if issn:
            out.append({"name": it.get("title", "").strip(), "issn": issn, "publisher": it.get("publisher", "")})
    return out


# ----------------------------------------------------------------------------- arXiv

def parse_arxiv(xml_bytes, from_date, broad=False):
    """Atom feed -> (papers on/after from_date, reached_older_entries)."""
    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(xml_bytes)
    out, older = [], False
    entries = root.findall("a:entry", ns)
    for e in entries:
        published = (e.findtext("a:published", "", ns) or "")[:10]
        if published < from_date:
            older = True
            break
        aid = re.sub(r"v\d+$", "", e.findtext("a:id", "", ns).rsplit("/abs/", 1)[-1])
        title = re.sub(r"\s+", " ", e.findtext("a:title", "", ns)).strip()
        cat = e.find("arxiv:primary_category", ns)
        out.append({
            "key": f"arxiv:{aid}", "doi": (e.findtext("arxiv:doi", "", ns) or "").lower(),
            "url": f"https://arxiv.org/abs/{aid}", "title": html.escape(title, quote=False), "title_text": title,
            "authors": [a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)],
            "source": "arXiv", "short": f"arXiv {cat.get('term') if cat is not None else ''}".strip(),
            "group": "preprint", "broad": broad, "date": published,
            "abstract": re.sub(r"\s+", " ", e.findtext("a:summary", "", ns)).strip()})
    return out, older or len(entries) == 0


def fetch_arxiv(from_date, categories, broad=False):
    query = " OR ".join(f"cat:{c}" for c in categories)
    out, start, page = [], 0, 200
    while start < 1000:
        url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
            {"search_query": query, "sortBy": "submittedDate", "sortOrder": "descending",
             "start": start, "max_results": page})
        got, done = parse_arxiv(http_get(url, timeout=90), from_date, broad)
        out += got
        if done or len(got) < page:
            break
        start += page
        time.sleep(3)  # arXiv asks for 3 s between requests
    return out


# ----------------------------------------------------------------------------- everything

def fetch_all(cfg, from_date):
    email = (cfg["settings"].get("contact_email") or "").strip()
    papers, errors, checked = [], [], []

    def attempt(name, job):
        try:
            got = job()
            papers.extend(got)
            checked.append(name)
            log(f"  {name}: {len(got)}")
        except Exception as e:  # one failing source must not stop the run
            errors.append(f"{name}: {e}")
            log(f"  {name}: FAILED {e}")

    for j in cfg.get("journals", []):
        attempt(j["name"], lambda j=j: fetch_journal(j, from_date, email))
        time.sleep(0.3)  # Crossref's public pool allows one request at a time
    pre = cfg.get("preprints", {})
    a = pre.get("arxiv") or {}
    if a.get("enabled", False):
        attempt("arXiv", lambda: fetch_arxiv(from_date, a.get("categories") or ["physics.ao-ph"], bool(a.get("broad"))))
    e = pre.get("essoar") or {}
    if e.get("enabled", False):
        attempt("ESSOAr", lambda: fetch_essoar(from_date, bool(e.get("broad", True)), email))
    g = pre.get("egusphere") or {}
    if g.get("enabled", False):
        attempt("EGUsphere", lambda: fetch_egusphere(from_date, bool(g.get("broad", True)), email))
    return papers, errors, checked


class Blocked(Exception):
    """The publisher answered with a bot check or refused access."""


CHALLENGE = re.compile(r"<title>\s*(Client Challenge|Just a moment|Attention Required|Access Denied)|captcha",
                       re.I)


def fetch_landing_abstract(url, email=""):
    """Best effort: read the abstract from the publisher's page (Nature/Springer and some others).

    research-news identifies itself honestly. If a publisher answers with a bot check or
    refuses access, Blocked is raised and the caller stops asking that publisher.
    """
    try:
        page = http_get(url, ua=api_user_agent(email), timeout=25, tries=1).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):
            raise Blocked(f"HTTP {e.code}")
        raise
    if len(page) < 20_000 and CHALLENGE.search(page):
        raise Blocked("bot check")
    m = re.search(r'id="Abs\d-content"[^>]*>(.*?)</div>', page, re.S)
    if m and len(plain(m.group(1))) > 150:
        return plain(m.group(1))
    for name in ("citation_abstract", "dc.description", "DC.description", "og:description", "description"):
        m = (re.search(r'<meta[^>]+(?:name|property)="%s"[^>]+content="([^"]+)"' % re.escape(name), page)
             or re.search(r'<meta[^>]+content="([^"]+)"[^>]+(?:name|property)="%s"' % re.escape(name), page))
        if m and len(plain(m.group(1))) > 150:
            return plain(m.group(1))
    return ""
